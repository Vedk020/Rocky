"""Piece definitions, colors, values, and Unicode symbols."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Color(str, Enum):
    """Player / piece color."""

    WHITE = "w"
    BLACK = "b"

    @property
    def opponent(self) -> Color:
        """Return the opposing color."""
        return Color.BLACK if self is Color.WHITE else Color.WHITE

    def __str__(self) -> str:
        return self.value


class PieceType(str, Enum):
    """Standard chess piece types."""

    KING = "K"
    QUEEN = "Q"
    ROOK = "R"
    BISHOP = "B"
    KNIGHT = "N"
    PAWN = "P"

    def __str__(self) -> str:
        return self.value


PIECE_VALUES: dict[PieceType, int] = {
    PieceType.PAWN: 1,
    PieceType.KNIGHT: 3,
    PieceType.BISHOP: 3,
    PieceType.ROOK: 5,
    PieceType.QUEEN: 9,
    PieceType.KING: 0,
}

UNICODE_SYMBOLS: dict[tuple[Color, PieceType], str] = {
    (Color.WHITE, PieceType.KING): "♔",
    (Color.WHITE, PieceType.QUEEN): "♕",
    (Color.WHITE, PieceType.ROOK): "♖",
    (Color.WHITE, PieceType.BISHOP): "♗",
    (Color.WHITE, PieceType.KNIGHT): "♘",
    (Color.WHITE, PieceType.PAWN): "♙",
    (Color.BLACK, PieceType.KING): "♚",
    (Color.BLACK, PieceType.QUEEN): "♛",
    (Color.BLACK, PieceType.ROOK): "♜",
    (Color.BLACK, PieceType.BISHOP): "♝",
    (Color.BLACK, PieceType.KNIGHT): "♞",
    (Color.BLACK, PieceType.PAWN): "♟",
}


@dataclass(frozen=True)
class Piece:
    """Immutable representation of a chess piece."""

    color: Color
    piece_type: PieceType

    @property
    def code(self) -> str:
        """Two-character code matching the original Java format (e.g. 'wP', 'bK')."""
        return f"{self.color.value}{self.piece_type.value}"

    @property
    def fen_char(self) -> str:
        """Single-character FEN representation (uppercase for White, lowercase for Black)."""
        ch = self.piece_type.value
        return ch.upper() if self.color is Color.WHITE else ch.lower()

    @property
    def value(self) -> int:
        """Point value of the piece (P=1, N/B=3, R=5, Q=9, K=0)."""
        return PIECE_VALUES[self.piece_type]

    @property
    def symbol(self) -> str:
        """Unicode chess symbol for the piece."""
        return UNICODE_SYMBOLS[(self.color, self.piece_type)]

    @classmethod
    def from_code(cls, code: str) -> Piece:
        """Create a Piece from a two-character code like 'wP' or 'bQ'."""
        if len(code) != 2:
            raise ValueError(f"Invalid piece code: {code!r}")
        return cls(color=Color(code[0]), piece_type=PieceType(code[1]))

    @classmethod
    def from_fen_char(cls, ch: str) -> Piece:
        """Create a Piece from a single FEN character like 'P', 'k', 'n'."""
        if len(ch) != 1 or not ch.isalpha():
            raise ValueError(f"Invalid FEN piece character: {ch!r}")
        color = Color.WHITE if ch.isupper() else Color.BLACK
        return cls(color=color, piece_type=PieceType(ch.upper()))

    def __str__(self) -> str:
        return self.code
