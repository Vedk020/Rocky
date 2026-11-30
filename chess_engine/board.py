"""Chessboard representation, castling rights, and move execution."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Optional

from .moves import BOARD_SIZE, FILES, RANKS, Move, Position
from .pieces import Color, Piece, PieceType


@dataclass
class CastlingRights:
    """Tracks kingside and queenside castling availability for both colors."""

    white_kingside: bool = True
    white_queenside: bool = True
    black_kingside: bool = True
    black_queenside: bool = True

    def copy(self) -> CastlingRights:
        """Return a shallow copy of castling rights."""
        return CastlingRights(
            white_kingside=self.white_kingside,
            white_queenside=self.white_queenside,
            black_kingside=self.black_kingside,
            black_queenside=self.black_queenside,
        )

    def to_fen(self) -> str:
        """Serialize castling rights to FEN format (e.g. 'KQkq' or '-')."""
        s = ""
        if self.white_kingside:
            s += "K"
        if self.white_queenside:
            s += "Q"
        if self.black_kingside:
            s += "k"
        if self.black_queenside:
            s += "q"
        return s or "-"

    @classmethod
    def from_fen(cls, fen_str: str) -> CastlingRights:
        """Parse FEN castling availability string."""
        if fen_str == "-":
            return cls(False, False, False, False)
        return cls(
            white_kingside="K" in fen_str,
            white_queenside="Q" in fen_str,
            black_kingside="k" in fen_str,
            black_queenside="q" in fen_str,
        )


class Board:
    """8x8 chessboard holding pieces, en passant target, and castling rights."""

    def __init__(self, initialize: bool = True) -> None:
        self.grid: list[list[Optional[Piece]]] = [
            [None for _ in range(BOARD_SIZE)] for _ in range(BOARD_SIZE)
        ]
        self.en_passant_target: Optional[Position] = None
        self.castling_rights: CastlingRights = CastlingRights()
        if initialize:
            self.initialize_pieces()

    def clear(self) -> None:
        """Remove all pieces and reset board flags."""
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                self.grid[r][c] = None
        self.en_passant_target = None
        self.castling_rights = CastlingRights(False, False, False, False)

    def initialize_pieces(self) -> None:
        """Set up the standard chess starting position (matches Main.java)."""
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                self.grid[r][c] = None

        back_row = (
            PieceType.ROOK,
            PieceType.KNIGHT,
            PieceType.BISHOP,
            PieceType.QUEEN,
            PieceType.KING,
            PieceType.BISHOP,
            PieceType.KNIGHT,
            PieceType.ROOK,
        )
        for col, piece_type in enumerate(back_row):
            self.grid[0][col] = Piece(Color.BLACK, piece_type)
            self.grid[1][col] = Piece(Color.BLACK, PieceType.PAWN)
            self.grid[6][col] = Piece(Color.WHITE, PieceType.PAWN)
            self.grid[7][col] = Piece(Color.WHITE, piece_type)

        self.en_passant_target = None
        self.castling_rights = CastlingRights()

    def get_piece(self, pos: Position) -> Optional[Piece]:
        """Return the piece at `pos`, or None if empty."""
        if not pos.is_valid():
            raise ValueError(f"Position out of bounds: {pos}")
        return self.grid[pos.row][pos.col]

    def set_piece(self, pos: Position, piece: Optional[Piece]) -> None:
        """Place `piece` (or None) at `pos`."""
        if not pos.is_valid():
            raise ValueError(f"Position out of bounds: {pos}")
        self.grid[pos.row][pos.col] = piece

    def find_king(self, color: Color) -> Optional[Position]:
        """Return the Position of `color`'s king, or None if not on the board."""
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                piece = self.grid[r][c]
                if piece is not None and piece.color is color and piece.piece_type is PieceType.KING:
                    return Position(r, c)
        return None

    def iter_pieces(self, color: Optional[Color] = None) -> Iterator[tuple[Position, Piece]]:
        """Yield (Position, Piece) for all pieces (optionally filtered by color)."""
        for r in range(BOARD_SIZE):
            for c in range(BOARD_SIZE):
                piece = self.grid[r][c]
                if piece is not None and (color is None or piece.color is color):
                    yield Position(r, c), piece

    def copy(self) -> Board:
        """Return a deep copy of the board state."""
        new_board = Board(initialize=False)
        for r in range(BOARD_SIZE):
            new_board.grid[r] = self.grid[r].copy()
        new_board.en_passant_target = self.en_passant_target
        new_board.castling_rights = self.castling_rights.copy()
        return new_board

    def apply_move(self, move: Move) -> Optional[Piece]:
        """Execute `move` on the board and return any captured piece.

        Updates castling rights and en passant target square.
        """
        moving_piece = self.get_piece(move.from_pos)
        if moving_piece is None:
            raise ValueError(f"No piece at source square {move.from_pos}")

        captured: Optional[Piece] = self.get_piece(move.to_pos)

        # Handle en passant capture
        if move.is_en_passant or (
            moving_piece.piece_type is PieceType.PAWN
            and self.en_passant_target is not None
            and move.to_pos == self.en_passant_target
            and move.from_pos.col != move.to_pos.col
            and captured is None
        ):
            ep_pawn_pos = Position(move.from_pos.row, move.to_pos.col)
            captured = self.get_piece(ep_pawn_pos)
            self.set_piece(ep_pawn_pos, None)

        # Move piece (or promoted piece)
        placed_piece = (
            Piece(moving_piece.color, move.promotion)
            if move.promotion is not None
            else moving_piece
        )
        self.set_piece(move.to_pos, placed_piece)
        self.set_piece(move.from_pos, None)

        # Handle castling rook movement
        if move.is_castling or (
            moving_piece.piece_type is PieceType.KING
            and abs(move.to_pos.col - move.from_pos.col) == 2
        ):
            row = move.from_pos.row
            if move.to_pos.col == 6:  # Kingside
                rook = self.get_piece(Position(row, 7))
                self.set_piece(Position(row, 5), rook)
                self.set_piece(Position(row, 7), None)
            elif move.to_pos.col == 2:  # Queenside
                rook = self.get_piece(Position(row, 0))
                self.set_piece(Position(row, 3), rook)
                self.set_piece(Position(row, 0), None)

        # Update en passant target square
        if (
            moving_piece.piece_type is PieceType.PAWN
            and abs(move.to_pos.row - move.from_pos.row) == 2
        ):
            mid_row = (move.from_pos.row + move.to_pos.row) // 2
            self.en_passant_target = Position(mid_row, move.from_pos.col)
        else:
            self.en_passant_target = None

        # Update castling rights
        self._update_castling_rights(moving_piece, move.from_pos, move.to_pos)

        return captured

    def _update_castling_rights(
        self, moving_piece: Piece, from_pos: Position, to_pos: Position
    ) -> None:
        """Revoke castling rights when king or rook moves or a corner rook is captured."""
        if moving_piece.piece_type is PieceType.KING:
            if moving_piece.color is Color.WHITE:
                self.castling_rights.white_kingside = False
                self.castling_rights.white_queenside = False
            else:
                self.castling_rights.black_kingside = False
                self.castling_rights.black_queenside = False

        # If a rook moves from or a piece is captured on a corner square
        for pos in (from_pos, to_pos):
            if pos == Position(7, 7):
                self.castling_rights.white_kingside = False
            elif pos == Position(7, 0):
                self.castling_rights.white_queenside = False
            elif pos == Position(0, 7):
                self.castling_rights.black_kingside = False
            elif pos == Position(0, 0):
                self.castling_rights.black_queenside = False

    def to_ascii(self) -> str:
        """Return a human-readable ASCII representation of the board."""
        lines = []
        for r in range(BOARD_SIZE):
            row_cells = []
            for c in range(BOARD_SIZE):
                piece = self.grid[r][c]
                row_cells.append(piece.fen_char if piece else ".")
            lines.append(f"{RANKS[r]}  {' '.join(row_cells)}")
        lines.append(f"   {' '.join(FILES)}")
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.to_ascii()
