"""Board coordinates, Move representation, and pseudo-legal move generation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

from .pieces import Color, Piece, PieceType

if TYPE_CHECKING:
    from .board import Board, CastlingRights

BOARD_SIZE = 8
PROMOTION_PIECES = (
    PieceType.QUEEN,
    PieceType.ROOK,
    PieceType.BISHOP,
    PieceType.KNIGHT,
)

FILES = "abcdefgh"
RANKS = "87654321"  # row 0 -> rank 8, row 7 -> rank 1


@dataclass(frozen=True)
class Position:
    """0-indexed board coordinate (row 0 = rank 8, col 0 = file 'a')."""

    row: int
    col: int

    def is_valid(self) -> bool:
        """Return True if the position lies within the 8x8 board."""
        return 0 <= self.row < BOARD_SIZE and 0 <= self.col < BOARD_SIZE

    def to_algebraic(self) -> str:
        """Convert to algebraic square notation (e.g. (7, 4) -> 'e1')."""
        if not self.is_valid():
            raise ValueError(f"Position out of bounds: {self}")
        return f"{FILES[self.col]}{RANKS[self.row]}"

    @classmethod
    def from_algebraic(cls, square: str) -> Position:
        """Parse algebraic square notation (e.g. 'e1' -> Position(7, 4))."""
        if len(square) != 2 or square[0] not in FILES or square[1] not in RANKS:
            raise ValueError(f"Invalid algebraic square: {square!r}")
        return cls(row=RANKS.index(square[1]), col=FILES.index(square[0]))

    def __str__(self) -> str:
        return self.to_algebraic() if self.is_valid() else f"({self.row}, {self.col})"


@dataclass(frozen=True)
class Move:
    """Represents a chess move from one square to another."""

    from_pos: Position
    to_pos: Position
    piece: Optional[Piece] = None
    captured_piece: Optional[Piece] = None
    promotion: Optional[PieceType] = None
    is_castling: bool = False
    is_en_passant: bool = False

    @property
    def uci(self) -> str:
        """Return UCI coordinate string (e.g. 'e2e4', 'e7e8q')."""
        promo = self.promotion.value.lower() if self.promotion else ""
        return f"{self.from_pos.to_algebraic()}{self.to_pos.to_algebraic()}{promo}"

    def __str__(self) -> str:
        return self.uci


def is_path_blocked(board: Board, from_pos: Position, to_pos: Position) -> bool:
    """Return True if any square strictly between from_pos and to_pos is occupied."""
    dr = to_pos.row - from_pos.row
    dc = to_pos.col - from_pos.col
    row_step = (dr > 0) - (dr < 0)
    col_step = (dc > 0) - (dc < 0)

    row = from_pos.row + row_step
    col = from_pos.col + col_step
    while row != to_pos.row or col != to_pos.col:
        if board.get_piece(Position(row, col)) is not None:
            return True
        row += row_step
        col += col_step
    return False


def _add_sliding_moves(
    board: Board,
    from_pos: Position,
    piece: Piece,
    directions: tuple[tuple[int, int], ...],
    moves: list[Move],
) -> None:
    """Generate sliding moves along ray directions until blocked."""
    for dr, dc in directions:
        r, c = from_pos.row + dr, from_pos.col + dc
        while 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            to_pos = Position(r, c)
            target = board.get_piece(to_pos)
            if target is None:
                moves.append(Move(from_pos=from_pos, to_pos=to_pos, piece=piece))
            else:
                if target.color != piece.color:
                    moves.append(
                        Move(
                            from_pos=from_pos,
                            to_pos=to_pos,
                            piece=piece,
                            captured_piece=target,
                        )
                    )
                break
            r += dr
            c += dc


def _generate_pawn_moves(
    board: Board,
    from_pos: Position,
    piece: Piece,
    en_passant_target: Optional[Position],
) -> list[Move]:
    """Generate pseudo-legal moves for a pawn, including double push, en passant, and promotion."""
    moves: list[Move] = []
    direction = -1 if piece.color is Color.WHITE else 1
    start_row = 6 if piece.color is Color.WHITE else 1
    promo_row = 0 if piece.color is Color.WHITE else 7

    # Single forward step
    one_step = Position(from_pos.row + direction, from_pos.col)
    if one_step.is_valid() and board.get_piece(one_step) is None:
        if one_step.row == promo_row:
            for promo_type in PROMOTION_PIECES:
                moves.append(
                    Move(from_pos=from_pos, to_pos=one_step, piece=piece, promotion=promo_type)
                )
        else:
            moves.append(Move(from_pos=from_pos, to_pos=one_step, piece=piece))

            # Double forward step from starting rank (only if one_step was empty)
            if from_pos.row == start_row:
                two_step = Position(from_pos.row + 2 * direction, from_pos.col)
                if two_step.is_valid() and board.get_piece(two_step) is None:
                    moves.append(Move(from_pos=from_pos, to_pos=two_step, piece=piece))

    # Diagonal captures & en passant
    for dc in (-1, 1):
        diag = Position(from_pos.row + direction, from_pos.col + dc)
        if not diag.is_valid():
            continue

        target = board.get_piece(diag)
        if target is not None and target.color != piece.color:
            if diag.row == promo_row:
                for promo_type in PROMOTION_PIECES:
                    moves.append(
                        Move(
                            from_pos=from_pos,
                            to_pos=diag,
                            piece=piece,
                            captured_piece=target,
                            promotion=promo_type,
                        )
                    )
            else:
                moves.append(
                    Move(
                        from_pos=from_pos,
                        to_pos=diag,
                        piece=piece,
                        captured_piece=target,
                    )
                )
        elif en_passant_target is not None and diag == en_passant_target:
            captured_pawn_pos = Position(from_pos.row, diag.col)
            captured_pawn = board.get_piece(captured_pawn_pos)
            if (
                captured_pawn is not None
                and captured_pawn.color != piece.color
                and captured_pawn.piece_type is PieceType.PAWN
            ):
                moves.append(
                    Move(
                        from_pos=from_pos,
                        to_pos=diag,
                        piece=piece,
                        captured_piece=captured_pawn,
                        is_en_passant=True,
                    )
                )

    return moves


def _generate_knight_moves(board: Board, from_pos: Position, piece: Piece) -> list[Move]:
    """Generate pseudo-legal knight moves."""
    moves: list[Move] = []
    offsets = ((-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1))
    for dr, dc in offsets:
        to_pos = Position(from_pos.row + dr, from_pos.col + dc)
        if not to_pos.is_valid():
            continue
        target = board.get_piece(to_pos)
        if target is None or target.color != piece.color:
            moves.append(
                Move(from_pos=from_pos, to_pos=to_pos, piece=piece, captured_piece=target)
            )
    return moves


def _generate_king_moves(
    board: Board,
    from_pos: Position,
    piece: Piece,
    castling_rights: Optional[CastlingRights],
    include_castling: bool = True,
) -> list[Move]:
    """Generate pseudo-legal king moves (1-square steps and castling candidates)."""
    moves: list[Move] = []
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            to_pos = Position(from_pos.row + dr, from_pos.col + dc)
            if not to_pos.is_valid():
                continue
            target = board.get_piece(to_pos)
            if target is None or target.color != piece.color:
                moves.append(
                    Move(from_pos=from_pos, to_pos=to_pos, piece=piece, captured_piece=target)
                )

    if not include_castling or castling_rights is None:
        return moves

    home_row = 7 if piece.color is Color.WHITE else 0
    if from_pos != Position(home_row, 4):
        return moves

    # Kingside castling: e1->g1 (7,4)->(7,6) or e8->g8 (0,4)->(0,6)
    can_kingside = (
        castling_rights.white_kingside
        if piece.color is Color.WHITE
        else castling_rights.black_kingside
    )
    if can_kingside:
        rook = board.get_piece(Position(home_row, 7))
        if (
            rook is not None
            and rook.color is piece.color
            and rook.piece_type is PieceType.ROOK
            and board.get_piece(Position(home_row, 5)) is None
            and board.get_piece(Position(home_row, 6)) is None
        ):
            moves.append(
                Move(
                    from_pos=from_pos,
                    to_pos=Position(home_row, 6),
                    piece=piece,
                    is_castling=True,
                )
            )

    # Queenside castling: e1->c1 (7,4)->(7,2) or e8->c8 (0,4)->(0,2)
    can_queenside = (
        castling_rights.white_queenside
        if piece.color is Color.WHITE
        else castling_rights.black_queenside
    )
    if can_queenside:
        rook = board.get_piece(Position(home_row, 0))
        if (
            rook is not None
            and rook.color is piece.color
            and rook.piece_type is PieceType.ROOK
            and board.get_piece(Position(home_row, 1)) is None
            and board.get_piece(Position(home_row, 2)) is None
            and board.get_piece(Position(home_row, 3)) is None
        ):
            moves.append(
                Move(
                    from_pos=from_pos,
                    to_pos=Position(home_row, 2),
                    piece=piece,
                    is_castling=True,
                )
            )

    return moves


def generate_pseudo_legal_moves(
    board: Board,
    pos: Position,
    en_passant_target: Optional[Position] = None,
    castling_rights: Optional[CastlingRights] = None,
    include_castling: bool = True,
) -> list[Move]:
    """Generate all pseudo-legal moves for the piece at `pos`."""
    piece = board.get_piece(pos)
    if piece is None:
        return []

    ep = en_passant_target if en_passant_target is not None else board.en_passant_target
    cr = castling_rights if castling_rights is not None else board.castling_rights

    if piece.piece_type is PieceType.PAWN:
        return _generate_pawn_moves(board, pos, piece, ep)
    if piece.piece_type is PieceType.KNIGHT:
        return _generate_knight_moves(board, pos, piece)
    if piece.piece_type is PieceType.KING:
        return _generate_king_moves(board, pos, piece, cr, include_castling=include_castling)

    moves: list[Move] = []
    orthogonal = ((-1, 0), (1, 0), (0, -1), (0, 1))
    diagonal = ((-1, -1), (-1, 1), (1, -1), (1, 1))

    if piece.piece_type is PieceType.ROOK:
        _add_sliding_moves(board, pos, piece, orthogonal, moves)
    elif piece.piece_type is PieceType.BISHOP:
        _add_sliding_moves(board, pos, piece, diagonal, moves)
    elif piece.piece_type is PieceType.QUEEN:
        _add_sliding_moves(board, pos, piece, orthogonal + diagonal, moves)

    return moves
