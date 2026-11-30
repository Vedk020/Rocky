"""Chess notation utilities: Algebraic coordinates, UCI, SAN, and FEN."""

from __future__ import annotations

from typing import Optional

from .board import Board, CastlingRights
from .moves import BOARD_SIZE, FILES, RANKS, Move, Position
from .pieces import Color, Piece, PieceType
from .rules import get_all_legal_moves, is_checkmate, is_in_check


def pos_to_square(pos: Position) -> str:
    """Convert a Position to algebraic square string (e.g. 'e4')."""
    return pos.to_algebraic()


def square_to_pos(square: str) -> Position:
    """Convert an algebraic square string (e.g. 'e4') to a Position."""
    return Position.from_algebraic(square)


def move_to_uci(move: Move) -> str:
    """Return the UCI string for a Move (e.g. 'e2e4', 'e7e8q')."""
    return move.uci


def uci_to_move(board: Board, uci: str, color: Color) -> Move:
    """Parse a UCI string (e.g. 'e2e4', 'e7e8q') and return the matching legal Move.

    Raises ValueError if the UCI string is malformed or the move is illegal.
    """
    uci = uci.strip().lower()
    if len(uci) not in (4, 5):
        raise ValueError(f"Invalid UCI move: {uci!r}")

    from_pos = Position.from_algebraic(uci[0:2])
    to_pos = Position.from_algebraic(uci[2:4])
    promotion = PieceType(uci[4].upper()) if len(uci) == 5 else None

    for move in get_all_legal_moves(board, color):
        if move.from_pos == from_pos and move.to_pos == to_pos and move.promotion == promotion:
            return move

    raise ValueError(f"Illegal move: {uci!r}")


def move_to_san(
    board: Board,
    move: Move,
    legal_moves: Optional[list[Move]] = None,
) -> str:
    """Convert a legal Move (before applying it to `board`) into Standard Algebraic Notation."""
    piece = board.get_piece(move.from_pos)
    if piece is None:
        raise ValueError(f"No piece at {move.from_pos}")

    if legal_moves is None:
        legal_moves = get_all_legal_moves(board, piece.color)

    if move.is_castling:
        base = "O-O" if move.to_pos.col == 6 else "O-O-O"
    elif piece.piece_type is PieceType.PAWN:
        is_capture = move.captured_piece is not None or move.is_en_passant
        if is_capture:
            base = f"{FILES[move.from_pos.col]}x{move.to_pos.to_algebraic()}"
        else:
            base = move.to_pos.to_algebraic()
        if move.promotion is not None:
            base += f"={move.promotion.value}"
    else:
        # Disambiguation for non-pawn pieces
        same_type_others = [
            m
            for m in legal_moves
            if m.from_pos != move.from_pos
            and m.to_pos == move.to_pos
            and m.piece is not None
            and m.piece.piece_type is piece.piece_type
        ]
        disambig = ""
        if same_type_others:
            same_file = any(m.from_pos.col == move.from_pos.col for m in same_type_others)
            same_rank = any(m.from_pos.row == move.from_pos.row for m in same_type_others)
            if not same_file:
                disambig = FILES[move.from_pos.col]
            elif not same_rank:
                disambig = RANKS[move.from_pos.row]
            else:
                disambig = move.from_pos.to_algebraic()

        capture_marker = "x" if move.captured_piece is not None else ""
        base = f"{piece.piece_type.value}{disambig}{capture_marker}{move.to_pos.to_algebraic()}"

    # Check / checkmate suffix
    sim = board.copy()
    sim.apply_move(move)
    opponent = piece.color.opponent
    if is_checkmate(sim, opponent):
        return f"{base}#"
    if is_in_check(sim, opponent):
        return f"{base}+"
    return base


def board_to_fen(
    board: Board,
    current_turn: Color = Color.WHITE,
    halfmove_clock: int = 0,
    fullmove_number: int = 1,
) -> str:
    """Serialize board and turn state to a standard FEN string."""
    rank_strs: list[str] = []
    for r in range(BOARD_SIZE):
        empty = 0
        row_str = ""
        for c in range(BOARD_SIZE):
            piece = board.grid[r][c]
            if piece is None:
                empty += 1
            else:
                if empty > 0:
                    row_str += str(empty)
                    empty = 0
                row_str += piece.fen_char
        if empty > 0:
            row_str += str(empty)
        rank_strs.append(row_str)

    placement = "/".join(rank_strs)
    turn_str = current_turn.value
    castling_str = board.castling_rights.to_fen()
    ep_str = board.en_passant_target.to_algebraic() if board.en_passant_target else "-"
    return f"{placement} {turn_str} {castling_str} {ep_str} {halfmove_clock} {fullmove_number}"


def fen_to_state(fen: str) -> tuple[Board, Color, int, int]:
    """Parse a FEN string into (Board, current_turn, halfmove_clock, fullmove_number)."""
    parts = fen.strip().split()
    if len(parts) < 4:
        raise ValueError(f"Invalid FEN (expected at least 4 fields): {fen!r}")

    placement, turn_str, castling_str, ep_str = parts[:4]
    halfmove_clock = int(parts[4]) if len(parts) > 4 else 0
    fullmove_number = int(parts[5]) if len(parts) > 5 else 1

    ranks = placement.split("/")
    if len(ranks) != BOARD_SIZE:
        raise ValueError(f"Invalid FEN rank count: {len(ranks)}")

    board = Board(initialize=False)
    for r, rank_str in enumerate(ranks):
        c = 0
        for ch in rank_str:
            if ch.isdigit():
                c += int(ch)
            else:
                if c >= BOARD_SIZE:
                    raise ValueError(f"FEN rank {r} overflows 8 columns")
                board.grid[r][c] = Piece.from_fen_char(ch)
                c += 1
        if c != BOARD_SIZE:
            raise ValueError(f"FEN rank {r} has {c} columns instead of 8")

    current_turn = Color(turn_str)
    board.castling_rights = CastlingRights.from_fen(castling_str)
    board.en_passant_target = None if ep_str == "-" else Position.from_algebraic(ep_str)
    return board, current_turn, halfmove_clock, fullmove_number
