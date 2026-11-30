"""Phase 1 Chess Engine package."""

from .board import Board, CastlingRights
from .game import Game, GameStatus
from .moves import Move, Position
from .notation import board_to_fen, fen_to_state, move_to_san, move_to_uci, uci_to_move
from .pieces import PIECE_VALUES, Color, Piece, PieceType
from .rules import (
    get_all_legal_moves,
    get_legal_moves_for_piece,
    is_checkmate,
    is_in_check,
    is_insufficient_material,
    is_legal_move,
    is_square_attacked,
    is_stalemate,
)

__all__ = [
    "Board",
    "CastlingRights",
    "Color",
    "Game",
    "GameStatus",
    "Move",
    "PIECE_VALUES",
    "Piece",
    "PieceType",
    "Position",
    "board_to_fen",
    "fen_to_state",
    "get_all_legal_moves",
    "get_legal_moves_for_piece",
    "is_checkmate",
    "is_in_check",
    "is_insufficient_material",
    "is_legal_move",
    "is_square_attacked",
    "is_stalemate",
    "move_to_san",
    "move_to_uci",
    "uci_to_move",
]
