"""Tests for Board, Piece, Position, and FEN serialization."""

import unittest

from chess_engine import Board, Color, Piece, PieceType, Position, board_to_fen, fen_to_state


class TestBoard(unittest.TestCase):
    def test_initial_setup(self) -> None:
        board = Board()
        self.assertEqual(board.get_piece(Position.from_algebraic("e1")), Piece(Color.WHITE, PieceType.KING))
        self.assertEqual(board.get_piece(Position.from_algebraic("d1")), Piece(Color.WHITE, PieceType.QUEEN))
        self.assertEqual(board.get_piece(Position.from_algebraic("e8")), Piece(Color.BLACK, PieceType.KING))
        self.assertEqual(board.get_piece(Position.from_algebraic("a2")), Piece(Color.WHITE, PieceType.PAWN))
        self.assertEqual(board.get_piece(Position.from_algebraic("h7")), Piece(Color.BLACK, PieceType.PAWN))
        self.assertIsNone(board.get_piece(Position.from_algebraic("e4")))

    def test_piece_codes_and_values(self) -> None:
        wp = Piece.from_code("wP")
        self.assertEqual(wp.color, Color.WHITE)
        self.assertEqual(wp.piece_type, PieceType.PAWN)
        self.assertEqual(wp.value, 1)
        self.assertEqual(wp.symbol, "♙")

        bq = Piece.from_code("bQ")
        self.assertEqual(bq.value, 9)
        self.assertEqual(bq.fen_char, "q")

    def test_position_algebraic_roundtrip(self) -> None:
        for square in ("a1", "h1", "a8", "h8", "e4", "d5"):
            pos = Position.from_algebraic(square)
            self.assertEqual(pos.to_algebraic(), square)

    def test_board_copy_is_independent(self) -> None:
        board = Board()
        copy_board = board.copy()
        copy_board.set_piece(Position.from_algebraic("e2"), None)
        self.assertIsNotNone(board.get_piece(Position.from_algebraic("e2")))
        self.assertIsNone(copy_board.get_piece(Position.from_algebraic("e2")))

    def test_fen_roundtrip_initial_position(self) -> None:
        start_fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
        board, turn, halfmove, fullmove = fen_to_state(start_fen)
        self.assertEqual(turn, Color.WHITE)
        self.assertEqual(halfmove, 0)
        self.assertEqual(fullmove, 1)
        self.assertEqual(board_to_fen(board, turn, halfmove, fullmove), start_fen)


if __name__ == "__main__":
    unittest.main()
