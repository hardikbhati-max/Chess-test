"""Blunder Roulette — bare-bones online 2D playtest server.

Zero external Python packages required (stdlib ThreadingHTTPServer + chess_engine).
Uses real Stockfish when available (automatic in the Render Dockerfile), and falls
back to a lightweight pure-Python evaluator when run locally without Stockfish.
"""

from __future__ import annotations

import json
import math
import mimetypes
import os
import random
import string
import threading
import time
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

from chess_engine import (
    MIDDLEGAME_FENS,
    START_FEN,
    Board,
    EvalScore,
    Move,
    create_engine,
    is_blunder,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
ROOM_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

# Starter gameplay tuning constants (easy to tweak after playtesting)
MAX_PLAYERS = 8
MAX_ROOMS = 50
ROOM_IDLE_TTL_SEC = 3600
BLUNDER_STEPS_CP = [300, 200, 100, 50]  # 3.0 -> 2.0 -> 1.0 -> 0.5 pawns after consecutive clean turns
SNAP_CLOCK_MS = 6000
GHOST_RATE_STEP = 0.25  # +0.25x clock speed per ghost hovering over a seat
SLAM_SHIELD_SEC = 3.0
CONFESS_SEC = 9.0
ACCUSE_SEC = 45.0
PULL_TIMEOUT_SEC = 7.0
PULL_PAUSE_SEC = 1.9
RESOLVE_SEC = 5.5
RESET_EVAL_CP = 800
RESET_STREAK_TURNS = 2

ENGINE = create_engine()


def _rand_id(length: int = 12) -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=length))


def _rand_room_code(existing: set[str]) -> str:
    for _ in range(200):
        code = "".join(random.choices(ROOM_CHARS, k=4))
        if code not in existing:
            return code
    return "".join(random.choices(ROOM_CHARS, k=6))


@dataclass
class Player:
    pid: str
    name: str
    alive: bool = True
    # Turn state
    clock_ms: float = 20000.0
    locked: bool = False
    timed_out: bool = False
    locked_clock_ms: float = 0.0
    move_uci: Optional[str] = None
    move_san: Optional[str] = None
    piece_type: Optional[str] = None
    is_blunder: bool = False
    blunder_reason: str = ""
    eval_display: str = ""
    haunted_at_lock: List[str] = field(default_factory=list)  # ghost pids at lock
    slam_used: bool = False
    slam_shield_until: float = 0.0
    confess_choice: Optional[str] = None  # "confess" | "lie" | "decoy"
    # Ghost & match state
    haunt_target: Optional[str] = None
    haunt_kills: int = 0
    killed_by_ghosts: List[str] = field(default_factory=list)
    last_seen: float = field(default_factory=time.monotonic)


class Room:
    def __init__(self, code: str, host: Player):
        self.code = code
        self.lock = threading.RLock()
        self.players: List[Player] = [host]
        self.host_pid: str = host.pid
        # Settings
        self.mode: str = "liars"  # "liars" | "shootout"
        self.turn_seconds: int = 20
        self.start_type: str = "middlegame"  # "middlegame" | "opening"
        # Match state
        self.phase: str = "lobby"
        self.effective_mode: str = "liars"
        self.turn_num: int = 0
        self.board: Board = Board(START_FEN)
        self.fen_pool: List[str] = []
        self.last_move_squares: List[int] = []
        self.board_reset_msg: str = ""
        self.high_eval_streak: int = 0
        self.clean_streak: int = 0
        # Shared revolver
        self.gun_chambers: List[bool] = []  # True = live bullet
        self.gun_live_total: int = 1
        self.deaths: int = 0
        # Turn tracking
        self.last_tick: float = time.monotonic()
        self.phase_deadline: float = 0.0
        self.snap_triggered: bool = False
        self.best_move_uci: Optional[str] = None
        self.best_move_san: Optional[str] = None
        self.best_eval: EvalScore = EvalScore(cp=0)
        self.timed_out_pids: List[str] = []
        self.secret_blunder_pids: List[str] = []
        self.confessed_pids: List[str] = []
        self.hidden_blunder_pids: List[str] = []
        self.last_bell_index: int = -1
        self.bell_pid: Optional[str] = None
        self.verdict_text: str = ""
        self.headline: str = ""
        self.played_white_san: Optional[str] = None
        self.played_black_san: Optional[str] = None
        self.reveal_moves: bool = False
        self.resolve_ready: bool = False
        # Pull queue
        self.pull_queue: List[Dict[str, Any]] = []
        self.after_pulls: str = "resolve"
        self.pull_pause_until: float = 0.0
        self.last_shot: Optional[Dict[str, Any]] = None
        # Event log (for SFX + short banners)
        self.event_seq: int = 0
        self.events: List[Dict[str, Any]] = []
        self.last_activity: float = time.monotonic()

    def _emit(self, kind: str, text: str = "", extra: Optional[Dict[str, Any]] = None) -> None:
        self.event_seq += 1
        ev: Dict[str, Any] = {"seq": self.event_seq, "kind": kind, "text": text}
        if extra:
            ev.update(extra)
        self.events.append(ev)
        if len(self.events) > 25:
            self.events = self.events[-25:]

    def get_player(self, pid: str) -> Optional[Player]:
        for p in self.players:
            if p.pid == pid:
                return p
        return None

    def alive_players(self) -> List[Player]:
        return [p for p in self.players if p.alive]

    def _reload_shared_gun(self) -> None:
        self.gun_live_total = min(3, 1 + self.deaths)
        self.gun_chambers = [True] * self.gun_live_total + [False] * (6 - self.gun_live_total)
        random.shuffle(self.gun_chambers)

    def _load_fresh_board(self, is_reset: bool = False) -> None:
        if self.start_type == "opening" and not is_reset:
            fen = START_FEN
        else:
            if not self.fen_pool:
                self.fen_pool = MIDDLEGAME_FENS[:]
                random.shuffle(self.fen_pool)
            fen = self.fen_pool.pop()
        self.board = Board(fen)
        self.last_move_squares = []
        self.high_eval_streak = 0
        self.board_reset_msg = "Board was decided — loaded a fresh position." if is_reset else ""

    def start_match(self) -> Optional[str]:
        if len(self.players) < 2:
            return "Need at least 2 players to start."
        self.deaths = 0
        self.turn_num = 0
        self.clean_streak = 0
        self.last_bell_index = -1
        self.events.clear()
        self.fen_pool = MIDDLEGAME_FENS[:]
        random.shuffle(self.fen_pool)
        self._reload_shared_gun()
        for p in self.players:
            p.alive = True
            p.haunt_target = None
            p.haunt_kills = 0
            p.killed_by_ghosts = []
        self._load_fresh_board(is_reset=False)
        self._start_turn(time.monotonic())
        self._emit("start", "Match started. Pick your move as White.")
        return None

    def return_to_lobby(self) -> None:
        self.phase = "lobby"
        self.turn_num += 1  # invalidates any in-flight engine worker
        self.clean_streak = 0
        self.pull_queue.clear()
        self.last_shot = None
        self.verdict_text = ""
        self.headline = ""
        self.board_reset_msg = ""
        for p in self.players:
            p.alive = True
            p.haunt_target = None
            p.haunt_kills = 0
            p.killed_by_ghosts = []
        self._emit("lobby", "Back in the lobby.")

    def _start_turn(self, now: float) -> None:
        self.turn_num += 1
        self.phase = "thinking"
        self.last_tick = now
        self.snap_triggered = False
        self.timed_out_pids = []
        self.secret_blunder_pids = []
        self.confessed_pids = []
        self.hidden_blunder_pids = []
        self.bell_pid = None
        self.verdict_text = ""
        self.headline = ""
        self.played_white_san = None
        self.played_black_san = None
        self.reveal_moves = False
        self.resolve_ready = False
        self.pull_queue = []
        self.last_shot = None
        self.pull_pause_until = 0.0
        alive_pids = {p.pid for p in self.alive_players()}
        for p in self.players:
            p.clock_ms = float(self.turn_seconds * 1000)
            p.locked = not p.alive
            p.timed_out = False
            p.locked_clock_ms = 0.0
            p.move_uci = None
            p.move_san = None
            p.piece_type = None
            p.is_blunder = False
            p.blunder_reason = ""
            p.eval_display = ""
            p.haunted_at_lock = []
            p.slam_used = False
            p.slam_shield_until = 0.0
            p.confess_choice = None
            if p.alive or p.haunt_target not in alive_pids:
                p.haunt_target = None
        if self.turn_num > 1:
            self._emit("turn", f"Turn {self.turn_num}")

    def current_blunder_cp(self) -> int:
        return BLUNDER_STEPS_CP[min(self.clean_streak, len(BLUNDER_STEPS_CP) - 1)]

    def _ghosts_on(self, target_pid: str) -> List[Player]:
        return [p for p in self.players if (not p.alive) and p.haunt_target == target_pid]

    def _check_snap(self) -> None:
        alive = self.alive_players()
        if len(alive) < 2 or self.snap_triggered:
            return
        locked = sum(1 for p in alive if p.locked)
        if locked >= math.ceil(len(alive) / 2):
            self.snap_triggered = True
            for p in alive:
                if not p.locked and p.clock_ms > SNAP_CLOCK_MS:
                    p.clock_ms = float(SNAP_CLOCK_MS)
            self._emit("snap", "Half locked in — 6 seconds left!")

    def _maybe_finish_thinking(self) -> None:
        alive = self.alive_players()
        if alive and all(p.locked for p in alive):
            self.phase = "evaluating"
            self.headline = "Checking moves..."
            fen_snap = self.board.fen()
            turn_snap = self.turn_num
            moves_snap = {p.pid: p.move_uci for p in alive if p.move_uci and not p.timed_out}
            t = threading.Thread(
                target=self._run_eval_worker,
                args=(turn_snap, fen_snap, moves_snap),
                daemon=True,
            )
            t.start()

    def _run_eval_worker(self, turn_snap: int, fen_snap: str, moves_snap: Dict[str, str]) -> None:
        board = Board(fen_snap)
        best_uci, best_score = ENGINE.evaluate(fen_snap, movetime_ms=280, depth=12)
        distinct = set(moves_snap.values())
        eval_cache: Dict[str, EvalScore] = {}
        for uci in distinct:
            m = Move.from_uci(uci)
            if not m:
                continue
            b2 = board.copy()
            b2.push(m)
            if b2.is_game_over():
                if b2.in_check():
                    eval_cache[uci] = EvalScore(mate=1)
                else:
                    eval_cache[uci] = EvalScore(cp=0)
            else:
                _, opp_score = ENGINE.evaluate(b2.fen(), movetime_ms=220, depth=10)
                eval_cache[uci] = opp_score.negated()

        with self.lock:
            if self.turn_num != turn_snap or self.phase != "evaluating":
                return
            now = time.monotonic()
            self.best_move_uci = best_uci
            self.best_eval = best_score
            bm = Move.from_uci(best_uci) if best_uci else None
            self.best_move_san = board.san(bm) if bm else None

            threshold_cp = self.current_blunder_cp()
            self.timed_out_pids = []
            self.secret_blunder_pids = []
            for p in self.alive_players():
                if p.timed_out or not p.move_uci:
                    p.is_blunder = True
                    p.piece_type = "Timed out"
                    p.move_san = "—"
                    p.blunder_reason = "ran out of time"
                    p.eval_display = "—"
                    self.timed_out_pids.append(p.pid)
                else:
                    m = Move.from_uci(p.move_uci)
                    assert m is not None
                    p.move_san = board.san(m)
                    p.piece_type = board.piece_type_name(m)
                    sc = eval_cache.get(p.move_uci, best_score)
                    bl, reason = is_blunder(best_score, sc, threshold_cp)
                    p.is_blunder = bl
                    p.blunder_reason = reason
                    p.eval_display = sc.display()
                    if bl:
                        self.secret_blunder_pids.append(p.pid)

            alive_count = len(self.alive_players())
            self.effective_mode = "shootout" if (self.mode == "shootout" or alive_count < 3) else "liars"

            had_any_blunder = bool(self.secret_blunder_pids or self.timed_out_pids)
            if not had_any_blunder:
                prev_cp = self.current_blunder_cp()
                self.clean_streak += 1
                next_cp = self.current_blunder_cp()
                next_txt = f"{next_cp / 100.0:.1f}"
                if next_cp < prev_cp:
                    msg = f"Clean turn — blunder line tightens to {next_txt} pawns!"
                    self._emit("tighten", msg)
                else:
                    msg = f"Clean turn — blunder line stays at {next_txt} pawns!"
                self._enter_resolve(now, msg)
                return

            self.clean_streak = 0

            if self.effective_mode == "shootout":
                self.reveal_moves = True
                offenders = self.timed_out_pids + self.secret_blunder_pids
                self.pull_queue = [
                    {
                        "pid": pid,
                        "pulls": 1,
                        "gun": "shared",
                        "reason": "Timed out" if pid in self.timed_out_pids else "Blunder",
                    }
                    for pid in offenders
                ]
                self.after_pulls = "resolve"
                self.headline = f"{len(offenders)} {'blunder' if len(offenders) == 1 else 'blunders'} — pull the trigger."
                self._enter_pull(now)
            else:
                # Liar's Table (3+ alive)
                if not self.secret_blunder_pids:
                    # Only visible timeouts — nothing secret to lie about
                    self.pull_queue = [
                        {"pid": pid, "pulls": 1, "gun": "shared", "reason": "Timed out"}
                        for pid in self.timed_out_pids
                    ]
                    self.after_pulls = "resolve"
                    self.headline = "No hidden blunders — timed-out players pull."
                    self._enter_pull(now)
                    return
                self.phase = "confess"
                self.phase_deadline = now + CONFESS_SEC
                n = len(self.secret_blunder_pids)
                self.headline = f"{n} hidden {'blunder' if n == 1 else 'blunders'} — confess or lie."
                self._emit("bell", self.headline)

    def _finish_confess(self, now: float) -> None:
        self.confessed_pids = []
        self.hidden_blunder_pids = []
        queue: List[Dict[str, Any]] = []
        for pid in self.secret_blunder_pids:
            p = self.get_player(pid)
            if p and p.alive and p.confess_choice == "confess":
                self.confessed_pids.append(pid)
                queue.append({"pid": pid, "pulls": 1, "gun": "fresh", "reason": "Confessed (1-in-6)"})
            elif p and p.alive:
                self.hidden_blunder_pids.append(pid)
        for pid in self.timed_out_pids:
            p = self.get_player(pid)
            if p and p.alive:
                queue.append({"pid": pid, "pulls": 1, "gun": "shared", "reason": "Timed out"})

        if self.confessed_pids:
            names = ", ".join(self.get_player(pid).name for pid in self.confessed_pids if self.get_player(pid))
            self._emit("confess", f"Confessed: {names}")

        next_stage = "accuse" if self.hidden_blunder_pids else "resolve"
        if queue:
            self.pull_queue = queue
            self.after_pulls = next_stage
            self.headline = "Confessions & timeouts pull first." if next_stage == "accuse" else "All blunders confessed — pull."
            self._enter_pull(now)
        elif next_stage == "accuse":
            self._enter_accuse(now)
        else:
            self._enter_resolve(now, "No hidden blunders left.")

    def _valid_accuse_targets(self) -> List[Player]:
        excluded = set(self.confessed_pids) | set(self.timed_out_pids)
        if self.bell_pid:
            excluded.add(self.bell_pid)
        return [p for p in self.alive_players() if p.pid not in excluded]

    def _enter_accuse(self, now: float) -> None:
        # Prune any hidden blunderer who somehow died
        self.hidden_blunder_pids = [pid for pid in self.hidden_blunder_pids if (p := self.get_player(pid)) and p.alive]
        alive = self.alive_players()
        if len(alive) < 2 or not self.hidden_blunder_pids:
            self._enter_resolve(now, "No hidden blunders left.")
            return
        # Rotate bell clockwise over self.players
        n = len(self.players)
        chosen: Optional[Player] = None
        for step in range(1, n + 1):
            idx = (self.last_bell_index + step) % n
            if self.players[idx].alive:
                self.last_bell_index = idx
                chosen = self.players[idx]
                break
        if not chosen:
            self._enter_resolve(now, "Round ended.")
            return
        self.bell_pid = chosen.pid
        if not self._valid_accuse_targets():
            self._enter_resolve(now, "No eligible suspect left.")
            return
        self.phase = "accuse"
        self.phase_deadline = now + ACCUSE_SEC
        cnt = len(self.hidden_blunder_pids)
        self.headline = f"{cnt} {'liar' if cnt == 1 else 'liars'} hiding — {chosen.name} holds the bell."
        self._emit("bell", f"{chosen.name} holds the bell!")

    def _resolve_accusation(self, now: float, target_pid: Optional[str]) -> None:
        bell = self.get_player(self.bell_pid or "")
        if not bell or not bell.alive:
            self._enter_resolve(now, "Accusation skipped.")
            return
        valid_ids = {p.pid for p in self._valid_accuse_targets()}
        if target_pid is None or target_pid not in valid_ids:
            self.verdict_text = f"Time up! {bell.name} didn't ring the bell — pulls once."
            self.pull_queue = [{"pid": bell.pid, "pulls": 1, "gun": "shared", "reason": "Missed bell"}]
        elif target_pid in self.hidden_blunder_pids:
            target = self.get_player(target_pid)
            assert target is not None
            self.verdict_text = f"CAUGHT! {target.name} was lying — pulls twice."
            self.pull_queue = [{"pid": target.pid, "pulls": 2, "gun": "shared", "reason": "Caught lying"}]
        else:
            target = self.get_player(target_pid)
            assert target is not None
            self.verdict_text = f"WRONG! {target.name} was clean — {bell.name} pulls once."
            self.pull_queue = [{"pid": bell.pid, "pulls": 1, "gun": "shared", "reason": "Wrong call"}]
        self.reveal_moves = True
        self.headline = self.verdict_text
        self.after_pulls = "resolve"
        self._emit("verdict", self.verdict_text)
        self._enter_pull(now)

    def _enter_pull(self, now: float) -> None:
        self._drop_dead_from_queue()
        if not self.pull_queue:
            if self.after_pulls == "accuse":
                self._enter_accuse(now)
            else:
                self._enter_resolve(now, self.verdict_text or self.headline or "Turn finished.")
            return
        self.phase = "pull"
        self.pull_pause_until = 0.0
        self.phase_deadline = now + PULL_TIMEOUT_SEC

    def _drop_dead_from_queue(self) -> None:
        self.pull_queue = [
            item for item in self.pull_queue
            if item["pulls"] > 0 and (p := self.get_player(item["pid"])) and p.alive
        ]

    def execute_pull(self, now: float) -> None:
        if self.phase != "pull" or self.pull_pause_until > now:
            return
        self._drop_dead_from_queue()
        if not self.pull_queue:
            self._enter_pull(now)
            return
        item = self.pull_queue[0]
        p = self.get_player(item["pid"])
        assert p is not None
        gun = item["gun"]
        if gun == "fresh":
            bang = random.randint(1, 6) == 1
        else:
            if not self.gun_chambers:
                self._reload_shared_gun()
            bang = self.gun_chambers.pop(0)

        haunter_names: List[str] = []
        if bang:
            p.alive = False
            if p.is_blunder or p.timed_out:
                for gpid in p.haunted_at_lock:
                    g = self.get_player(gpid)
                    if g:
                        g.haunt_kills += 1
                        haunter_names.append(g.name)
            p.killed_by_ghosts = haunter_names
            for other in self.players:
                if other.haunt_target == p.pid:
                    other.haunt_target = None
            p.haunt_target = None
            self.deaths += 1
            if gun == "shared":
                self._reload_shared_gun()
            item["pulls"] = 0
            suffix = f" (Haunted by {', '.join(haunter_names)})" if haunter_names else ""
            self._emit("bang", f"BANG! {p.name} is out.{suffix}", {"pid": p.pid})
        else:
            item["pulls"] -= 1
            self._emit("click", f"CLICK — {p.name} survives.", {"pid": p.pid})

        self.last_shot = {
            "pid": p.pid,
            "name": p.name,
            "bang": bang,
            "gun": gun,
            "reason": item["reason"],
            "haunted_by": haunter_names,
        }
        self._drop_dead_from_queue()
        self.pull_pause_until = now + PULL_PAUSE_SEC
        self.phase_deadline = now + PULL_PAUSE_SEC + PULL_TIMEOUT_SEC

    def _enter_resolve(self, now: float, headline: str) -> None:
        self.reveal_moves = True
        self.headline = headline
        if len(self.alive_players()) <= 1:
            self._enter_gameover()
            return
        self.phase = "resolve"
        self.resolve_ready = False
        self.phase_deadline = now + RESOLVE_SEC
        self.board_reset_msg = ""

        safe_moves = [
            p.move_uci for p in self.players
            if p.move_uci and (not p.timed_out) and (not p.is_blunder)
        ]
        chosen_uci = random.choice(safe_moves) if safe_moves else self.best_move_uci
        fen_snap = self.board.fen()
        turn_snap = self.turn_num
        t = threading.Thread(
            target=self._run_advance_board,
            args=(turn_snap, fen_snap, chosen_uci),
            daemon=True,
        )
        t.start()

    def _run_advance_board(self, turn_snap: int, fen_snap: str, chosen_uci: Optional[str]) -> None:
        b = Board(fen_snap)
        w_san = None
        b_san = None
        last_sq: List[int] = []
        w_move = Move.from_uci(chosen_uci) if chosen_uci else None
        if w_move and b.find_legal(w_move.to_uci()):
            w_san = b.san(w_move)
            b.push(w_move)
            last_sq = [w_move.src, w_move.dst]
        else:
            leg = b.legal_moves()
            if leg:
                w_move = leg[0]
                w_san = b.san(w_move)
                b.push(w_move)
                last_sq = [w_move.src, w_move.dst]

        extreme = False
        if not b.is_game_over():
            reply_uci, reply_score = ENGINE.evaluate(b.fen(), movetime_ms=260, depth=11)
            if reply_score.mate is not None or abs(reply_score.cp or 0) >= RESET_EVAL_CP:
                extreme = True
            if reply_uci:
                bm = Move.from_uci(reply_uci)
                if bm and b.find_legal(bm.to_uci()):
                    b_san = b.san(bm)
                    b.push(bm)
                    last_sq = [bm.src, bm.dst]
        else:
            extreme = True

        with self.lock:
            if self.turn_num != turn_snap or self.phase != "resolve":
                return
            self.board = b
            self.last_move_squares = last_sq
            self.played_white_san = w_san
            self.played_black_san = b_san
            if extreme:
                self.high_eval_streak += 1
            else:
                self.high_eval_streak = 0
            if b.is_game_over() or self.high_eval_streak >= RESET_STREAK_TURNS:
                self._load_fresh_board(is_reset=True)
            self.resolve_ready = True

    def _enter_gameover(self) -> None:
        self.phase = "gameover"
        self.reveal_moves = True
        alive = self.alive_players()
        if len(alive) == 1:
            self.headline = f"{alive[0].name} survives the table."
        else:
            self.headline = "Nobody survived."
        self._emit("gameover", self.headline)

    def tick(self, now: Optional[float] = None) -> None:
        if now is None:
            now = time.monotonic()
        with self.lock:
            dt_ms = max(0.0, (now - self.last_tick) * 1000.0)
            self.last_tick = now

            if self.phase == "thinking":
                changed = False
                for p in self.alive_players():
                    if not p.locked:
                        ghosts = self._ghosts_on(p.pid)
                        rate = 1.0 + GHOST_RATE_STEP * len(ghosts)
                        p.clock_ms = max(0.0, p.clock_ms - dt_ms * rate)
                        if p.clock_ms <= 0.0:
                            p.locked = True
                            p.timed_out = True
                            p.locked_clock_ms = 0.0
                            p.haunted_at_lock = [g.pid for g in ghosts]
                            changed = True
                if changed:
                    self._check_snap()
                    self._maybe_finish_thinking()

            elif self.phase == "confess":
                all_done = all(
                    (p := self.get_player(pid)) is None or (not p.alive) or p.confess_choice in ("confess", "lie")
                    for pid in self.secret_blunder_pids
                )
                if all_done or now >= self.phase_deadline:
                    self._finish_confess(now)

            elif self.phase == "accuse":
                if now >= self.phase_deadline:
                    self._resolve_accusation(now, None)

            elif self.phase == "pull":
                if self.pull_pause_until > 0.0:
                    if now >= self.pull_pause_until:
                        self.pull_pause_until = 0.0
                        if len(self.alive_players()) <= 1:
                            self._enter_gameover()
                        elif not self.pull_queue:
                            if self.after_pulls == "accuse":
                                self._enter_accuse(now)
                            else:
                                self._enter_resolve(now, self.verdict_text or "Turn finished.")
                        else:
                            self.phase_deadline = now + PULL_TIMEOUT_SEC
                else:
                    if now >= self.phase_deadline:
                        self.execute_pull(now)

            elif self.phase == "resolve":
                if self.resolve_ready and now >= self.phase_deadline:
                    self._start_turn(now)

    def snapshot_for(self, pid: str, now: Optional[float] = None) -> Dict[str, Any]:
        if now is None:
            now = time.monotonic()
        self.tick(now)
        with self.lock:
            me = self.get_player(pid)
            if me:
                me.last_seen = now
            self.last_activity = now

            legal_map: Dict[str, List[Dict[str, Any]]] = {}
            if self.phase == "thinking" and me and me.alive and not me.locked and self.board.turn == 1:
                for m in self.board.legal_moves():
                    legal_map.setdefault(str(m.src), []).append({"dst": m.dst, "promo": m.promo, "uci": m.to_uci()})

            valid_targets = {p.pid for p in self._valid_accuse_targets()} if self.phase == "accuse" else set()
            players_out = []
            for p in self.players:
                is_self = p.pid == pid
                ghosts = self._ghosts_on(p.pid)
                rate = 1.0 + GHOST_RATE_STEP * len(ghosts) if (self.phase == "thinking" and p.alive and not p.locked) else 1.0
                show_secret = self.reveal_moves or (is_self and self.phase in ("confess", "accuse", "pull"))
                show_clue = self.phase in ("confess", "accuse", "pull", "resolve", "gameover")
                players_out.append({
                    "pid": p.pid,
                    "name": p.name,
                    "is_host": p.pid == self.host_pid,
                    "is_self": is_self,
                    "alive": p.alive,
                    "clock_ms": int(round(p.clock_ms)),
                    "clock_rate": rate,
                    "locked": p.locked,
                    "timed_out": p.timed_out,
                    "locked_clock_ms": int(round(p.locked_clock_ms)),
                    "piece_type": p.piece_type if show_clue else None,
                    "move_san": p.move_san if (show_secret or (is_self and p.locked)) else None,
                    "is_blunder": p.is_blunder if show_secret else None,
                    "blunder_reason": p.blunder_reason if show_secret else None,
                    "eval_display": p.eval_display if self.reveal_moves else None,
                    "confessed": p.pid in self.confessed_pids,
                    "confess_choice": p.confess_choice if is_self else None,
                    "haunted_by": [g.name for g in ghosts],
                    "haunt_target": p.haunt_target,
                    "haunt_kills": p.haunt_kills,
                    "slam_used": p.slam_used if is_self else False,
                    "slam_shield_ms": max(0, int(round((p.slam_shield_until - now) * 1000))),
                    "has_bell": p.pid == self.bell_pid and self.phase == "accuse",
                    "can_accuse": p.pid in valid_targets and pid == self.bell_pid and self.phase == "accuse",
                    "killed_by_ghosts": p.killed_by_ghosts,
                })

            active_pull = None
            if self.phase == "pull" and self.pull_queue and self.pull_pause_until <= now:
                item = self.pull_queue[0]
                tp = self.get_player(item["pid"])
                active_pull = {
                    "pid": item["pid"],
                    "name": tp.name if tp else "?",
                    "pulls_left": item["pulls"],
                    "gun": item["gun"],
                    "reason": item["reason"],
                    "is_mine": item["pid"] == pid,
                }

            return {
                "code": self.code,
                "engine": ENGINE.name,
                "mode": self.mode,
                "effective_mode": self.effective_mode,
                "turn_seconds": self.turn_seconds,
                "start_type": self.start_type,
                "phase": self.phase,
                "turn_num": self.turn_num,
                "fen": self.board.fen(),
                "in_check_sq": self.board.kings[self.board.turn] if self.board.in_check() else -1,
                "last_move": self.last_move_squares,
                "board_reset_msg": self.board_reset_msg,
                "blunder_cp": self.current_blunder_cp(),
                "clean_streak": self.clean_streak,
                "snap_triggered": self.snap_triggered,
                "phase_left_ms": max(0, int(round((self.phase_deadline - now) * 1000))) if self.phase_deadline > 0 else 0,
                "pull_paused": self.phase == "pull" and self.pull_pause_until > now,
                "gun_remaining": len(self.gun_chambers),
                "gun_live": sum(1 for c in self.gun_chambers if c),
                "gun_live_total": self.gun_live_total,
                "secret_blunder_count": len(self.secret_blunder_pids) if self.phase in ("confess", "accuse", "pull", "resolve") else 0,
                "hidden_blunder_count": len(self.hidden_blunder_pids) if self.phase in ("accuse", "pull", "resolve") else 0,
                "headline": self.headline,
                "verdict_text": self.verdict_text,
                "best_move_san": self.best_move_san if self.reveal_moves else None,
                "played_white_san": self.played_white_san if self.reveal_moves else None,
                "played_black_san": self.played_black_san if self.reveal_moves else None,
                "resolve_ready": self.resolve_ready,
                "active_pull": active_pull,
                "last_shot": self.last_shot,
                "players": players_out,
                "legal_moves": legal_map,
                "events": self.events,
                "me_pid": pid if me else None,
                "is_host": bool(me and me.pid == self.host_pid),
                "me_my_move": me.move_uci if (me and me.locked and not me.timed_out) else None,
            }


ROOMS: Dict[str, Room] = {}
ROOMS_LOCK = threading.Lock()


def _reap_rooms() -> None:
    now = time.monotonic()
    with ROOMS_LOCK:
        dead = [c for c, r in ROOMS.items() if now - r.last_activity > ROOM_IDLE_TTL_SEC]
        for c in dead:
            del ROOMS[c]


def _ticker_loop() -> None:
    while True:
        time.sleep(0.12)
        with ROOMS_LOCK:
            rooms = list(ROOMS.values())
        now = time.monotonic()
        for r in rooms:
            if r.phase != "lobby":
                r.tick(now)


def _clean_name(raw: Any) -> str:
    s = str(raw or "").strip()
    s = "".join(ch for ch in s if ch.isprintable())
    return (s[:16] or "Player").strip()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args: Any) -> None:
        if os.environ.get("DEBUG_HTTP"):
            super().log_message(fmt, *args)

    def _send_json(self, data: Dict[str, Any], status: int = HTTPStatus.OK) -> None:
        body = json.dumps(data, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > 16384:
            return {}
        raw = self.rfile.read(length)
        try:
            obj = json.loads(raw.decode("utf-8"))
            return obj if isinstance(obj, dict) else {}
        except Exception:
            return {}

    def _get_room_and_player(self, body: Dict[str, Any]):
        code = str(body.get("room") or "").strip().upper()
        pid = str(body.get("pid") or "").strip()
        with ROOMS_LOCK:
            room = ROOMS.get(code)
        if not room:
            return None, None, "Room not found."
        p = room.get_player(pid)
        if not p:
            return room, None, "Player not in room."
        return room, p, None

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            self._send_json({"ok": True, "engine": ENGINE.name})
            return

        if path == "/api/state":
            qs = parse_qs(parsed.query)
            code = (qs.get("room") or [""])[0].strip().upper()
            pid = (qs.get("pid") or [""])[0].strip()
            with ROOMS_LOCK:
                room = ROOMS.get(code)
            if not room:
                self._send_json({"error": "Room not found."}, HTTPStatus.NOT_FOUND)
                return
            self._send_json(room.snapshot_for(pid))
            return

        # Serve static files
        rel = "index.html" if path in ("/", "") else path.lstrip("/")
        if rel.startswith("static/"):
            rel = rel[len("static/"):]
        target = (STATIC_DIR / rel).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        data = target.read_bytes()
        ctype, _ = mimetypes.guess_type(str(target))
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", (ctype or "application/octet-stream") + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        body = self._read_json()

        if path == "/api/create":
            _reap_rooms()
            with ROOMS_LOCK:
                if len(ROOMS) >= MAX_ROOMS:
                    self._send_json({"error": "Server is full right now. Try again shortly."}, HTTPStatus.SERVICE_UNAVAILABLE)
                    return
                code = _rand_room_code(set(ROOMS.keys()))
                host = Player(pid=_rand_id(), name=_clean_name(body.get("name")))
                room = Room(code, host)
                ROOMS[code] = room
            self._send_json({"room": code, "pid": host.pid, "state": room.snapshot_for(host.pid)})
            return

        if path == "/api/join":
            code = str(body.get("room") or "").strip().upper()
            name = _clean_name(body.get("name"))
            with ROOMS_LOCK:
                room = ROOMS.get(code)
            if not room:
                self._send_json({"error": "Room not found. Check the 4-letter code."}, HTTPStatus.NOT_FOUND)
                return
            with room.lock:
                if room.phase != "lobby":
                    self._send_json({"error": "Match already started. Wait for rematch."}, HTTPStatus.CONFLICT)
                    return
                if len(room.players) >= MAX_PLAYERS:
                    self._send_json({"error": f"Room is full (max {MAX_PLAYERS} players)."}, HTTPStatus.CONFLICT)
                    return
                # Disambiguate duplicate display names
                existing_names = {p.name.lower() for p in room.players}
                final_name = name
                n = 2
                while final_name.lower() in existing_names:
                    final_name = f"{name[:13]} {n}"
                    n += 1
                player = Player(pid=_rand_id(), name=final_name)
                room.players.append(player)
                room._emit("join", f"{final_name} sat down.")
            self._send_json({"room": code, "pid": player.pid, "state": room.snapshot_for(player.pid)})
            return

        room, p, err = self._get_room_and_player(body)
        if err or not room or not p:
            self._send_json({"error": err or "Invalid request."}, HTTPStatus.BAD_REQUEST)
            return

        now = time.monotonic()
        room.tick(now)

        with room.lock:
            if path == "/api/settings":
                if p.pid != room.host_pid or room.phase != "lobby":
                    self._send_json({"error": "Only host can change settings in lobby."}, HTTPStatus.FORBIDDEN)
                    return
                if body.get("mode") in ("liars", "shootout"):
                    room.mode = body["mode"]
                if body.get("turn_seconds") in (15, 20, 30):
                    room.turn_seconds = int(body["turn_seconds"])
                if body.get("start_type") in ("middlegame", "opening"):
                    room.start_type = body["start_type"]

            elif path == "/api/start":
                if p.pid != room.host_pid or room.phase != "lobby":
                    self._send_json({"error": "Only host can start from lobby."}, HTTPStatus.FORBIDDEN)
                    return
                msg = room.start_match()
                if msg:
                    self._send_json({"error": msg}, HTTPStatus.BAD_REQUEST)
                    return

            elif path == "/api/move":
                if room.phase != "thinking" or not p.alive or p.locked:
                    self._send_json({"error": "Cannot submit a move right now."}, HTTPStatus.CONFLICT)
                    return
                uci = str(body.get("uci") or "").strip().lower()
                m = room.board.find_legal(uci)
                if not m:
                    self._send_json({"error": "Illegal move."}, HTTPStatus.BAD_REQUEST)
                    return
                p.move_uci = m.to_uci()
                p.move_san = room.board.san(m)
                p.locked = True
                p.locked_clock_ms = p.clock_ms
                p.haunted_at_lock = [g.pid for g in room._ghosts_on(p.pid)]
                room._check_snap()
                room._maybe_finish_thinking()

            elif path == "/api/haunt":
                if p.alive:
                    self._send_json({"error": "Only ghosts can haunt."}, HTTPStatus.FORBIDDEN)
                    return
                target_pid = body.get("target_pid")
                if not target_pid:
                    p.haunt_target = None
                else:
                    target = room.get_player(str(target_pid))
                    if not target or not target.alive:
                        self._send_json({"error": "Target is not alive."}, HTTPStatus.BAD_REQUEST)
                        return
                    if now < target.slam_shield_until:
                        self._send_json({"error": "You were just shooed away — wait a moment."}, HTTPStatus.CONFLICT)
                        return
                    p.haunt_target = target.pid

            elif path == "/api/slam":
                if room.phase != "thinking" or not p.alive or p.locked:
                    self._send_json({"error": "Can only slam while thinking."}, HTTPStatus.CONFLICT)
                    return
                if p.slam_used:
                    self._send_json({"error": "Already slammed once this turn."}, HTTPStatus.CONFLICT)
                    return
                ghosts = room._ghosts_on(p.pid)
                if not ghosts:
                    self._send_json({"error": "No ghosts on your shoulder."}, HTTPStatus.BAD_REQUEST)
                    return
                p.slam_used = True
                p.slam_shield_until = now + SLAM_SHIELD_SEC
                for g in ghosts:
                    g.haunt_target = None
                room._emit("slam", f"{p.name} slammed the table!", {"pid": p.pid})

            elif path == "/api/confess":
                if room.phase != "confess" or not p.alive:
                    self._send_json({"error": "Not in confess phase."}, HTTPStatus.CONFLICT)
                    return
                choice = str(body.get("choice") or "")
                if p.pid in room.secret_blunder_pids:
                    if choice not in ("confess", "lie"):
                        self._send_json({"error": "Invalid choice."}, HTTPStatus.BAD_REQUEST)
                        return
                    p.confess_choice = choice
                else:
                    p.confess_choice = "decoy"
                room.tick(now)

            elif path == "/api/accuse":
                if room.phase != "accuse" or p.pid != room.bell_pid:
                    self._send_json({"error": "You don't hold the bell."}, HTTPStatus.FORBIDDEN)
                    return
                target_pid = str(body.get("target_pid") or "")
                if target_pid not in {t.pid for t in room._valid_accuse_targets()}:
                    self._send_json({"error": "Invalid target."}, HTTPStatus.BAD_REQUEST)
                    return
                room._resolve_accusation(now, target_pid)

            elif path == "/api/pull":
                if room.phase != "pull" or room.pull_pause_until > now:
                    self._send_json({"error": "Not ready to pull."}, HTTPStatus.CONFLICT)
                    return
                if not room.pull_queue or room.pull_queue[0]["pid"] != p.pid:
                    self._send_json({"error": "Not your turn to pull."}, HTTPStatus.FORBIDDEN)
                    return
                room.execute_pull(now)

            elif path == "/api/next":
                if p.pid != room.host_pid or room.phase != "resolve" or not room.resolve_ready:
                    self._send_json({"error": "Not ready for next turn."}, HTTPStatus.CONFLICT)
                    return
                room._start_turn(now)

            elif path == "/api/rematch":
                if p.pid != room.host_pid or room.phase not in ("gameover", "resolve", "thinking", "confess", "accuse", "pull"):
                    self._send_json({"error": "Only host can return to lobby."}, HTTPStatus.FORBIDDEN)
                    return
                room.return_to_lobby()

            elif path == "/api/leave":
                was_bell = p.pid == room.bell_pid and room.phase == "accuse"
                was_puller = bool(room.phase == "pull" and room.pull_queue and room.pull_queue[0]["pid"] == p.pid)
                room.players = [x for x in room.players if x.pid != p.pid]
                room.secret_blunder_pids = [x for x in room.secret_blunder_pids if x != p.pid]
                room.hidden_blunder_pids = [x for x in room.hidden_blunder_pids if x != p.pid]
                for other in room.players:
                    if other.haunt_target == p.pid:
                        other.haunt_target = None
                if not room.players:
                    with ROOMS_LOCK:
                        ROOMS.pop(room.code, None)
                    self._send_json({"ok": True})
                    return
                if room.host_pid == p.pid:
                    room.host_pid = room.players[0].pid
                if room.phase not in ("lobby", "gameover") and len(room.alive_players()) <= 1:
                    room._enter_gameover()
                elif was_bell:
                    room._enter_resolve(now, "Bell-holder left the table.")
                elif was_puller and room.pull_pause_until <= now:
                    room._enter_pull(now)
                elif room.phase == "thinking":
                    room._check_snap()
                    room._maybe_finish_thinking()
                self._send_json({"ok": True})
                return

            else:
                self._send_json({"error": "Unknown endpoint."}, HTTPStatus.NOT_FOUND)
                return

        self._send_json({"ok": True, "state": room.snapshot_for(p.pid)})


class Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


def start_background_ticker() -> None:
    t = threading.Thread(target=_ticker_loop, daemon=True)
    t.start()


def main() -> None:
    start_background_ticker()
    default_host = "0.0.0.0" if os.environ.get("RENDER") else "127.0.0.1"
    host = os.environ.get("HOST", default_host)
    port = int(os.environ.get("PORT", "10000" if os.environ.get("RENDER") else "8080"))
    httpd = Server((host, port), Handler)
    print(f"Blunder Roulette listening on http://{host}:{port} (engine={ENGINE.name})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
