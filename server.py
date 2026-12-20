"""Blunder Roulette — online 2D playtest server (4 playable modes).

Zero external Python packages required (stdlib ThreadingHTTPServer + chess_engine).
Modes selectable in the lobby:
  - path_a   : Group Vote Bluff (no Confess, simultaneous vote, weakest move = liar on quiet turns, Bait Token)
  - liars    : Classic Liar's Table (original Confess + rotating Bell, with bug fixes)
  - cards    : Move-Card Bluff (deal 4 unlabeled real chess moves from 8 safe / 12 blunders, drop 1-3, call LIAR!, Bait Token)
  - shootout : Instant Shootout (no lying, pure speed chess + revolver)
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
from collections import Counter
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
    eval_drop_cp,
    is_blunder,
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
ROOM_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

# Starter gameplay tuning constants (easy to tweak after playtesting)
MAX_PLAYERS = 8
MAX_ROOMS = 50
ROOM_IDLE_TTL_SEC = 3600
BLUNDER_STEPS_CP = [300, 200, 100, 50]
SNAP_CLOCK_MS = 6000
GHOST_RATE_STEP = 0.25
GHOST_RATE_CAP_CARDS = 1.5
SLAM_SHIELD_SEC = 3.0
CONFESS_SEC = 9.0
ACCUSE_SEC = 45.0
VOTE_SEC = 15.0
DOF_SEC = 10.0
TIE_GAP_CP = 30
CARDS_PEEK_SEC = 5.0
CARDS_TURN_MS = 10000.0
CARDS_SAFE_MAX_CP = 80
CARDS_BLUNDER_MIN_CP = 200
CARDS_DECK_SAFE = 8
CARDS_DECK_BLUNDER = 12
PULL_TIMEOUT_SEC = 7.0
PULL_PAUSE_SEC = 1.9
RESOLVE_SEC = 5.0
RESET_EVAL_CP = 800
RESET_STREAK_TURNS = 2

ENGINE = create_engine()


def _rand_id(length: int = 10) -> str:
    return "".join(random.choices(string.ascii_lowercase + string.digits, k=length))


def _rand_room_code(existing: set[str]) -> str:
    for _ in range(200):
        code = "".join(random.choices(ROOM_CHARS, k=4))
        if code not in existing:
            return code
    return "".join(random.choices(ROOM_CHARS, k=6))


def _drop_label(drop_cp: int, after: EvalScore, best: EvalScore) -> str:
    if after.mate is not None and after.mate < 0 and not (best.mate is not None and best.mate < 0):
        return f"mate in {abs(after.mate)}"
    if best.mate is not None and best.mate > 0 and not (after.mate is not None and after.mate > 0):
        return "missed mate"
    return f"-{max(0, drop_cp) / 100.0:.1f}p"


@dataclass
class Player:
    pid: str
    name: str
    alive: bool = True
    # Match-level
    bait_left: int = 1
    personal_chambers: List[bool] = field(default_factory=list)
    haunt_target: Optional[str] = None
    haunt_kills: int = 0
    killed_by_ghosts: List[str] = field(default_factory=list)
    # Simultaneous turn state
    clock_ms: float = 10000.0
    locked: bool = False
    locked_at: float = 0.0
    timed_out: bool = False
    locked_clock_ms: float = 0.0
    move_uci: Optional[str] = None
    move_san: Optional[str] = None
    piece_type: Optional[str] = None
    is_blunder: bool = False
    blunder_reason: str = ""
    eval_display: str = ""
    move_sort_key: int = 0
    move_score: Optional[EvalScore] = None
    haunted_at_lock: List[str] = field(default_factory=list)
    slam_used: bool = False
    slam_shield_until: float = 0.0
    confess_choice: Optional[str] = None
    vote_target: Optional[str] = None
    bait_armed: bool = False
    # Path C (Move-Card Bluff) hand state
    hand: List[Dict[str, Any]] = field(default_factory=list)
    hand_safe: bool = False
    last_seen: float = field(default_factory=time.monotonic)


class Room:
    def __init__(self, code: str, host: Player):
        self.code = code
        self.lock = threading.RLock()
        self.players: List[Player] = [host]
        self.host_pid: str = host.pid
        # Settings
        self.mode: str = "path_a"  # "path_a" | "liars" | "cards" | "shootout"
        self.turn_seconds: int = 0  # 0 = untimed (no clock / no auto-timeouts)
        self.start_type: str = "middlegame"
        # Match state
        self.phase: str = "lobby"
        self.effective_mode: str = "path_a"
        self.turn_num: int = 0
        self.board: Board = Board(START_FEN)
        self.fen_pool: List[str] = []
        self.last_move_squares: List[int] = []
        self.board_reset_msg: str = ""
        self.high_eval_streak: int = 0
        self.clean_streak: int = 0
        # Shared revolver (Path A / Classic / Shootout)
        self.gun_chambers: List[bool] = []
        self.gun_live_total: int = 1
        self.deaths: int = 0
        # Simultaneous turn tracking
        self.last_tick: float = time.monotonic()
        self.phase_deadline: float = 0.0
        self.snap_triggered: bool = False
        self.best_move_uci: Optional[str] = None
        self.best_move_san: Optional[str] = None
        self.timed_out_pids: List[str] = []
        self.secret_blunder_pids: List[str] = []
        self.confessed_pids: List[str] = []
        self.hidden_blunder_pids: List[str] = []
        self.last_bell_index: int = -1
        self.bell_pid: Optional[str] = None
        self.vote_tally: Dict[str, List[str]] = {}
        self.verdict_text: str = ""
        self.headline: str = ""
        self.played_white_san: Optional[str] = None
        self.played_black_san: Optional[str] = None
        self.reveal_moves: bool = False
        self.resolve_ready: bool = False
        # Double-or-Fold (Path A with 2 alive)
        self.dof_faster_pid: Optional[str] = None
        self.dof_slower_pid: Optional[str] = None
        self.dof_better_pid: Optional[str] = None
        self.dof_worse_pid: Optional[str] = None
        self.dof_gap_text: str = ""
        self.dof_doubled: bool = False
        # Path C (Move-Card Bluff) hand tracking
        self.cards_dir: int = 1
        self.cards_start_idx: int = -1
        self.cards_active_pid: Optional[str] = None
        self.cards_must_call: bool = False
        self.cards_last_drop: Optional[Dict[str, Any]] = None
        self.cards_pile: List[Dict[str, Any]] = []
        self.cards_safe_pool: List[str] = []
        self.cards_deck_safe_n: int = CARDS_DECK_SAFE
        self.cards_deck_blunder_n: int = CARDS_DECK_BLUNDER
        self.cards_max_drop: int = 3
        self.cards_flip_result: Optional[Dict[str, Any]] = None
        self.cards_pending_pull: List[Dict[str, Any]] = []
        self.cards_sneaked: List[str] = []
        # Pull queue
        self.pull_queue: List[Dict[str, Any]] = []
        self.after_pulls: str = "resolve"
        self.pull_pause_until: float = 0.0
        self.last_shot: Optional[Dict[str, Any]] = None
        # Events
        self.event_seq: int = 0
        self.events: List[Dict[str, Any]] = []
        self.last_activity: float = time.monotonic()

    def _emit(self, kind: str, text: str = "", extra: Optional[Dict[str, Any]] = None) -> None:
        self.event_seq += 1
        ev: Dict[str, Any] = {"seq": self.event_seq, "kind": kind, "text": text}
        if extra:
            ev.update(extra)
        self.events.append(ev)
        if len(self.events) > 30:
            self.events = self.events[-30:]

    def get_player(self, pid: str) -> Optional[Player]:
        for p in self.players:
            if p.pid == pid:
                return p
        return None

    def alive_players(self) -> List[Player]:
        return [p for p in self.players if p.alive]

    def current_blunder_cp(self) -> int:
        return BLUNDER_STEPS_CP[min(self.clean_streak, len(BLUNDER_STEPS_CP) - 1)]

    def is_untimed(self) -> bool:
        return self.turn_seconds == 0

    def _reload_shared_gun(self) -> None:
        self.gun_live_total = min(3, 1 + self.deaths)
        self.gun_chambers = [True] * self.gun_live_total + [False] * (6 - self.gun_live_total)
        random.shuffle(self.gun_chambers)

    def _init_personal_gun(self, size: int) -> List[bool]:
        ch = [True] + [False] * (size - 1)
        random.shuffle(ch)
        return ch

    def _next_fen(self, is_reset: bool = False) -> str:
        if self.start_type == "opening" and not is_reset and self.mode != "cards":
            return START_FEN
        if not self.fen_pool:
            self.fen_pool = MIDDLEGAME_FENS[:]
            random.shuffle(self.fen_pool)
        return self.fen_pool.pop()

    def _load_fresh_board(self, is_reset: bool = False) -> None:
        self.board = Board(self._next_fen(is_reset=is_reset))
        self.last_move_squares = []
        self.high_eval_streak = 0
        self.board_reset_msg = "Loaded a fresh board position." if is_reset else ""

    def start_match(self) -> Optional[str]:
        if len(self.players) < 2:
            return "Need at least 2 players to start."
        # Shuffle seat order so the host doesn't unfairly pull first or always hold Bell #1
        random.shuffle(self.players)
        self.deaths = 0
        self.turn_num = 0
        self.clean_streak = 0
        self.last_bell_index = -1
        self.cards_start_idx = -1
        self.cards_dir = -1  # flipped to +1 on hand 1
        self.events.clear()
        self.fen_pool = MIDDLEGAME_FENS[:]
        random.shuffle(self.fen_pool)
        self._reload_shared_gun()
        personal_size = 5 if len(self.players) >= 5 else 6
        for p in self.players:
            p.alive = True
            p.bait_left = 1 if self.mode in ("path_a", "cards") else 0
            p.personal_chambers = self._init_personal_gun(personal_size)
            p.haunt_target = None
            p.haunt_kills = 0
            p.killed_by_ghosts = []
            p.hand = []
            p.hand_safe = False
        self._load_fresh_board(is_reset=False)
        now = time.monotonic()
        if self.mode == "cards":
            self._start_cards_hand(now)
            self._emit("start", "Move-Card Bluff started. Judge your 4 arrows.")
        else:
            self._start_turn(now)
            self._emit("start", "Match started. Pick your move as White.")
        return None

    def return_to_lobby(self) -> None:
        self.phase = "lobby"
        self.turn_num += 1
        self.clean_streak = 0
        self.pull_queue.clear()
        self.last_shot = None
        self.verdict_text = ""
        self.headline = ""
        self.board_reset_msg = ""
        self.cards_last_drop = None
        self.cards_flip_result = None
        self.cards_pile = []
        self.vote_tally = {}
        for p in self.players:
            p.alive = True
            p.haunt_target = None
            p.haunt_kills = 0
            p.killed_by_ghosts = []
            p.hand = []
            p.bait_armed = False
        self._emit("lobby", "Back in the lobby.")

    def _ghosts_on(self, target_pid: str) -> List[Player]:
        return [p for p in self.players if (not p.alive) and p.haunt_target == target_pid]

    # ---------------- Simultaneous Modes (Path A, Classic Liar's, Shootout) ----------------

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
        self.vote_tally = {}
        self.verdict_text = ""
        self.headline = ""
        self.played_white_san = None
        self.played_black_san = None
        self.reveal_moves = False
        self.resolve_ready = False
        self.pull_queue = []
        self.last_shot = None
        self.pull_pause_until = 0.0
        self.dof_faster_pid = None
        self.dof_slower_pid = None
        self.dof_better_pid = None
        self.dof_worse_pid = None
        self.dof_gap_text = ""
        self.dof_doubled = False
        alive_pids = {p.pid for p in self.alive_players()}
        for p in self.players:
            p.clock_ms = float(self.turn_seconds * 1000)
            p.locked = not p.alive
            p.locked_at = 0.0
            p.timed_out = False
            p.locked_clock_ms = 0.0
            p.move_uci = None
            p.move_san = None
            p.piece_type = None
            p.is_blunder = False
            p.blunder_reason = ""
            p.eval_display = ""
            p.move_sort_key = 0
            p.move_score = None
            p.haunted_at_lock = []
            p.slam_used = False
            p.slam_shield_until = 0.0
            p.confess_choice = None
            p.vote_target = None
            p.bait_armed = False
            if p.alive or p.haunt_target not in alive_pids:
                p.haunt_target = None
        if self.turn_num > 1:
            self._emit("turn", f"Turn {self.turn_num}")

    def _check_snap(self) -> None:
        if self.is_untimed():
            return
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
            threading.Thread(
                target=self._run_eval_worker,
                args=(turn_snap, fen_snap, moves_snap),
                daemon=True,
            ).start()

    def _run_eval_worker(self, turn_snap: int, fen_snap: str, moves_snap: Dict[str, str]) -> None:
        board = Board(fen_snap)
        all_scores = ENGINE.evaluate_all(fen_snap, movetime_ms=550, depth=10)
        # Ensure every submitted move is scored at the same consistent depth
        for uci in set(moves_snap.values()):
            if uci not in all_scores:
                m = Move.from_uci(uci)
                if not m:
                    continue
                b2 = board.copy()
                b2.push(m)
                if b2.is_game_over():
                    all_scores[uci] = EvalScore(mate=1) if b2.in_check() else EvalScore(cp=0)
                else:
                    _, opp = ENGINE.evaluate(b2.fen(), movetime_ms=180, depth=9)
                    all_scores[uci] = opp.negated()

        if all_scores:
            best_uci = max(all_scores, key=lambda u: all_scores[u].sort_key())
            best_score = all_scores[best_uci]
        else:
            best_uci, best_score = ENGINE.evaluate(fen_snap, movetime_ms=250, depth=10)

        with self.lock:
            if self.turn_num != turn_snap or self.phase != "evaluating":
                return
            now = time.monotonic()
            self.best_move_uci = best_uci
            bm = Move.from_uci(best_uci) if best_uci else None
            self.best_move_san = board.san(bm) if bm else None

            threshold_cp = self.current_blunder_cp()
            self.timed_out_pids = []
            self.secret_blunder_pids = []
            submitted: List[Player] = []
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
                    sc = all_scores.get(p.move_uci, best_score)
                    p.move_sort_key = sc.sort_key()
                    p.move_score = sc
                    bl, reason = is_blunder(best_score, sc, threshold_cp)
                    p.is_blunder = bl
                    p.blunder_reason = reason
                    p.eval_display = sc.display()
                    submitted.append(p)
                    if bl:
                        self.secret_blunder_pids.append(p.pid)

            alive_count = len(self.alive_players())
            if self.mode == "shootout":
                self.effective_mode = "shootout"
            elif self.mode == "path_a" and alive_count == 2:
                self.effective_mode = "dof"
            elif alive_count < 3:
                self.effective_mode = "shootout"
            else:
                self.effective_mode = self.mode  # "path_a" or "liars"

            if self.effective_mode == "dof":
                self._enter_dof_after_eval(now, submitted)
                return

            # Path A: on a quiet turn (no blunders, no timeouts), weakest move becomes the secret liar
            if self.effective_mode == "path_a" and not self.secret_blunder_pids and not self.timed_out_pids and submitted:
                best_key = max(p.move_sort_key for p in submitted)
                worst_key = min(p.move_sort_key for p in submitted)
                if best_key - worst_key < TIE_GAP_CP:
                    self._enter_resolve(now, "Tie (all moves within 0.3 pawns) — nobody pulls.")
                    return
                worst_cands = [p for p in submitted if p.move_sort_key == worst_key]
                chosen = random.choice(worst_cands)
                chosen.is_blunder = True
                chosen.blunder_reason = f"weakest move ({chosen.blunder_reason})"
                self.secret_blunder_pids.append(chosen.pid)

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
                random.shuffle(offenders)  # Fair tie order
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
            elif self.effective_mode == "path_a":
                self._enter_path_a_after_eval(now)
            else:
                # Classic Liar's Table (Path B)
                if not self.secret_blunder_pids:
                    self.pull_queue = [
                        {"pid": pid, "pulls": 1, "gun": "shared", "reason": "Timed out"}
                        for pid in self.timed_out_pids
                    ]
                    self.after_pulls = "resolve"
                    self.headline = "No hidden blunders — timed-out players pull."
                    self._enter_pull(now)
                    return
                self.phase = "confess"
                self.phase_deadline = 0.0 if self.is_untimed() else (now + CONFESS_SEC)
                n = len(self.secret_blunder_pids)
                self.headline = f"{n} hidden {'blunder' if n == 1 else 'blunders'} — confess or lie."
                self._emit("bell", self.headline)

    def _enter_dof_after_eval(self, now: float, submitted: List[Player]) -> None:
        self.clean_streak = 0
        if self.timed_out_pids or len(submitted) < 2:
            self.reveal_moves = True
            offenders = list(self.timed_out_pids) or [p.pid for p in self.alive_players() if not p.move_uci]
            random.shuffle(offenders)
            self.pull_queue = [{"pid": pid, "pulls": 1, "gun": "shared", "reason": "Timed out"} for pid in offenders]
            self.after_pulls = "resolve"
            self.headline = "Timed out — pull the trigger."
            self._enter_pull(now)
            return

        pa, pb = submitted[0], submitted[1]
        gap_cp = abs(pa.move_sort_key - pb.move_sort_key)
        if gap_cp < TIE_GAP_CP:
            pa.is_blunder = False
            pb.is_blunder = False
            self._enter_resolve(now, "Tie (within 0.3 pawns) — nobody pulls.")
            return

        if pa.move_sort_key > pb.move_sort_key:
            better, worse = pa, pb
        else:
            better, worse = pb, pa
        better.is_blunder = False
        worse.is_blunder = True

        has_mate = (pa.move_score is not None and pa.move_score.mate is not None) or (
            pb.move_score is not None and pb.move_score.mate is not None
        )
        if has_mate and gap_cp > 50000:
            self.dof_gap_text = "One of you missed or allowed mate."
        else:
            self.dof_gap_text = f"One of you is {gap_cp / 100.0:.1f} pawns worse."

        if self.gun_chambers and sum(1 for c in self.gun_chambers if c) == len(self.gun_chambers):
            self.reveal_moves = True
            self.verdict_text = f"Next chamber is guaranteed live! {worse.name} was worse ({worse.move_san}) — pulls once."
            self.headline = self.verdict_text
            self.pull_queue = [{"pid": worse.pid, "pulls": 1, "gun": "shared", "reason": "Worse move (live chamber)"}]
            self.after_pulls = "resolve"
            self._emit("verdict", self.verdict_text)
            self._enter_pull(now)
            return

        ta = pa.locked_at if pa.locked_at > 0 else float("inf")
        tb = pb.locked_at if pb.locked_at > 0 else float("inf")
        if ta < tb:
            faster, slower = pa, pb
        elif tb < ta:
            faster, slower = pb, pa
        else:
            pair = [pa, pb]
            random.shuffle(pair)
            faster, slower = pair[0], pair[1]

        self.dof_faster_pid = faster.pid
        self.dof_slower_pid = slower.pid
        self.dof_better_pid = better.pid
        self.dof_worse_pid = worse.pid
        self.dof_doubled = False
        self.phase = "dof_first"
        self.phase_deadline = 0.0 if self.is_untimed() else (now + DOF_SEC)
        self.headline = self.dof_gap_text
        self._emit("bell", self.dof_gap_text)

    def _resolve_dof_first(self, now: float, choice: str) -> None:
        faster = self.get_player(self.dof_faster_pid or "")
        worse = self.get_player(self.dof_worse_pid or "")
        if not faster or not worse:
            self._enter_resolve(now, "Round ended.")
            return
        if choice == "double":
            self.dof_doubled = True
            self.phase = "dof_second"
            self.phase_deadline = 0.0 if self.is_untimed() else (now + DOF_SEC)
            self.headline = f"{faster.name} DOUBLED to 2 pulls!"
            self._emit("snap", self.headline)
            return
        self.reveal_moves = True
        self.verdict_text = f"{faster.name} chose SHOW (1 pull). {worse.name} was worse ({worse.move_san}) — pulls once."
        self.headline = self.verdict_text
        self.pull_queue = [{"pid": worse.pid, "pulls": 1, "gun": "shared", "reason": "Worse move (Show)"}]
        self.after_pulls = "resolve"
        self._emit("verdict", self.verdict_text)
        self._enter_pull(now)

    def _resolve_dof_second(self, now: float, choice: str) -> None:
        faster = self.get_player(self.dof_faster_pid or "")
        slower = self.get_player(self.dof_slower_pid or "")
        worse = self.get_player(self.dof_worse_pid or "")
        if not faster or not slower or not worse:
            self._enter_resolve(now, "Round ended.")
            return
        self.reveal_moves = True
        if choice == "call":
            self.verdict_text = f"{slower.name} CALLED (2 pulls)! {worse.name} was worse ({worse.move_san}) — pulls twice."
            self.pull_queue = [{"pid": worse.pid, "pulls": 2, "gun": "shared", "reason": "Worse move (Doubled)"}]
        else:
            if faster.pid == worse.pid:
                bluff_note = f" {faster.name} was BLUFFING ({faster.move_san} was worse)!"
            else:
                bluff_note = f" {faster.name} really had the better move ({faster.move_san})."
            self.verdict_text = f"{slower.name} FOLDED — takes 1 pull.{bluff_note}"
            self.pull_queue = [{"pid": slower.pid, "pulls": 1, "gun": "shared", "reason": "Folded"}]
        self.headline = self.verdict_text
        self.after_pulls = "resolve"
        self._emit("verdict", self.verdict_text)
        self._enter_pull(now)

    def _enter_path_a_after_eval(self, now: float) -> None:
        self.hidden_blunder_pids = list(self.secret_blunder_pids)
        clean_alive = [p for p in self.alive_players() if p.pid not in self.hidden_blunder_pids and p.pid not in self.timed_out_pids]
        # If no hidden blunder or nobody left clean -> skip vote, offenders pull 1 shared
        if not self.hidden_blunder_pids or not clean_alive:
            offenders = self.timed_out_pids + self.hidden_blunder_pids
            random.shuffle(offenders)
            self.reveal_moves = True
            self.pull_queue = [
                {"pid": pid, "pulls": 1, "gun": "shared", "reason": "Timed out" if pid in self.timed_out_pids else "Blunder"}
                for pid in offenders
            ]
            self.after_pulls = "resolve"
            self.headline = "Everyone slipped — pull the trigger." if self.hidden_blunder_pids else "Timed-out players pull."
            self._enter_pull(now)
            return

        if self.timed_out_pids:
            to_list = list(self.timed_out_pids)
            random.shuffle(to_list)
            self.pull_queue = [{"pid": pid, "pulls": 1, "gun": "shared", "reason": "Timed out"} for pid in to_list]
            self.after_pulls = "vote"
            self.headline = "Timed-out players pull first — then everyone votes."
            self._enter_pull(now)
        else:
            self._enter_vote(now)

    def _enter_vote(self, now: float) -> None:
        self.hidden_blunder_pids = [pid for pid in self.hidden_blunder_pids if (p := self.get_player(pid)) and p.alive]
        clean_alive = [p for p in self.alive_players() if p.pid not in self.hidden_blunder_pids and p.pid not in self.timed_out_pids]
        if len(self.alive_players()) < 3 or not self.hidden_blunder_pids or not clean_alive:
            if self.hidden_blunder_pids:
                self.reveal_moves = True
                self.pull_queue = [{"pid": pid, "pulls": 1, "gun": "shared", "reason": "Blunder"} for pid in self.hidden_blunder_pids]
                self.after_pulls = "resolve"
                self._enter_pull(now)
            else:
                self._enter_resolve(now, "No hidden blunder left.")
            return
        self.phase = "vote"
        self.phase_deadline = 0.0 if self.is_untimed() else (now + VOTE_SEC)
        self.vote_tally = {}
        for p in self.players:
            p.vote_target = None
            p.bait_armed = False
        cnt = len(self.hidden_blunder_pids)
        self.headline = f"{cnt} {'liar' if cnt == 1 else 'liars'} — argue and point!"
        self._emit("bell", self.headline)

    def _resolve_vote(self, now: float) -> None:
        voters = [p for p in self.alive_players() if p.pid not in self.timed_out_pids]
        tally: Dict[str, List[str]] = {}
        counts: Counter[str] = Counter()
        valid_ids = {p.pid for p in voters}
        for v in voters:
            if v.vote_target and v.vote_target in valid_ids and v.vote_target != v.pid:
                counts[v.vote_target] += 1
                tally.setdefault(v.vote_target, []).append(v.name)
        self.vote_tally = tally
        self.reveal_moves = True

        if not counts:
            self.verdict_text = "Nobody voted — random player pulls once."
            pick = random.choice(voters) if voters else random.choice(self.alive_players())
            self.pull_queue = [{"pid": pick.pid, "pulls": 1, "gun": "shared", "reason": "No vote"}]
        else:
            top_n = max(counts.values())
            top_pids = [pid for pid, c in counts.items() if c == top_n]
            accused_pid = random.choice(top_pids)
            accused = self.get_player(accused_pid)
            assert accused is not None
            tie_note = " (tie-break)" if len(top_pids) > 1 else ""
            if accused_pid in self.hidden_blunder_pids:
                self.verdict_text = f"CAUGHT{tie_note}! {accused.name} lied — pulls once."
                self.pull_queue = [{"pid": accused_pid, "pulls": 1, "gun": "shared", "reason": "Caught lying"}]
            elif accused.bait_armed:
                self.verdict_text = f"BAIT TRAP{tie_note}! {accused.name} was clean — everyone else pulls once!"
                others = [p.pid for p in self.alive_players() if p.pid != accused_pid]
                random.shuffle(others)
                self.pull_queue = [{"pid": pid, "pulls": 1, "gun": "shared", "reason": f"Baited by {accused.name}" } for pid in others]
            else:
                wrong_clean = [
                    v.pid for v in voters
                    if v.vote_target == accused_pid and v.pid not in self.hidden_blunder_pids
                ]
                random.shuffle(wrong_clean)
                if not wrong_clean:
                    others = [p.pid for p in self.alive_players() if p.pid != accused_pid]
                    wrong_clean = [random.choice(others)] if others else []
                self.verdict_text = f"WRONG{tie_note}! {accused.name} was clean — wrong voters pull once."
                self.pull_queue = [{"pid": pid, "pulls": 1, "gun": "shared", "reason": "Wrong vote"} for pid in wrong_clean]

        self.headline = self.verdict_text
        self.after_pulls = "resolve"
        self._emit("verdict", self.verdict_text)
        self._enter_pull(now)

    # --- Classic Liar's Table (Path B) helpers ---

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
        random.shuffle(queue)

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
        self.hidden_blunder_pids = [pid for pid in self.hidden_blunder_pids if (p := self.get_player(pid)) and p.alive]
        alive = self.alive_players()
        if len(alive) < 2 or not self.hidden_blunder_pids:
            self._enter_resolve(now, "No hidden blunders left.")
            return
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
            # Fix 0-pull escape bug: if Bell-holder is the remaining liar, they pull once
            if chosen.pid in self.hidden_blunder_pids:
                self.reveal_moves = True
                self.verdict_text = f"No other suspect — {chosen.name} is exposed and pulls once."
                self.headline = self.verdict_text
                self.pull_queue = [{"pid": chosen.pid, "pulls": 1, "gun": "shared", "reason": "Exposed liar"}]
                self.after_pulls = "resolve"
                self._enter_pull(now)
            else:
                self._enter_resolve(now, "No eligible suspect left.")
            return
        self.phase = "accuse"
        self.phase_deadline = 0.0 if self.is_untimed() else (now + ACCUSE_SEC)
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

    # ---------------- Path C: Move-Card Bluff ----------------

    def _start_cards_hand(self, now: float) -> None:
        self.turn_num += 1
        self.cards_dir = -self.cards_dir
        self.phase = "evaluating"
        self.effective_mode = "cards"
        self.headline = "Dealing move cards..."
        self.verdict_text = ""
        self.cards_last_drop = None
        self.cards_pile = []
        self.cards_flip_result = None
        self.cards_pending_pull = []
        self.cards_must_call = False
        self.cards_active_pid = None
        self.cards_sneaked = []
        self.played_white_san = None
        self.played_black_san = None
        self.last_shot = None
        self.pull_queue = []
        self.pull_pause_until = 0.0
        self.resolve_ready = False
        alive_pids = {p.pid for p in self.alive_players()}
        for p in self.players:
            p.hand = []
            p.hand_safe = not p.alive
            p.clock_ms = float(self.turn_seconds * 1000)
            p.slam_used = False
            p.slam_shield_until = 0.0
            p.timed_out = False
            p.is_blunder = False
            p.haunted_at_lock = []
            p.bait_armed = False
            if p.alive or p.haunt_target not in alive_pids:
                p.haunt_target = None

        fen_snap = self.board.fen()
        turn_snap = self.turn_num
        fallback_fens = MIDDLEGAME_FENS[:]
        random.shuffle(fallback_fens)
        threading.Thread(
            target=self._run_deal_cards_worker,
            args=(turn_snap, fen_snap, fallback_fens[:3]),
            daemon=True,
        ).start()

    def _build_cards_deck(self, fen: str):
        b = Board(fen)
        if b.turn != 1 or b.is_game_over():
            return None
        scores = ENGINE.evaluate_all(fen, movetime_ms=650, depth=10)
        if len(scores) < 20:
            # Fill any missing legal moves with fallback scores if Stockfish was slow on 0.1 CPU
            fb = b.legal_moves()
            if len(fb) < 20:
                return None
            for m in fb:
                u = m.to_uci()
                if u not in scores:
                    b2 = b.copy()
                    b2.push(m)
                    scores[u] = EvalScore(cp=0) if b2.is_game_over() else EvalScore(cp=-300)
        best_uci = max(scores, key=lambda u: scores[u].sort_key())
        best_sc = scores[best_uci]
        ranked = sorted(scores.items(), key=lambda kv: eval_drop_cp(best_sc, kv[1]))
        strict_safe = [(u, s) for u, s in ranked if eval_drop_cp(best_sc, s) <= CARDS_SAFE_MAX_CP]
        strict_bl = [(u, s) for u, s in ranked if eval_drop_cp(best_sc, s) >= CARDS_BLUNDER_MIN_CP]

        is_strict = len(strict_safe) >= CARDS_DECK_SAFE and len(strict_bl) >= CARDS_DECK_BLUNDER
        chosen_safe = random.sample(strict_safe, CARDS_DECK_SAFE) if len(strict_safe) >= CARDS_DECK_SAFE else list(strict_safe)
        chosen_safe_set = {u for u, _ in chosen_safe}
        if len(chosen_safe) < CARDS_DECK_SAFE:
            for u, s in ranked:
                if u not in chosen_safe_set:
                    chosen_safe.append((u, s))
                    chosen_safe_set.add(u)
                    if len(chosen_safe) == CARDS_DECK_SAFE:
                        break

        bl_pool = [(u, s) for u, s in strict_bl if u not in chosen_safe_set]
        chosen_bl = random.sample(bl_pool, CARDS_DECK_BLUNDER) if len(bl_pool) >= CARDS_DECK_BLUNDER else list(bl_pool)
        chosen_bl_set = {u for u, _ in chosen_bl}
        if len(chosen_bl) < CARDS_DECK_BLUNDER:
            for u, s in reversed(ranked):
                if u not in chosen_safe_set and u not in chosen_bl_set:
                    chosen_bl.append((u, s))
                    chosen_bl_set.add(u)
                    if len(chosen_bl) == CARDS_DECK_BLUNDER:
                        break

        deck: List[Dict[str, Any]] = []
        for u, s in chosen_safe:
            m = Move.from_uci(u)
            assert m is not None
            deck.append({
                "id": _rand_id(8),
                "uci": u,
                "san": b.san(m),
                "src": m.src,
                "dst": m.dst,
                "is_blunder": False,
                "drop_label": _drop_label(eval_drop_cp(best_sc, s), s, best_sc),
            })
        for u, s in chosen_bl:
            m = Move.from_uci(u)
            assert m is not None
            deck.append({
                "id": _rand_id(8),
                "uci": u,
                "san": b.san(m),
                "src": m.src,
                "dst": m.dst,
                "is_blunder": True,
                "drop_label": _drop_label(eval_drop_cp(best_sc, s), s, best_sc),
            })
        random.shuffle(deck)
        safe_pool = [u for u, _ in chosen_safe]
        return fen, deck, safe_pool, is_strict

    def _run_deal_cards_worker(self, turn_snap: int, fen_snap: str, backups: List[str]) -> None:
        result = self._build_cards_deck(fen_snap)
        reset_board = False
        if result is None or not result[3]:
            for bf in backups:
                cand = self._build_cards_deck(bf)
                if cand is not None and (result is None or cand[3]):
                    result = cand
                    reset_board = True
                    if cand[3]:
                        break
        if result is None:
            result = self._build_cards_deck(MIDDLEGAME_FENS[0])
            reset_board = True
        assert result is not None
        used_fen, deck, safe_pool, _ = result

        with self.lock:
            if self.turn_num != turn_snap or self.phase != "evaluating" or self.mode != "cards":
                return
            now = time.monotonic()
            if reset_board:
                self.board = Board(used_fen)
                self.last_move_squares = []
                self.high_eval_streak = 0
                self.board_reset_msg = "Loaded a sharper board for the new hand."
            alive = self.alive_players()
            if len(alive) < 2:
                self._enter_gameover()
                return
            hand_size = 4 if len(alive) <= 4 else (3 if len(alive) <= 6 else 2)
            self.cards_max_drop = 3 if len(alive) <= 4 else 2
            self.cards_safe_pool = safe_pool
            self.cards_deck_safe_n = CARDS_DECK_SAFE
            self.cards_deck_blunder_n = CARDS_DECK_BLUNDER

            cursor = 0
            for p in alive:
                p.hand = deck[cursor:cursor + hand_size]
                p.hand_safe = False
                cursor += hand_size

            # Rotate starter each hand
            n = len(self.players)
            starter = alive[0]
            for step in range(1, n + 1):
                idx = (self.cards_start_idx + step) % n
                if self.players[idx].alive:
                    self.cards_start_idx = idx
                    starter = self.players[idx]
                    break
            self.cards_active_pid = starter.pid
            self.cards_must_call = False
            self.phase = "cards_peek"
            self.last_tick = now
            self.phase_deadline = now + CARDS_PEEK_SEC
            self.headline = f"Hand {self.turn_num} — inspect your {hand_size} moves."
            if self.turn_num > 1:
                self._emit("turn", self.headline)

    def _next_cards_holder(self, from_pid: str) -> Optional[Player]:
        n = len(self.players)
        start = next((i for i, p in enumerate(self.players) if p.pid == from_pid), 0)
        for step in range(1, n + 1):
            idx = (start + step * self.cards_dir) % n
            cand = self.players[idx]
            if cand.alive and len(cand.hand) > 0:
                return cand
        return None

    def cards_play(self, p: Player, card_ids: List[str], arm_bait: bool, now: float) -> Optional[str]:
        if self.phase != "cards_turn" or self.cards_active_pid != p.pid:
            return "Not your turn."
        if self.cards_must_call:
            return "You're the last hand — you must call LIAR!"
        if not isinstance(card_ids, list) or not (1 <= len(card_ids) <= self.cards_max_drop):
            return f"Pick between 1 and {self.cards_max_drop} cards."
        if len(set(card_ids)) != len(card_ids):
            return "Duplicate cards selected."
        by_id = {c["id"]: c for c in p.hand}
        if any(cid not in by_id for cid in card_ids):
            return "Card not in your hand."
        remaining = len(p.hand) - len(card_ids)
        if arm_bait:
            if p.bait_left <= 0:
                return "No Bait Token left."
            if remaining < 1:
                return "Can't arm Bait on your very last card."
            p.bait_left -= 1

        dropped = [by_id[cid] for cid in card_ids]
        drop_set = set(card_ids)
        p.hand = [c for c in p.hand if c["id"] not in drop_set]
        if self.cards_last_drop:
            # Previously uncalled drop goes into the discard pile (revealed for laughs after hand)
            self.cards_pile.extend(self.cards_last_drop["cards"])
        self.cards_last_drop = {
            "pid": p.pid,
            "name": p.name,
            "cards": dropped,
            "baited": bool(arm_bait),
        }
        p.haunted_at_lock = [g.pid for g in self._ghosts_on(p.pid)]
        if remaining == 0:
            p.hand_safe = True
        self._emit("drop", f"{p.name} dropped {len(dropped)} as \"ALL SAFE\".")

        holders = [x for x in self.alive_players() if len(x.hand) > 0]
        if not holders:
            self._enter_resolve(now, "Hand emptied — dealing next hand.")
            return None
        if len(holders) == 1 and holders[0].pid != p.pid:
            nxt = holders[0]
            self.cards_active_pid = nxt.pid
            self.cards_must_call = True
            nxt.clock_ms = float(self.turn_seconds * 1000)
            self.headline = f"Last hand! {nxt.name} must call LIAR! on {p.name}."
            return None
        nxt = self._next_cards_holder(p.pid)
        if not nxt or nxt.pid == p.pid:
            self._enter_resolve(now, "Hand ended.")
            return None
        self.cards_active_pid = nxt.pid
        self.cards_must_call = False
        nxt.clock_ms = float(self.turn_seconds * 1000)
        self.headline = f"{nxt.name}'s turn — drop 1–{self.cards_max_drop} or call LIAR!"
        return None

    def cards_call(self, caller: Player, now: float) -> Optional[str]:
        if self.phase != "cards_turn" or self.cards_active_pid != caller.pid:
            return "Not your turn."
        if not self.cards_last_drop or self.cards_last_drop["pid"] == caller.pid:
            return "Nobody has dropped yet."
        drop = self.cards_last_drop
        dropper = self.get_player(drop["pid"])
        dropped = drop["cards"]
        any_blunder = any(c["is_blunder"] for c in dropped)
        baited = bool(drop["baited"])

        if any_blunder and dropper and dropper.alive:
            victim = dropper
            victim.is_blunder = True  # enables ghost assist credit if haunted
            pulls = 2 if baited else 1
            reason = "Bait backfired!" if baited else "Caught bluffing"
            verdict = (
                f"BAIT BACKFIRE! {dropper.name} bluffed with Bait — pulls twice!"
                if baited else f"CAUGHT! {dropper.name} dropped a blunder — pulls once."
            )
        else:
            victim = caller
            pulls = 2 if baited else 1
            reason = f"Baited by {drop['name']}" if baited else "Wrong LIAR! call"
            verdict = (
                f"BAIT TRAP! {drop['name']} was all safe — {caller.name} pulls twice!"
                if baited else f"ALL SAFE! {caller.name} guessed wrong — pulls once."
            )

        self.cards_sneaked = [
            f"{c['san']} ({c['drop_label']})" for c in self.cards_pile if c["is_blunder"]
        ][:5]
        self.cards_flip_result = {
            "caller_name": caller.name,
            "dropper_name": drop["name"],
            "cards": [
                {"san": c["san"], "src": c["src"], "dst": c["dst"], "is_blunder": c["is_blunder"], "drop_label": c["drop_label"]}
                for c in dropped
            ],
            "any_blunder": any_blunder,
            "baited": baited,
            "victim_name": victim.name,
            "pulls": pulls,
            "reason": reason,
        }
        self.cards_pending_pull = [{"pid": victim.pid, "pulls": pulls, "gun": "personal", "reason": reason}]
        self.verdict_text = verdict
        self.headline = verdict
        self.phase = "cards_flip"
        self.phase_deadline = now + 1.8 + 0.85 * len(dropped)
        self._emit("bell", f"{caller.name} called LIAR! on {drop['name']}!")
        return None

    # ---------------- Shared Pull / Resolve / Game Over ----------------

    def _enter_pull(self, now: float) -> None:
        self._drop_dead_from_queue()
        if len(self.alive_players()) <= 1:
            self._enter_gameover()
            return
        if not self.pull_queue:
            if self.after_pulls == "accuse":
                self._enter_accuse(now)
            elif self.after_pulls == "vote":
                self._enter_vote(now)
            else:
                self._enter_resolve(now, self.verdict_text or self.headline or "Turn finished.")
            return
        self.phase = "pull"
        self.pull_pause_until = 0.0
        self.phase_deadline = 0.0 if self.is_untimed() else (now + PULL_TIMEOUT_SEC)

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
        elif gun == "personal":
            if not p.personal_chambers:
                p.personal_chambers = self._init_personal_gun(5 if len(self.players) >= 5 else 6)
            bang = p.personal_chambers.pop(0)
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
            p.hand = []
            self.deaths += 1
            if gun in ("shared", "fresh"):
                # Fix: fresh-gun confession death also updates shared gun bullet tier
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
        self.phase_deadline = 0.0 if self.is_untimed() else (now + PULL_PAUSE_SEC + PULL_TIMEOUT_SEC)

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

        if self.mode == "cards":
            rev_safe = [
                c["uci"] for c in (self.cards_last_drop["cards"] if self.cards_last_drop else [])
                if not c["is_blunder"]
            ]
            chosen_uci = rev_safe[0] if rev_safe else (random.choice(self.cards_safe_pool) if self.cards_safe_pool else None)
        else:
            safe_moves = [
                p.move_uci for p in self.players
                if p.move_uci and (not p.timed_out) and (not p.is_blunder)
            ]
            chosen_uci = random.choice(safe_moves) if safe_moves else self.best_move_uci

        fen_snap = self.board.fen()
        turn_snap = self.turn_num
        threading.Thread(
            target=self._run_advance_board,
            args=(turn_snap, fen_snap, chosen_uci),
            daemon=True,
        ).start()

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
            reply_uci, reply_score = ENGINE.evaluate(b.fen(), movetime_ms=260, depth=10)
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
        self.headline = f"{alive[0].name} survives the table." if len(alive) == 1 else "Nobody survived."
        self._emit("gameover", self.headline)

    def tick(self, now: Optional[float] = None) -> None:
        if now is None:
            now = time.monotonic()
        with self.lock:
            dt_ms = max(0.0, (now - self.last_tick) * 1000.0)
            self.last_tick = now

            if self.phase == "thinking":
                if not self.is_untimed():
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
                # Fix timing leak: wait for ALL alive non-timed-out players to click (including decoy) or timeout
                eligible = [p for p in self.alive_players() if p.pid not in self.timed_out_pids]
                all_done = all(p.confess_choice in ("confess", "lie", "decoy") for p in eligible)
                if all_done or (not self.is_untimed() and now >= self.phase_deadline):
                    self._finish_confess(now)

            elif self.phase == "accuse":
                if not self.is_untimed() and now >= self.phase_deadline:
                    self._resolve_accusation(now, None)

            elif self.phase == "vote":
                voters = [p for p in self.alive_players() if p.pid not in self.timed_out_pids]
                if all(p.vote_target is not None for p in voters) or (not self.is_untimed() and now >= self.phase_deadline):
                    self._resolve_vote(now)

            elif self.phase == "dof_first":
                if not self.is_untimed() and now >= self.phase_deadline:
                    self._resolve_dof_first(now, "show")

            elif self.phase == "dof_second":
                if not self.is_untimed() and now >= self.phase_deadline:
                    self._resolve_dof_second(now, "fold")

            elif self.phase == "cards_peek":
                if now >= self.phase_deadline:
                    self.phase = "cards_turn"
                    ap = self.get_player(self.cards_active_pid or "")
                    if ap:
                        ap.clock_ms = float(self.turn_seconds * 1000)
                        self.headline = f"{ap.name}'s turn — drop 1–{self.cards_max_drop} as \"ALL SAFE\"."

            elif self.phase == "cards_turn":
                ap = self.get_player(self.cards_active_pid or "")
                if ap and ap.alive and not self.is_untimed():
                    ghosts = self._ghosts_on(ap.pid)
                    rate = min(GHOST_RATE_CAP_CARDS, 1.0 + GHOST_RATE_STEP * len(ghosts))
                    ap.clock_ms = max(0.0, ap.clock_ms - dt_ms * rate)
                    if ap.clock_ms <= 0.0:
                        if self.cards_must_call and self.cards_last_drop:
                            self.cards_call(ap, now)
                        else:
                            ap.timed_out = True
                            ap.haunted_at_lock = [g.pid for g in ghosts]
                            self.verdict_text = f"{ap.name} ran out of time — pulls once."
                            self.headline = self.verdict_text
                            self.pull_queue = [{"pid": ap.pid, "pulls": 1, "gun": "personal", "reason": "Timed out"}]
                            self.after_pulls = "resolve"
                            self._enter_pull(now)

            elif self.phase == "cards_flip":
                if now >= self.phase_deadline:
                    self.pull_queue = list(self.cards_pending_pull)
                    self.cards_pending_pull = []
                    self.after_pulls = "resolve"
                    self._enter_pull(now)

            elif self.phase == "pull":
                if self.pull_pause_until > 0.0:
                    if now >= self.pull_pause_until:
                        self.pull_pause_until = 0.0
                        if len(self.alive_players()) <= 1:
                            self._enter_gameover()
                        elif not self.pull_queue:
                            if self.after_pulls == "accuse":
                                self._enter_accuse(now)
                            elif self.after_pulls == "vote":
                                self._enter_vote(now)
                            else:
                                self._enter_resolve(now, self.verdict_text or "Turn finished.")
                        else:
                            self.phase_deadline = 0.0 if self.is_untimed() else (now + PULL_TIMEOUT_SEC)
                else:
                    if not self.is_untimed() and now >= self.phase_deadline:
                        self.execute_pull(now)

            elif self.phase == "resolve":
                if self.resolve_ready and now >= self.phase_deadline:
                    if self.mode == "cards":
                        self._start_cards_hand(now)
                    else:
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
            if self.mode != "cards" and self.phase == "thinking" and me and me.alive and not me.locked and self.board.turn == 1:
                for m in self.board.legal_moves():
                    legal_map.setdefault(str(m.src), []).append({"dst": m.dst, "promo": m.promo, "uci": m.to_uci()})

            valid_targets = {p.pid for p in self._valid_accuse_targets()} if self.phase == "accuse" else set()
            voters_ids = {p.pid for p in self.alive_players() if p.pid not in self.timed_out_pids}
            players_out = []
            for p in self.players:
                is_self = p.pid == pid
                ghosts = self._ghosts_on(p.pid)
                if self.mode == "cards":
                    active = p.pid == self.cards_active_pid and self.phase == "cards_turn"
                    rate = min(GHOST_RATE_CAP_CARDS, 1.0 + GHOST_RATE_STEP * len(ghosts)) if active else 1.0
                else:
                    rate = 1.0 + GHOST_RATE_STEP * len(ghosts) if (self.phase == "thinking" and p.alive and not p.locked) else 1.0
                show_secret = self.reveal_moves or (is_self and self.phase in ("confess", "accuse", "vote", "pull"))
                show_clue = self.phase in ("confess", "accuse", "vote", "pull", "resolve", "gameover")
                hide_bait_spend = (
                    (not is_self) and (
                        (self.phase == "vote" and p.bait_armed)
                        or (self.phase == "cards_turn" and self.cards_last_drop is not None and self.cards_last_drop["pid"] == p.pid and self.cards_last_drop["baited"])
                    )
                )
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
                    "locked_clock_ms": int(round(p.locked_clock_ms)) if self.effective_mode != "path_a" else None,
                    "piece_type": p.piece_type if (show_clue and self.mode != "cards") else None,
                    "move_san": p.move_san if ((show_secret or (is_self and p.locked)) and self.mode != "cards") else None,
                    "is_blunder": p.is_blunder if (show_secret and self.mode != "cards") else None,
                    "blunder_reason": p.blunder_reason if (show_secret and self.mode != "cards") else None,
                    "confessed": p.pid in self.confessed_pids,
                    "confess_choice": p.confess_choice if is_self else None,
                    "voted": p.vote_target is not None if self.phase == "vote" else False,
                    "vote_target": p.vote_target if is_self else None,
                    "votes_received": self.vote_tally.get(p.pid, []) if self.reveal_moves else [],
                    "bait_left": p.bait_left + (1 if hide_bait_spend else 0),
                    "bait_armed": p.bait_armed if (is_self or self.reveal_moves) else False,
                    "haunted_by": [g.name for g in ghosts],
                    "haunt_target": p.haunt_target,
                    "haunt_kills": p.haunt_kills,
                    "slam_used": p.slam_used if is_self else False,
                    "slam_shield_ms": max(0, int(round((p.slam_shield_until - now) * 1000))),
                    "has_bell": p.pid == self.bell_pid and self.phase == "accuse",
                    "can_accuse": p.pid in valid_targets and pid == self.bell_pid and self.phase == "accuse",
                    "can_vote": self.phase == "vote" and pid in voters_ids and p.pid in voters_ids and not is_self and (me is not None and me.vote_target is None),
                    "killed_by_ghosts": p.killed_by_ghosts,
                    # Path C public seat fields
                    "hand_count": len(p.hand),
                    "hand_safe": p.hand_safe,
                    "is_cards_active": p.pid == self.cards_active_pid and self.phase in ("cards_turn", "cards_peek"),
                    "personal_rem": len(p.personal_chambers),
                    "personal_live": sum(1 for c in p.personal_chambers if c),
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

            # Path C: ONLY send the caller's own unlabeled cards (never is_blunder, never dead spoilers!)
            my_hand = []
            if self.mode == "cards" and me and me.alive:
                my_hand = [{"id": c["id"], "uci": c["uci"], "san": c["san"], "src": c["src"], "dst": c["dst"]} for c in me.hand]

            last_drop_pub = None
            if self.mode == "cards" and self.cards_last_drop:
                last_drop_pub = {
                    "pid": self.cards_last_drop["pid"],
                    "name": self.cards_last_drop["name"],
                    "count": len(self.cards_last_drop["cards"]),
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
                "secret_blunder_count": len(self.secret_blunder_pids) if self.phase in ("confess", "accuse", "vote", "pull", "resolve") else 0,
                "headline": self.headline,
                "verdict_text": self.verdict_text,
                "best_move_san": self.best_move_san if (self.reveal_moves and self.mode != "cards") else None,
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
                "me_my_move": me.move_uci if (me and me.locked and not me.timed_out and self.mode != "cards") else None,
                "dof": {
                    "faster_pid": self.dof_faster_pid,
                    "faster_name": (fp.name if (fp := self.get_player(self.dof_faster_pid or "")) else "?"),
                    "slower_pid": self.dof_slower_pid,
                    "slower_name": (sp.name if (sp := self.get_player(self.dof_slower_pid or "")) else "?"),
                    "gap_text": self.dof_gap_text,
                    "doubled": self.dof_doubled,
                } if self.phase in ("dof_first", "dof_second") else None,
                # Path C fields
                "my_hand": my_hand,
                "cards_last_drop": last_drop_pub,
                "cards_pile_count": len(self.cards_pile) + (len(self.cards_last_drop["cards"]) if self.cards_last_drop else 0),
                "cards_must_call": self.cards_must_call,
                "cards_max_drop": self.cards_max_drop,
                "cards_deck_safe_n": self.cards_deck_safe_n,
                "cards_deck_blunder_n": self.cards_deck_blunder_n,
                "cards_flip_result": self.cards_flip_result if self.phase in ("cards_flip", "pull", "resolve", "gameover") else None,
                "cards_sneaked": self.cards_sneaked if self.phase in ("resolve", "gameover") else [],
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
    s = "".join(ch for ch in str(raw or "").strip() if ch.isprintable())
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
        try:
            obj = json.loads(self.rfile.read(length).decode("utf-8"))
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
                    self._send_json({"error": "Server is full right now."}, HTTPStatus.SERVICE_UNAVAILABLE)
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
                if body.get("mode") in ("path_a", "liars", "cards", "shootout"):
                    room.mode = body["mode"]
                if body.get("turn_seconds") in (0, 10, 15, 20, 30, 45, 60):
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
                if room.mode == "cards" or room.phase != "thinking" or not p.alive or p.locked:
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
                p.locked_at = now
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
                is_active_sim = room.phase == "thinking" and p.alive and not p.locked
                is_active_cards = room.phase == "cards_turn" and p.alive and room.cards_active_pid == p.pid
                if not (is_active_sim or is_active_cards):
                    self._send_json({"error": "Can only slam while on the clock."}, HTTPStatus.CONFLICT)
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

            elif path == "/api/bait":
                if room.phase != "vote" or not p.alive or p.pid in room.timed_out_pids:
                    self._send_json({"error": "Can only arm Bait during voting."}, HTTPStatus.CONFLICT)
                    return
                if p.pid in room.hidden_blunder_pids:
                    self._send_json({"error": "Only clean players can arm Bait here."}, HTTPStatus.BAD_REQUEST)
                    return
                if p.bait_left <= 0 or p.bait_armed:
                    self._send_json({"error": "No Bait Token left."}, HTTPStatus.CONFLICT)
                    return
                p.bait_left -= 1
                p.bait_armed = True

            elif path == "/api/vote":
                if room.phase != "vote" or not p.alive or p.pid in room.timed_out_pids:
                    self._send_json({"error": "Not in vote phase."}, HTTPStatus.CONFLICT)
                    return
                if p.vote_target is not None:
                    self._send_json({"error": "Already voted."}, HTTPStatus.CONFLICT)
                    return
                target_pid = str(body.get("target_pid") or "")
                target = room.get_player(target_pid)
                if not target or not target.alive or target.pid == p.pid or target.pid in room.timed_out_pids:
                    self._send_json({"error": "Invalid suspect."}, HTTPStatus.BAD_REQUEST)
                    return
                p.vote_target = target_pid
                room.tick(now)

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

            elif path == "/api/cards_play":
                msg = room.cards_play(p, body.get("card_ids") or [], bool(body.get("arm_bait")), now)
                if msg:
                    self._send_json({"error": msg}, HTTPStatus.BAD_REQUEST)
                    return

            elif path == "/api/cards_call":
                msg = room.cards_call(p, now)
                if msg:
                    self._send_json({"error": msg}, HTTPStatus.BAD_REQUEST)
                    return

            elif path == "/api/dof":
                choice = str(body.get("choice") or "")
                if room.phase == "dof_first":
                    if p.pid != room.dof_faster_pid or choice not in ("show", "double"):
                        self._send_json({"error": "Not your choice right now."}, HTTPStatus.FORBIDDEN)
                        return
                    room._resolve_dof_first(now, choice)
                elif room.phase == "dof_second":
                    if p.pid != room.dof_slower_pid or choice not in ("call", "fold"):
                        self._send_json({"error": "Not your choice right now."}, HTTPStatus.FORBIDDEN)
                        return
                    room._resolve_dof_second(now, choice)
                else:
                    self._send_json({"error": "Not in Double-or-Fold phase."}, HTTPStatus.CONFLICT)
                    return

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
                if room.mode == "cards":
                    room._start_cards_hand(now)
                else:
                    room._start_turn(now)

            elif path == "/api/rematch":
                if p.pid != room.host_pid or room.phase == "lobby":
                    self._send_json({"error": "Only host can return to lobby."}, HTTPStatus.FORBIDDEN)
                    return
                room.return_to_lobby()

            elif path == "/api/leave":
                was_bell = p.pid == room.bell_pid and room.phase == "accuse"
                was_puller = bool(room.phase == "pull" and room.pull_queue and room.pull_queue[0]["pid"] == p.pid)
                was_cards_active = p.pid == room.cards_active_pid and room.phase == "cards_turn"
                was_last_drop = bool(room.cards_last_drop and room.cards_last_drop["pid"] == p.pid and room.phase == "cards_turn")
                nxt_cards = room._next_cards_holder(p.pid) if was_cards_active else None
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
                elif was_last_drop:
                    room._enter_resolve(now, "Last dropper left — dealing fresh hand.")
                elif was_cards_active:
                    if nxt_cards and nxt_cards.pid != p.pid:
                        room.cards_active_pid = nxt_cards.pid
                        nxt_cards.clock_ms = float(room.turn_seconds * 1000)
                    else:
                        room._enter_resolve(now, "Active player left — dealing fresh hand.")
                elif room.phase == "thinking":
                    room._check_snap()
                    room._maybe_finish_thinking()
                elif room.phase == "vote":
                    room.tick(now)
                elif room.phase == "confess":
                    room.tick(now)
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
    threading.Thread(target=_ticker_loop, daemon=True).start()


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
