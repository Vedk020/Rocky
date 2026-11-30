"""Minimax with alpha-beta pruning, move ordering, and difficulty levels."""

from __future__ import annotations

import random
from enum import Enum
from typing import Optional

from chess_engine import (
    Board,
    Color,
    Game,
    Move,
    get_all_legal_moves,
    is_in_check,
)

from .evaluator import CENTIPAWN_VALUES, evaluate_board

MATE_SCORE = 100_000


class Difficulty(str, Enum):
    """AI difficulty presets controlling search depth and move variety."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"
    EXPERT = "expert"


_DIFFICULTY_DEPTH: dict[Difficulty, int] = {
    Difficulty.EASY: 1,
    Difficulty.MEDIUM: 2,
    Difficulty.HARD: 3,
    Difficulty.EXPERT: 4,
}


def order_moves(moves: list[Move]) -> list[Move]:
    """Order moves for better alpha-beta pruning (promotions, MVV-LVA captures, castling)."""

    def _score(move: Move) -> int:
        s = 0
        if move.promotion is not None:
            s += 10_000 + CENTIPAWN_VALUES[move.promotion]
        if move.captured_piece is not None:
            attacker_val = CENTIPAWN_VALUES[move.piece.piece_type] if move.piece else 100
            victim_val = CENTIPAWN_VALUES[move.captured_piece.piece_type]
            s += 1_000 + (10 * victim_val - attacker_val)
        if move.is_castling:
            s += 50
        return s

    return sorted(moves, key=_score, reverse=True)


def minimax_alpha_beta(
    board: Board,
    depth: int,
    alpha: int,
    beta: int,
    turn: Color,
) -> tuple[int, Optional[Move]]:
    """Run minimax search with alpha-beta pruning from White's perspective."""
    legal_moves = get_all_legal_moves(board, turn)

    if not legal_moves:
        if is_in_check(board, turn):
            # Prefer faster checkmates by factoring in remaining depth
            score = -(MATE_SCORE + depth) if turn is Color.WHITE else (MATE_SCORE + depth)
            return score, None
        return 0, None  # Stalemate

    if depth <= 0:
        return evaluate_board(board), None

    ordered = order_moves(legal_moves)
    best_move: Optional[Move] = ordered[0]
    maximizing = turn is Color.WHITE

    if maximizing:
        max_eval = -MATE_SCORE * 2
        for move in ordered:
            sim = board.copy()
            sim.apply_move(move)
            eval_score, _ = minimax_alpha_beta(sim, depth - 1, alpha, beta, Color.BLACK)
            if eval_score > max_eval:
                max_eval = eval_score
                best_move = move
            alpha = max(alpha, eval_score)
            if beta <= alpha:
                break
        return max_eval, best_move

    min_eval = MATE_SCORE * 2
    for move in ordered:
        sim = board.copy()
        sim.apply_move(move)
        eval_score, _ = minimax_alpha_beta(sim, depth - 1, alpha, beta, Color.WHITE)
        if eval_score < min_eval:
            min_eval = eval_score
            best_move = move
        beta = min(beta, eval_score)
        if beta <= alpha:
            break
    return min_eval, best_move


def choose_best_move(
    game: Game,
    difficulty: Difficulty = Difficulty.MEDIUM,
    depth_override: Optional[int] = None,
) -> Optional[Move]:
    """Select a move for `game.current_turn` using alpha-beta search."""
    if game.is_game_over:
        return None

    legal_moves = game.get_legal_moves()
    if not legal_moves:
        return None

    depth = depth_override if depth_override is not None else _DIFFICULTY_DEPTH[difficulty]

    # On EASY, occasionally pick a random legal move so beginners have a chance
    if difficulty is Difficulty.EASY and random.random() < 0.35:
        return random.choice(legal_moves)

    _, best_move = minimax_alpha_beta(
        game.board,
        depth=depth,
        alpha=-MATE_SCORE * 2,
        beta=MATE_SCORE * 2,
        turn=game.current_turn,
    )
    return best_move or legal_moves[0]
