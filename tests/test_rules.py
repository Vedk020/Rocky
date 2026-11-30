"""Tests for chess rules: check, checkmate, stalemate, castling, draws, and game flow."""

import unittest

from chess_engine import (
    Color,
    Game,
    GameStatus,
    Position,
    get_legal_moves_for_piece,
    is_checkmate,
    is_in_check,
    is_insufficient_material,
    is_stalemate,
)


class TestRules(unittest.TestCase):
    def test_fools_mate_checkmate(self) -> None:
        game = Game()
        game.make_move_uci("f2f3")
        game.make_move_uci("e7e5")
        game.make_move_uci("g2g4")
        game.make_move_uci("d8h4")

        self.assertEqual(game.status, GameStatus.CHECKMATE)
        self.assertEqual(game.winner, Color.BLACK)
        self.assertTrue(game.is_game_over)
        self.assertTrue(is_checkmate(game.board, Color.WHITE))
        self.assertEqual(game.san_history[-1], "Qh4#")

    def test_stalemate(self) -> None:
        # Black king on h8, white queen on f7, white king on g6 -> Black to move is stalemated
        game = Game.from_fen("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
        self.assertEqual(game.status, GameStatus.STALEMATE)
        self.assertIsNone(game.winner)
        self.assertTrue(is_stalemate(game.board, Color.BLACK))
        self.assertFalse(is_in_check(game.board, Color.BLACK))

    def test_castling_kingside_and_queenside(self) -> None:
        # Both castling sides clear for White
        game = Game.from_fen("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        king_moves = get_legal_moves_for_piece(game.board, Position.from_algebraic("e1"))
        destinations = {m.to_pos.to_algebraic() for m in king_moves}
        self.assertIn("g1", destinations)
        self.assertIn("c1", destinations)

        move = game.make_move_uci("e1g1")
        self.assertTrue(move.is_castling)
        self.assertEqual(game.san_history[-1], "O-O")
        self.assertEqual(game.board.get_piece(Position.from_algebraic("f1")).code, "wR")
        self.assertIsNone(game.board.get_piece(Position.from_algebraic("h1")))

    def test_castling_blocked_when_in_check_or_through_check(self) -> None:
        # White king in check from black rook on e8 -> cannot castle
        in_check_game = Game.from_fen("4r2k/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        king_moves = {
            m.to_pos.to_algebraic()
            for m in get_legal_moves_for_piece(in_check_game.board, Position.from_algebraic("e1"))
        }
        self.assertNotIn("g1", king_moves)
        self.assertNotIn("c1", king_moves)

        # f1 is attacked by black rook on f8 -> kingside castling blocked, queenside allowed
        through_check_game = Game.from_fen("5r1k/8/8/8/8/8/8/R3K2R w KQ - 0 1")
        king_moves_2 = {
            m.to_pos.to_algebraic()
            for m in get_legal_moves_for_piece(through_check_game.board, Position.from_algebraic("e1"))
        }
        self.assertNotIn("g1", king_moves_2)
        self.assertIn("c1", king_moves_2)

    def test_insufficient_material(self) -> None:
        self.assertTrue(is_insufficient_material(Game.from_fen("4k3/8/8/8/8/8/8/4K3 w - - 0 1").board))
        self.assertTrue(is_insufficient_material(Game.from_fen("4k3/8/8/8/8/8/8/4KB2 w - - 0 1").board))
        self.assertTrue(is_insufficient_material(Game.from_fen("4k3/8/8/8/8/8/8/4KN2 w - - 0 1").board))
        self.assertFalse(is_insufficient_material(Game.from_fen("4k3/8/8/8/8/8/8/4KR2 w - - 0 1").board))

    def test_resign_and_reset(self) -> None:
        game = Game()
        game.make_move_uci("e2e4")
        game.resign(Color.BLACK)
        self.assertEqual(game.status, GameStatus.RESIGNED)
        self.assertEqual(game.winner, Color.WHITE)
        self.assertTrue(game.is_game_over)

        game.reset()
        self.assertEqual(game.status, GameStatus.IN_PROGRESS)
        self.assertIsNone(game.winner)
        self.assertEqual(game.current_turn, Color.WHITE)
        self.assertEqual(len(game.move_history), 0)


if __name__ == "__main__":
    unittest.main()
