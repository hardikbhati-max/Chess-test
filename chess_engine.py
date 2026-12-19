"""Pure-Python chess rules, Stockfish UCI client, and lightweight fallback eval.

Zero external Python dependencies so the prototype runs anywhere with Python 3.
When deployed via Docker on Render, it uses native Stockfish over UCI.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

FILES = "abcdefgh"
RANKS = "12345678"

# Piece codes: 0 empty, >0 White, <0 Black
EMPTY = 0
PAWN, KNIGHT, BISHOP, ROOK, QUEEN, KING = 1, 2, 3, 4, 5, 6

CHAR_TO_PIECE = {
    "P": PAWN, "N": KNIGHT, "B": BISHOP, "R": ROOK, "Q": QUEEN, "K": KING,
    "p": -PAWN, "n": -KNIGHT, "b": -BISHOP, "r": -ROOK, "q": -QUEEN, "k": -KING,
}
PIECE_TO_CHAR = {v: k for k, v in CHAR_TO_PIECE.items()}
PIECE_NAMES = {
    PAWN: "Pawn",
    KNIGHT: "Knight",
    BISHOP: "Bishop",
    ROOK: "Rook",
    QUEEN: "Queen",
    KING: "King",
}
PROMO_MAP = {"q": QUEEN, "r": ROOK, "b": BISHOP, "n": KNIGHT}

# Castling bitmask
WK, WQ, BK, BQ = 1, 2, 4, 8

KNIGHT_OFFSETS = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
KING_OFFSETS = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
BISHOP_DIRS = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
ROOK_DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]
QUEEN_DIRS = BISHOP_DIRS + ROOK_DIRS

START_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

# Curated tactical, roughly balanced middlegame positions (White to move).
# Starting here keeps turns exciting right away instead of slow opening moves.
MIDDLEGAME_FENS = [
    # All 12 are legally reachable, balanced, tactical middlegames (White to move)
    "r2q1rk1/1p1nbppp/p2pbn2/4p3/4P3/1NN1BP2/PPPQ2PP/2KR1B1R w - - 5 11",
    "r2qk2r/pppbnppp/3p1b2/3P4/2BNR3/8/PP3PPP/R1BQ2K1 w kq - 2 13",
    "r2q1rk1/pbpn1ppp/1p2pb2/8/3PN3/3B1N2/PPPQ1PPP/2KR3R w - - 2 11",
    "r2qk2r/pp1nbpp1/2p1pn1p/7P/3P1B2/3Q1NN1/PPP2PP1/2KR3R w kq - 4 13",
    "r3k2r/p1pp1pbp/b1p3pq/3nP3/2P2P2/1P2B1P1/P3Q2P/RN2KB1R w KQkq - 1 13",
    "rn1q1rk1/p4ppp/1p2pn2/3b2B1/1bBP4/5N2/PP2NPPP/R2Q1RK1 w - - 4 12",
    "r1b2rk1/1pq1bppp/p2ppn2/2n5/2PNP3/1PNBB3/P3QPPP/R4RK1 w - - 3 12",
    "r4rk1/pppn1ppp/1q2pn2/4Nb2/2BP4/P1B5/1PP2PPP/R2Q1RK1 w - - 5 12",
    "rn1q1rk1/pp3ppp/2pb4/8/2BP2b1/2P2N2/P4PPP/R1BQ1RK1 w - - 1 12",
    "r2q1rk1/pp3pp1/2n2n1p/3p4/1b1P2bB/2NB1N2/PP3PPP/R2Q1RK1 w - - 1 12",
    "r1bq1rk1/5ppp/2np4/p2Np1b1/R3P3/2P5/1PN2PPP/3QKB1R w K - 0 15",
    "r1bqr1k1/p4pp1/2p2n1p/3p2B1/1b6/2NB1Q1P/PPP2PP1/R4RK1 w - - 0 13",
]


@dataclass(frozen=True)
class Move:
    src: int  # 0..63 (a8=0, h8=7, a1=56, h1=63)
    dst: int
    promo: int = 0  # positive piece type (QUEEN/ROOK/BISHOP/KNIGHT) or 0

    def to_uci(self) -> str:
        s = FILES[self.src & 7] + str(8 - (self.src >> 3))
        d = FILES[self.dst & 7] + str(8 - (self.dst >> 3))
        if self.promo:
            return s + d + PIECE_TO_CHAR[self.promo].lower()
        return s + d

    @staticmethod
    def from_uci(uci: str) -> Optional["Move"]:
        uci = uci.strip().lower()
        if len(uci) not in (4, 5):
            return None
        if uci[0] not in FILES or uci[1] not in RANKS or uci[2] not in FILES or uci[3] not in RANKS:
            return None
        sr, sc = 8 - int(uci[1]), FILES.index(uci[0])
        dr, dc = 8 - int(uci[3]), FILES.index(uci[2])
        promo = 0
        if len(uci) == 5:
            promo = PROMO_MAP.get(uci[4], 0)
            if not promo:
                return None
        return Move(sr * 8 + sc, dr * 8 + dc, promo)


def sq_to_alg(sq: int) -> str:
    return FILES[sq & 7] + str(8 - (sq >> 3))


class Board:
    def __init__(self, fen: str = START_FEN):
        self.squares: List[int] = [EMPTY] * 64
        self.turn: int = 1  # 1 White, -1 Black
        self.castling: int = 0
        self.ep: int = -1  # en passant target square index or -1
        self.halfmove: int = 0
        self.fullmove: int = 1
        self.kings: Dict[int, int] = {1: -1, -1: -1}
        self._load_fen(fen)

    def _load_fen(self, fen: str) -> None:
        parts = fen.strip().split()
        if len(parts) < 4:
            raise ValueError(f"Invalid FEN: {fen}")
        rows = parts[0].split("/")
        if len(rows) != 8:
            raise ValueError(f"Invalid FEN ranks: {fen}")
        idx = 0
        for row in rows:
            for ch in row:
                if ch.isdigit():
                    idx += int(ch)
                else:
                    p = CHAR_TO_PIECE[ch]
                    self.squares[idx] = p
                    if p == KING:
                        self.kings[1] = idx
                    elif p == -KING:
                        self.kings[-1] = idx
                    idx += 1
        if idx != 64 or self.kings[1] < 0 or self.kings[-1] < 0:
            raise ValueError(f"Invalid FEN board: {fen}")
        self.turn = 1 if parts[1] == "w" else -1
        c = parts[2]
        self.castling = (
            (WK if "K" in c else 0)
            | (WQ if "Q" in c else 0)
            | (BK if "k" in c else 0)
            | (BQ if "q" in c else 0)
        )
        ep = parts[3]
        if ep != "-":
            self.ep = (8 - int(ep[1])) * 8 + FILES.index(ep[0])
        self.halfmove = int(parts[4]) if len(parts) > 4 else 0
        self.fullmove = int(parts[5]) if len(parts) > 5 else 1

    def copy(self) -> "Board":
        b = Board.__new__(Board)
        b.squares = self.squares[:]
        b.turn = self.turn
        b.castling = self.castling
        b.ep = self.ep
        b.halfmove = self.halfmove
        b.fullmove = self.fullmove
        b.kings = {1: self.kings[1], -1: self.kings[-1]}
        return b

    def fen(self) -> str:
        out = []
        for r in range(8):
            empty = 0
            row_s = []
            base = r * 8
            for c in range(8):
                p = self.squares[base + c]
                if p == EMPTY:
                    empty += 1
                else:
                    if empty:
                        row_s.append(str(empty))
                        empty = 0
                    row_s.append(PIECE_TO_CHAR[p])
            if empty:
                row_s.append(str(empty))
            out.append("".join(row_s))
        c_str = (
            ("K" if self.castling & WK else "")
            + ("Q" if self.castling & WQ else "")
            + ("k" if self.castling & BK else "")
            + ("q" if self.castling & BQ else "")
        ) or "-"
        ep_str = sq_to_alg(self.ep) if self.ep >= 0 else "-"
        return f"{'/'.join(out)} {'w' if self.turn == 1 else 'b'} {c_str} {ep_str} {self.halfmove} {self.fullmove}"

    def is_attacked(self, sq: int, by_color: int) -> bool:
        r, c = sq >> 3, sq & 7
        sq_arr = self.squares

        # Pawn attacks: a white pawn attacks upward (dr=-1), so look at r+1
        pr = r + by_color
        if 0 <= pr < 8:
            pawn = by_color * PAWN
            base = pr * 8
            if c > 0 and sq_arr[base + c - 1] == pawn:
                return True
            if c < 7 and sq_arr[base + c + 1] == pawn:
                return True

        knight = by_color * KNIGHT
        for dr, dc in KNIGHT_OFFSETS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8 and sq_arr[nr * 8 + nc] == knight:
                return True

        king = by_color * KING
        for dr, dc in KING_OFFSETS:
            nr, nc = r + dr, c + dc
            if 0 <= nr < 8 and 0 <= nc < 8 and sq_arr[nr * 8 + nc] == king:
                return True

        bishop, rook, queen = by_color * BISHOP, by_color * ROOK, by_color * QUEEN
        for dr, dc in BISHOP_DIRS:
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                p = sq_arr[nr * 8 + nc]
                if p:
                    if p == bishop or p == queen:
                        return True
                    break
                nr += dr
                nc += dc

        for dr, dc in ROOK_DIRS:
            nr, nc = r + dr, c + dc
            while 0 <= nr < 8 and 0 <= nc < 8:
                p = sq_arr[nr * 8 + nc]
                if p:
                    if p == rook or p == queen:
                        return True
                    break
                nr += dr
                nc += dc

        return False

    def in_check(self, color: Optional[int] = None) -> bool:
        c = self.turn if color is None else color
        return self.is_attacked(self.kings[c], -c)

    def push_undo(self, move: Move):
        sq = self.squares
        us = self.turn
        moved = sq[move.src]
        captured = sq[move.dst]
        state = (moved, captured, self.castling, self.ep, self.halfmove, self.fullmove, -1)

        sq[move.src] = EMPTY
        placed = us * move.promo if move.promo else moved
        sq[move.dst] = placed

        # En passant capture
        ep_cap_sq = -1
        if abs(moved) == PAWN and move.dst == self.ep:
            ep_cap_sq = move.dst + (8 * us)
            state = (moved, sq[ep_cap_sq], self.castling, self.ep, self.halfmove, self.fullmove, ep_cap_sq)
            sq[ep_cap_sq] = EMPTY

        # Castling rook hop
        if abs(moved) == KING:
            self.kings[us] = move.dst
            if move.dst - move.src == 2:
                sq[move.dst - 1] = sq[move.src + 3]
                sq[move.src + 3] = EMPTY
            elif move.src - move.dst == 2:
                sq[move.dst + 1] = sq[move.src - 4]
                sq[move.src - 4] = EMPTY

        # Update castling rights
        if self.castling:
            if move.src == 60 or move.dst == 60:
                self.castling &= ~(WK | WQ)
            if move.src == 4 or move.dst == 4:
                self.castling &= ~(BK | BQ)
            if move.src == 63 or move.dst == 63:
                self.castling &= ~WK
            if move.src == 56 or move.dst == 56:
                self.castling &= ~WQ
            if move.src == 7 or move.dst == 7:
                self.castling &= ~BK
            if move.src == 0 or move.dst == 0:
                self.castling &= ~BQ

        # New en passant square
        if abs(moved) == PAWN and abs(move.dst - move.src) == 16:
            self.ep = (move.src + move.dst) >> 1
        else:
            self.ep = -1

        if abs(moved) == PAWN or captured != EMPTY or ep_cap_sq >= 0:
            self.halfmove = 0
        else:
            self.halfmove += 1
        if us == -1:
            self.fullmove += 1
        self.turn = -us
        return state

    def pop_undo(self, move: Move, state) -> None:
        moved, captured, castling, ep, halfmove, fullmove, ep_cap_sq = state
        self.turn = -self.turn
        us = self.turn
        sq = self.squares
        sq[move.src] = moved
        if ep_cap_sq >= 0:
            sq[move.dst] = EMPTY
            sq[ep_cap_sq] = captured
        else:
            sq[move.dst] = captured

        if abs(moved) == KING:
            self.kings[us] = move.src
            if move.dst - move.src == 2:
                sq[move.src + 3] = sq[move.dst - 1]
                sq[move.dst - 1] = EMPTY
            elif move.src - move.dst == 2:
                sq[move.src - 4] = sq[move.dst + 1]
                sq[move.dst + 1] = EMPTY

        self.castling = castling
        self.ep = ep
        self.halfmove = halfmove
        self.fullmove = fullmove

    def push(self, move: Move) -> None:
        self.push_undo(move)

    def pseudo_moves(self, captures_only: bool = False) -> List[Move]:
        moves: List[Move] = []
        sq = self.squares
        us = self.turn
        forward = -us  # White moves toward rank 0
        start_rank = 6 if us == 1 else 1
        promo_rank = 0 if us == 1 else 7

        for i in range(64):
            p = sq[i]
            if p * us <= 0:
                continue
            r, c = i >> 3, i & 7
            pt = abs(p)

            if pt == PAWN:
                nr = r + forward
                if 0 <= nr < 8:
                    one = nr * 8 + c
                    if not captures_only and sq[one] == EMPTY:
                        if nr == promo_rank:
                            for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                                moves.append(Move(i, one, pr))
                        else:
                            moves.append(Move(i, one))
                            if r == start_rank:
                                two = (nr + forward) * 8 + c
                                if sq[two] == EMPTY:
                                    moves.append(Move(i, two))
                    for dc in (-1, 1):
                        nc = c + dc
                        if 0 <= nc < 8:
                            dst = nr * 8 + nc
                            target = sq[dst]
                            if target * us < 0 or dst == self.ep:
                                if nr == promo_rank:
                                    for pr in (QUEEN, ROOK, BISHOP, KNIGHT):
                                        moves.append(Move(i, dst, pr))
                                else:
                                    moves.append(Move(i, dst))
            elif pt == KNIGHT:
                for dr, dc in KNIGHT_OFFSETS:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        dst = nr * 8 + nc
                        t = sq[dst]
                        if t * us <= 0 and (not captures_only or t != EMPTY):
                            moves.append(Move(i, dst))
            elif pt == KING:
                for dr, dc in KING_OFFSETS:
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < 8 and 0 <= nc < 8:
                        dst = nr * 8 + nc
                        t = sq[dst]
                        if t * us <= 0 and (not captures_only or t != EMPTY):
                            moves.append(Move(i, dst))
                if not captures_only:
                    if us == 1 and i == 60:
                        if (self.castling & WK) and sq[61] == EMPTY and sq[62] == EMPTY:
                            if not self.is_attacked(60, -1) and not self.is_attacked(61, -1) and not self.is_attacked(62, -1):
                                moves.append(Move(60, 62))
                        if (self.castling & WQ) and sq[59] == EMPTY and sq[58] == EMPTY and sq[57] == EMPTY:
                            if not self.is_attacked(60, -1) and not self.is_attacked(59, -1) and not self.is_attacked(58, -1):
                                moves.append(Move(60, 58))
                    elif us == -1 and i == 4:
                        if (self.castling & BK) and sq[5] == EMPTY and sq[6] == EMPTY:
                            if not self.is_attacked(4, 1) and not self.is_attacked(5, 1) and not self.is_attacked(6, 1):
                                moves.append(Move(4, 6))
                        if (self.castling & BQ) and sq[3] == EMPTY and sq[2] == EMPTY and sq[1] == EMPTY:
                            if not self.is_attacked(4, 1) and not self.is_attacked(3, 1) and not self.is_attacked(2, 1):
                                moves.append(Move(4, 2))
            else:
                dirs = BISHOP_DIRS if pt == BISHOP else (ROOK_DIRS if pt == ROOK else QUEEN_DIRS)
                for dr, dc in dirs:
                    nr, nc = r + dr, c + dc
                    while 0 <= nr < 8 and 0 <= nc < 8:
                        dst = nr * 8 + nc
                        t = sq[dst]
                        if t == EMPTY:
                            if not captures_only:
                                moves.append(Move(i, dst))
                        else:
                            if t * us < 0:
                                moves.append(Move(i, dst))
                            break
                        nr += dr
                        nc += dc
        return moves

    def legal_moves(self, captures_only: bool = False) -> List[Move]:
        res: List[Move] = []
        us = self.turn
        for m in self.pseudo_moves(captures_only=captures_only):
            st = self.push_undo(m)
            if not self.is_attacked(self.kings[us], -us):
                res.append(m)
            self.pop_undo(m, st)
        return res

    def find_legal(self, uci: str) -> Optional[Move]:
        parsed = Move.from_uci(uci)
        if parsed is None:
            return None
        for m in self.legal_moves():
            if m == parsed:
                return m
        return None

    def piece_type_name(self, move: Move) -> str:
        return PIECE_NAMES.get(abs(self.squares[move.src]), "Piece")

    def san(self, move: Move) -> str:
        moved = abs(self.squares[move.src])
        captured = self.squares[move.dst] != EMPTY or (moved == PAWN and move.dst == self.ep)
        if moved == KING and abs(move.dst - move.src) == 2:
            text = "O-O" if move.dst > move.src else "O-O-O"
        elif moved == PAWN:
            text = (FILES[move.src & 7] + "x" if captured else "") + sq_to_alg(move.dst)
            if move.promo:
                text += "=" + PIECE_TO_CHAR[move.promo]
        else:
            letter = PIECE_TO_CHAR[moved]
            amb = [
                m for m in self.legal_moves()
                if m.dst == move.dst and m.src != move.src and abs(self.squares[m.src]) == moved
            ]
            disamb = ""
            if amb:
                same_file = any((m.src & 7) == (move.src & 7) for m in amb)
                same_rank = any((m.src >> 3) == (move.src >> 3) for m in amb)
                if not same_file:
                    disamb = FILES[move.src & 7]
                elif not same_rank:
                    disamb = str(8 - (move.src >> 3))
                else:
                    disamb = sq_to_alg(move.src)
            text = letter + disamb + ("x" if captured else "") + sq_to_alg(move.dst)
        st = self.push_undo(move)
        if self.in_check():
            text += "#" if not self.legal_moves() else "+"
        self.pop_undo(move, st)
        return text

    def is_insufficient_material(self) -> bool:
        minors = []
        for p in self.squares:
            pt = abs(p)
            if pt in (PAWN, ROOK, QUEEN):
                return False
            if pt in (KNIGHT, BISHOP):
                minors.append(pt)
        return len(minors) <= 1

    def is_game_over(self) -> bool:
        return self.halfmove >= 100 or self.is_insufficient_material() or not self.legal_moves()


def perft(board: Board, depth: int) -> int:
    if depth == 0:
        return 1
    moves = board.legal_moves()
    if depth == 1:
        return len(moves)
    total = 0
    for m in moves:
        st = board.push_undo(m)
        total += perft(board, depth - 1)
        board.pop_undo(m, st)
    return total


# --- Evaluation & Blunder Logic ---

@dataclass(frozen=True)
class EvalScore:
    cp: Optional[int] = None    # centipawns from side-to-move's perspective
    mate: Optional[int] = None  # +N = side-to-move mates in N, -N = gets mated in N

    def negated(self) -> "EvalScore":
        if self.mate is not None:
            return EvalScore(mate=-self.mate)
        return EvalScore(cp=-(self.cp or 0))

    def sort_key(self) -> int:
        if self.mate is not None:
            return (100000 - self.mate) if self.mate > 0 else (-100000 - self.mate)
        return self.cp or 0

    def display(self) -> str:
        if self.mate is not None:
            return f"M{self.mate}" if self.mate > 0 else f"-M{abs(self.mate)}"
        val = (self.cp or 0) / 100.0
        return f"{val:+.1f}"


def is_blunder(best: EvalScore, after_move: EvalScore, threshold_cp: int = 300) -> Tuple[bool, str]:
    """Compare best eval vs. player's move eval (both from the player's viewpoint)."""
    if best.mate is not None and best.mate > 0:
        if after_move.mate is not None and after_move.mate > 0:
            return False, "keeps forced mate"
        if after_move.mate is not None and after_move.mate < 0:
            return True, f"walked into mate in {abs(after_move.mate)}"
        if (after_move.cp or 0) < 300:
            return True, f"missed forced mate (now {after_move.display()})"
        return False, f"still winning ({after_move.display()})"

    if best.mate is not None and best.mate < 0:
        if after_move.mate is not None and after_move.mate < 0:
            # e.g. best -M5, move -M3 -> 2 moves nearer
            closer = abs(best.mate) - abs(after_move.mate)
            if closer >= 2:
                return True, f"mate {closer} moves sooner (-M{abs(after_move.mate)})"
        return False, "held on"

    # Best is a normal centipawn score
    best_cp = best.cp or 0
    if after_move.mate is not None:
        if after_move.mate > 0:
            return False, "found forced mate"
        return True, f"walked into mate in {abs(after_move.mate)}"

    drop = best_cp - (after_move.cp or 0)
    if drop >= threshold_cp:
        return True, f"dropped {drop / 100.0:.1f} pawns"
    return False, f"-{max(0, drop) / 100.0:.1f} pawns"


def eval_drop_cp(best: EvalScore, after_move: EvalScore) -> int:
    """Non-negative centipawn drop (large values when giving up or walking into mate)."""
    return max(0, best.sort_key() - after_move.sort_key())


# --- Lightweight pure-Python fallback evaluator (used only when Stockfish is absent) ---

PIECE_VAL = {EMPTY: 0, PAWN: 100, KNIGHT: 320, BISHOP: 330, ROOK: 500, QUEEN: 900, KING: 20000}
CENTER_BONUS = [
    0,  0,  0,  0,  0,  0,  0,  0,
    5, 10, 10, 10, 10, 10, 10,  5,
    5, 10, 18, 22, 22, 18, 10,  5,
    5, 10, 22, 30, 30, 22, 10,  5,
    5, 10, 22, 30, 30, 22, 10,  5,
    5, 10, 18, 22, 22, 18, 10,  5,
    5,  8,  8,  8,  8,  8,  8,  5,
    0,  0,  0,  0,  0,  0,  0,  0,
]


def _static_eval(board: Board) -> int:
    score = 0
    for i, p in enumerate(board.squares):
        if p == EMPTY:
            continue
        pt = abs(p)
        val = PIECE_VAL[pt]
        if pt in (PAWN, KNIGHT, BISHOP):
            val += CENTER_BONUS[i]
        score += val if p > 0 else -val
    return score * board.turn


def _move_order(board: Board, m: Move) -> int:
    victim = abs(board.squares[m.dst])
    if victim:
        attacker = abs(board.squares[m.src])
        return 1000 + PIECE_VAL[victim] - attacker
    return 800 if m.promo else 0


def _quiesce(board: Board, alpha: int, beta: int, ply: int = 0) -> int:
    stand = _static_eval(board)
    if stand >= beta:
        return beta
    if stand > alpha:
        alpha = stand
    if ply >= 4:
        return alpha
    caps = sorted(board.legal_moves(captures_only=True), key=lambda m: _move_order(board, m), reverse=True)
    for m in caps:
        st = board.push_undo(m)
        score = -_quiesce(board, -beta, -alpha, ply + 1)
        board.pop_undo(m, st)
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def _alphabeta(board: Board, depth: int, alpha: int, beta: int, ply: int) -> int:
    moves = board.legal_moves()
    if not moves:
        if board.in_check():
            return -90000 + ply
        return 0
    if depth <= 0:
        return _quiesce(board, alpha, beta)
    moves.sort(key=lambda m: _move_order(board, m), reverse=True)
    for m in moves:
        st = board.push_undo(m)
        score = -_alphabeta(board, depth - 1, -beta, -alpha, ply + 1)
        board.pop_undo(m, st)
        if score >= beta:
            return beta
        if score > alpha:
            alpha = score
    return alpha


def _score_to_eval(raw: int) -> EvalScore:
    if raw > 80000:
        plies = 90000 - raw
        return EvalScore(mate=max(1, (plies + 1) // 2))
    if raw < -80000:
        plies = 90000 + raw
        return EvalScore(mate=-max(1, (plies + 1) // 2))
    return EvalScore(cp=raw)


class FallbackEngine:
    name = "fallback"

    def evaluate(self, fen: str, movetime_ms: int = 220, depth: int = 2) -> Tuple[Optional[str], EvalScore]:
        b = Board(fen)
        moves = b.legal_moves()
        if not moves:
            return None, EvalScore(mate=-1) if b.in_check() else EvalScore(cp=0)
        moves.sort(key=lambda m: _move_order(b, m), reverse=True)
        best_m = moves[0]
        best_raw = -1000000
        alpha, beta = -1000000, 1000000
        search_depth = min(depth, 2)
        for m in moves:
            st = b.push_undo(m)
            val = -_alphabeta(b, search_depth - 1, -beta, -alpha, 1)
            b.pop_undo(m, st)
            if val > best_raw:
                best_raw = val
                best_m = m
            if val > alpha:
                alpha = val
        return best_m.to_uci(), _score_to_eval(best_raw)

    def evaluate_all(self, fen: str, movetime_ms: int = 500, depth: int = 10) -> Dict[str, EvalScore]:
        b = Board(fen)
        moves = b.legal_moves()
        out: Dict[str, EvalScore] = {}
        for m in moves:
            st = b.push_undo(m)
            val = -_alphabeta(b, 0, -1000000, 1000000, 1)
            b.pop_undo(m, st)
            out[m.to_uci()] = _score_to_eval(val)
        return out


class StockfishEngine:
    name = "stockfish"

    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self._proc: Optional[subprocess.Popen] = None
        self._multipv: int = 1
        self._start()

    def _start(self) -> None:
        self._close()
        self._proc = subprocess.Popen(
            [self.path],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        self._send("uci")
        self._read_until("uciok", timeout=5.0)
        self._send("setoption name Threads value 1")
        self._send("setoption name Hash value 16")
        self._send("setoption name MultiPV value 1")
        self._multipv = 1
        self._send("isready")
        self._read_until("readyok", timeout=5.0)

    def _set_multipv(self, n: int) -> None:
        n = max(1, min(60, n))
        if n != self._multipv:
            self._send(f"setoption name MultiPV value {n}")
            self._send("isready")
            self._read_until("readyok", timeout=5.0)
            self._multipv = n

    def _close(self) -> None:
        if self._proc is not None:
            try:
                self._proc.kill()
                self._proc.wait(timeout=1.0)
            except Exception:
                pass
            self._proc = None

    def _send(self, cmd: str) -> None:
        assert self._proc and self._proc.stdin
        self._proc.stdin.write(cmd + "\n")
        self._proc.stdin.flush()

    def _read_until(self, prefix: str, timeout: float = 5.0) -> List[str]:
        assert self._proc and self._proc.stdout
        lines: List[str] = []
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            line = self._proc.stdout.readline()
            if not line:
                raise RuntimeError("Stockfish exited unexpectedly")
            line = line.strip()
            lines.append(line)
            if line.startswith(prefix):
                return lines
        raise TimeoutError(f"Stockfish timed out waiting for {prefix}")

    def evaluate(self, fen: str, movetime_ms: int = 280, depth: int = 12) -> Tuple[Optional[str], EvalScore]:
        with self._lock:
            for attempt in range(2):
                try:
                    if self._proc is None or self._proc.poll() is not None:
                        self._start()
                    self._set_multipv(1)
                    self._send(f"position fen {fen}")
                    self._send(f"go depth {depth} movetime {movetime_ms}")
                    lines = self._read_until("bestmove", timeout=max(3.0, movetime_ms / 1000.0 + 3.0))
                    score = EvalScore(cp=0)
                    best_move: Optional[str] = None
                    for line in lines:
                        if line.startswith("info ") and " score " in line:
                            toks = line.split()
                            try:
                                idx = toks.index("score")
                                kind = toks[idx + 1]
                                val = int(toks[idx + 2])
                                if kind == "cp":
                                    score = EvalScore(cp=val)
                                elif kind == "mate":
                                    score = EvalScore(mate=val)
                            except (ValueError, IndexError):
                                pass
                        elif line.startswith("bestmove "):
                            toks = line.split()
                            if len(toks) >= 2 and toks[1] != "(none)":
                                best_move = toks[1]
                    return best_move, score
                except Exception:
                    self._close()
                    if attempt == 1:
                        return FallbackEngine().evaluate(fen)
            return FallbackEngine().evaluate(fen)

    def evaluate_all(self, fen: str, movetime_ms: int = 650, depth: int = 10) -> Dict[str, EvalScore]:
        legal = [m.to_uci() for m in Board(fen).legal_moves()]
        if not legal:
            return {}
        with self._lock:
            for attempt in range(2):
                try:
                    if self._proc is None or self._proc.poll() is not None:
                        self._start()
                    self._set_multipv(len(legal))
                    self._send(f"position fen {fen}")
                    self._send(f"go depth {depth} movetime {movetime_ms}")
                    lines = self._read_until("bestmove", timeout=max(4.0, movetime_ms / 1000.0 + 4.0))
                    # Track score at highest depth seen for each root move
                    by_move: Dict[str, Tuple[int, EvalScore]] = {}
                    for line in lines:
                        if not (line.startswith("info ") and " score " in line and " pv " in line):
                            continue
                        toks = line.split()
                        try:
                            d_idx = toks.index("depth")
                            d_val = int(toks[d_idx + 1])
                            s_idx = toks.index("score")
                            kind = toks[s_idx + 1]
                            s_val = int(toks[s_idx + 2])
                            pv_idx = toks.index("pv")
                            uci = toks[pv_idx + 1]
                            sc = EvalScore(cp=s_val) if kind == "cp" else (EvalScore(mate=s_val) if kind == "mate" else None)
                            if sc is not None and (uci not in by_move or d_val >= by_move[uci][0]):
                                by_move[uci] = (d_val, sc)
                        except (ValueError, IndexError):
                            pass
                    self._set_multipv(1)
                    if len(by_move) >= min(4, len(legal)):
                        return {u: sc for u, (_, sc) in by_move.items()}
                except Exception:
                    self._close()
                    if attempt == 1:
                        return FallbackEngine().evaluate_all(fen)
            return FallbackEngine().evaluate_all(fen)


def find_stockfish_path() -> Optional[str]:
    candidates = [
        os.environ.get("STOCKFISH_PATH", ""),
        shutil.which("stockfish") or "",
        "/usr/games/stockfish",
        "/usr/local/bin/stockfish",
        "/opt/homebrew/bin/stockfish",
    ]
    for path in candidates:
        if path and os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    return None


def create_engine():
    path = find_stockfish_path()
    if path:
        try:
            return StockfishEngine(path)
        except Exception:
            pass
    return FallbackEngine()
