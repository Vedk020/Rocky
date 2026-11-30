"""Tests for Phase 5 Chess AI: evaluation, move ordering, alpha-beta search, and Stockfish fallback."""

import unittest

from ai import Difficulty, StockfishEngine, choose_best_move, evaluate_board, order_moves
from chess_engine import Game, Move, Piece, PieceType, Position, Color


class TestAI(unittest.TestCase):
    def test_initial_position_evaluation_is_balanced(self) -> None:
        game = Game()
        self.assertEqual(evaluate_board(game.board), 0)

    def test_evaluation_reflects_material_advantage(self) -> None:
        # White has an extra queen
        game = Game.from_fen("4k3/8/8/8/8/8/8/3QK3 w - - 0 1")
        self.assertGreater(evaluate_board(game.board), 800)

    def test_move_ordering_prioritizes_promotions_and_captures(self) -> None:
        quiet = Move(Position(6, 4), Position(4, 4), piece=Piece(Color.WHITE, PieceType.PAWN))
        capture = Move(
            Position(4, 4),
            Position(3, 3),
            piece=Piece(Color.WHITE, PieceType.PAWN),
            captured_piece=Piece(Color.BLACK, PieceType.QUEEN),
        )
        promo = Move(
            Position(1, 0),
            Position(0, 0),
            piece=Piece(Color.WHITE, PieceType.PAWN),
            promotion=PieceType.QUEEN,
        )
        ordered = order_moves([quiet, capture, promo])
        self.assertEqual(ordered[0], promo)
        self.assertEqual(ordered[1], capture)
        self.assertEqual(ordered[2], quiet)

    def test_ai_finds_mate_in_one(self) -> None:
        # White queen on f7 / rook on a8? Simple mate in 1: White Qg6 + Kh8, White Qg7# or Qh7#
        # Black king h8, White king f6, White queen e7 -> Qe8# or Qg7#
        game = Game.from_fen("7k/4Q3/5K2/8/8/8/8/8 w - - 0 1")
        move = choose_best_move(game, difficulty=Difficulty.MEDIUM)
        self.assertIsNotNone(move)
        game.make_move(move.from_pos, move.to_pos, move.promotion)
        self.assertTrue(game.is_game_over)
        self.assertEqual(game.winner, Color.WHITE)

    def test_ai_captures_hanging_queen(self) -> None:
        # White rook on d1, black queen undefended on d5
        game = Game.from_fen("4k3/8/8/3q4/8/8/8/3RK3 w - - 0 1")
        move = choose_best_move(game, difficulty=Difficulty.MEDIUM)
        self.assertIsNotNone(move)
        self.assertEqual(move.uci, "d1d5")

    def test_stockfish_fallback_when_binary_missing(self) -> None:
        engine = StockfishEngine(binary_path="/nonexistent/stockfish")
        self.assertFalse(engine.is_available())
        game = Game()
        move = engine.choose_move(game, difficulty=Difficulty.MEDIUM)
        self.assertIsNotNone(move)


if __name__ == "__main__":
    unittest.main()
