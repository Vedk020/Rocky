"""Chess rules: attack detection, check, legal move validation, checkmate, stalemate."""

from __future__ import annotations

from .board import Board
from .moves import BOARD_SIZE, Move, Position, generate_pseudo_legal_moves
from .pieces import Color, PieceType


def is_square_attacked(board: Board, square: Position, by_color: Color) -> bool:
    """Return True if `square` is attacked by any piece of `by_color`."""
    # Pawn attacks: a pawn of `by_color` attacks `square` from one rank behind
    # relative to its forward direction.
    pawn_origin_row = square.row + (1 if by_color is Color.WHITE else -1)
    if 0 <= pawn_origin_row < BOARD_SIZE:
        for dc in (-1, 1):
            col = square.col + dc
            if 0 <= col < BOARD_SIZE:
                p = board.get_piece(Position(pawn_origin_row, col))
                if p is not None and p.color is by_color and p.piece_type is PieceType.PAWN:
                    return True

    # Knight attacks
    knight_offsets = (
        (-2, -1), (-2, 1), (-1, -2), (-1, 2),
        (1, -2), (1, 2), (2, -1), (2, 1),
    )
    for dr, dc in knight_offsets:
        r, c = square.row + dr, square.col + dc
        if 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            p = board.get_piece(Position(r, c))
            if p is not None and p.color is by_color and p.piece_type is PieceType.KNIGHT:
                return True

    # King attacks
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            r, c = square.row + dr, square.col + dc
            if 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
                p = board.get_piece(Position(r, c))
                if p is not None and p.color is by_color and p.piece_type is PieceType.KING:
                    return True

    # Orthogonal rays (Rook / Queen)
    for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        r, c = square.row + dr, square.col + dc
        while 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            p = board.get_piece(Position(r, c))
            if p is not None:
                if p.color is by_color and p.piece_type in (PieceType.ROOK, PieceType.QUEEN):
                    return True
                break
            r += dr
            c += dc

    # Diagonal rays (Bishop / Queen)
    for dr, dc in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        r, c = square.row + dr, square.col + dc
        while 0 <= r < BOARD_SIZE and 0 <= c < BOARD_SIZE:
            p = board.get_piece(Position(r, c))
            if p is not None:
                if p.color is by_color and p.piece_type in (PieceType.BISHOP, PieceType.QUEEN):
                    return True
                break
            r += dr
            c += dc

    return False


def is_in_check(board: Board, color: Color) -> bool:
    """Return True if `color`'s king is currently under attack."""
    king_pos = board.find_king(color)
    if king_pos is None:
        return False
    return is_square_attacked(board, king_pos, color.opponent)


def would_be_in_check(board: Board, move: Move, color: Color) -> bool:
    """Return True if executing `move` leaves `color`'s king in check."""
    sim = board.copy()
    sim.apply_move(move)
    return is_in_check(sim, color)


def is_legal_move(board: Board, move: Move, color: Color) -> bool:
    """Return True if `move` is fully legal for `color` on `board`."""
    piece = board.get_piece(move.from_pos)
    if piece is None or piece.color is not color:
        return False

    pseudo_moves = generate_pseudo_legal_moves(board, move.from_pos)
    matching = [
        m
        for m in pseudo_moves
        if m.to_pos == move.to_pos and m.promotion == move.promotion
    ]
    if not matching:
        return False

    candidate = matching[0]

    if candidate.is_castling:
        if is_in_check(board, color):
            return False
        mid_col = (candidate.from_pos.col + candidate.to_pos.col) // 2
        through_pos = Position(candidate.from_pos.row, mid_col)
        if is_square_attacked(board, through_pos, color.opponent):
            return False
        if is_square_attacked(board, candidate.to_pos, color.opponent):
            return False

    return not would_be_in_check(board, candidate, color)


def get_legal_moves_for_piece(board: Board, pos: Position) -> list[Move]:
    """Return all legal moves for the piece at `pos`."""
    piece = board.get_piece(pos)
    if piece is None:
        return []

    pseudo = generate_pseudo_legal_moves(board, pos)
    legal: list[Move] = []
    for move in pseudo:
        if move.is_castling:
            if is_in_check(board, piece.color):
                continue
            mid_col = (move.from_pos.col + move.to_pos.col) // 2
            through_pos = Position(move.from_pos.row, mid_col)
            if is_square_attacked(board, through_pos, piece.color.opponent):
                continue
            if is_square_attacked(board, move.to_pos, piece.color.opponent):
                continue
        if not would_be_in_check(board, move, piece.color):
            legal.append(move)
    return legal


def get_all_legal_moves(board: Board, color: Color) -> list[Move]:
    """Return all legal moves for `color` across the entire board."""
    legal_moves: list[Move] = []
    for pos, _ in board.iter_pieces(color):
        legal_moves.extend(get_legal_moves_for_piece(board, pos))
    return legal_moves


def is_checkmate(board: Board, color: Color) -> bool:
    """Return True if `color` is in check and has no legal moves."""
    return is_in_check(board, color) and len(get_all_legal_moves(board, color)) == 0


def is_stalemate(board: Board, color: Color) -> bool:
    """Return True if `color` is NOT in check and has no legal moves."""
    return not is_in_check(board, color) and len(get_all_legal_moves(board, color)) == 0


def is_insufficient_material(board: Board) -> bool:
    """Return True if neither side has enough material to force checkmate."""
    white_non_kings: list[tuple[Position, PieceType]] = []
    black_non_kings: list[tuple[Position, PieceType]] = []

    for pos, piece in board.iter_pieces():
        if piece.piece_type is PieceType.KING:
            continue
        if piece.piece_type in (PieceType.PAWN, PieceType.ROOK, PieceType.QUEEN):
            return False
        if piece.color is Color.WHITE:
            white_non_kings.append((pos, piece.piece_type))
        else:
            black_non_kings.append((pos, piece.piece_type))

    w_count = len(white_non_kings)
    b_count = len(black_non_kings)

    # K vs K
    if w_count == 0 and b_count == 0:
        return True
    # K+N vs K or K+B vs K
    if (w_count == 1 and b_count == 0) or (w_count == 0 and b_count == 1):
        return True
    # K+B vs K+B with bishops on same square color
    if (
        w_count == 1
        and b_count == 1
        and white_non_kings[0][1] is PieceType.BISHOP
        and black_non_kings[0][1] is PieceType.BISHOP
    ):
        w_pos = white_non_kings[0][0]
        b_pos = black_non_kings[0][0]
        return (w_pos.row + w_pos.col) % 2 == (b_pos.row + b_pos.col) % 2

    return False
