"""Tests for piece movement, pins, en passant, and promotion."""

import unittest

from chess_engine import (
    Color,
    Game,
    PieceType,
    Position,
    get_all_legal_moves,
    get_legal_moves_for_piece,
)


class TestMoves(unittest.TestCase):
    def test_initial_legal_move_count(self) -> None:
        game = Game()
        # 16 pawn moves + 4 knight moves = 20
        self.assertEqual(len(game.get_legal_moves()), 20)

    def test_pawn_double_push_blocked_by_intermediate_piece(self) -> None:
        # White pawn on e2, black knight on e3 -> e2-e4 must NOT be legal
        game = Game.from_fen("4k3/8/8/8/8/4n3/4P3/4K3 w - - 0 1")
        e2_moves = get_legal_moves_for_piece(game.board, Position.from_algebraic("e2"))
        self.assertEqual(e2_moves, [])

    def test_pinned_piece_cannot_move_off_pin_line(self) -> None:
        # White king e1, white rook e2, black rook e8 -> white rook cannot move horizontally
        game = Game.from_fen("4r2k/8/8/8/8/8/4R3/4K3 w - - 0 1")
        e2_moves = get_legal_moves_for_piece(game.board, Position.from_algebraic("e2"))
        destinations = {m.to_pos.to_algebraic() for m in e2_moves}
        self.assertTrue(all(sq.startswith("e") for sq in destinations))
        self.assertNotIn("d2", destinations)
        self.assertNotIn("f2", destinations)

    def test_en_passant_capture(self) -> None:
        game = Game()
        game.make_move_uci("e2e4")
        game.make_move_uci("a7a6")
        game.make_move_uci("e4e5")
        game.make_move_uci("d7d5")  # Creates en passant target at d6

        self.assertEqual(game.board.en_passant_target, Position.from_algebraic("d6"))
        move = game.make_move_uci("e5d6")
        self.assertTrue(move.is_en_passant)
        self.assertIsNone(game.board.get_piece(Position.from_algebraic("d5")))
        self.assertEqual(game.white_points, 1)

    def test_en_passant_horizontal_pin_illegal(self) -> None:
        # White king a5, white pawn d5, black pawn e5 (just double-pushed), black rook h5
        # Capturing en passant d5xe6 would leave white king exposed to black rook on h5.
        game = Game.from_fen("4k3/8/8/K2pP2r/8/8/8/8 w - d6 0 1")
        e5_moves = get_legal_moves_for_piece(game.board, Position.from_algebraic("e5"))
        destinations = {m.to_pos.to_algebraic() for m in e5_moves}
        self.assertNotIn("d6", destinations)

    def test_pawn_promotion_all_pieces(self) -> None:
        game = Game.from_fen("4k3/P7/8/8/8/8/8/4K3 w - - 0 1")
        a7_moves = get_legal_moves_for_piece(game.board, Position.from_algebraic("a7"))
        promo_types = {m.promotion for m in a7_moves}
        self.assertEqual(
            promo_types,
            {PieceType.QUEEN, PieceType.ROOK, PieceType.BISHOP, PieceType.KNIGHT},
        )

        game.make_move(
            Position.from_algebraic("a7"),
            Position.from_algebraic("a8"),
            promotion=PieceType.KNIGHT,
        )
        promoted = game.board.get_piece(Position.from_algebraic("a8"))
        self.assertIsNotNone(promoted)
        self.assertEqual(promoted.piece_type, PieceType.KNIGHT)
        self.assertEqual(promoted.color, Color.WHITE)

    def test_knight_and_sliding_pieces(self) -> None:
        game = Game.from_fen("4k3/8/8/8/3N4/8/8/4K3 w - - 0 1")
        d4_moves = get_legal_moves_for_piece(game.board, Position.from_algebraic("d4"))
        self.assertEqual(len(d4_moves), 8)
        self.assertGreater(len(get_all_legal_moves(game.board, Color.WHITE)), 8)


if __name__ == "__main__":
    unittest.main()
