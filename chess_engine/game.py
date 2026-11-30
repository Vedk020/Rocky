"""High-level chess game controller managing turns, captures, points, and game-over states."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from .board import Board
from .moves import Move, Position
from .notation import board_to_fen, fen_to_state, move_to_san, uci_to_move
from .pieces import Color, Piece, PieceType
from .rules import (
    get_all_legal_moves,
    get_legal_moves_for_piece,
    is_checkmate,
    is_in_check,
    is_insufficient_material,
    is_stalemate,
)


class GameStatus(str, Enum):
    """Current state of a chess game."""

    IN_PROGRESS = "in_progress"
    CHECK = "check"
    CHECKMATE = "checkmate"
    STALEMATE = "stalemate"
    DRAW_FIFTY_MOVE = "draw_fifty_move"
    DRAW_INSUFFICIENT_MATERIAL = "draw_insufficient_material"
    DRAW_THREEFOLD_REPETITION = "draw_threefold_repetition"
    RESIGNED = "resigned"


class Game:
    """Encapsulates a full chess match, converting the game state from Main.java."""

    def __init__(self) -> None:
        self.board: Board = Board()
        self.current_turn: Color = Color.WHITE
        self.status: GameStatus = GameStatus.IN_PROGRESS
        self.winner: Optional[Color] = None

        self.captured_by_white: list[Piece] = []
        self.captured_by_black: list[Piece] = []
        self.white_points: int = 0
        self.black_points: int = 0

        self.move_history: list[Move] = []
        self.san_history: list[str] = []
        self.halfmove_clock: int = 0
        self.fullmove_number: int = 1
        self.position_counts: dict[str, int] = {}
        self._record_position()

    @property
    def is_game_over(self) -> bool:
        """Return True if the game has reached a terminal state."""
        return self.status not in (GameStatus.IN_PROGRESS, GameStatus.CHECK)

    def reset(self) -> None:
        """Reset the game to the standard starting position."""
        self.board.initialize_pieces()
        self.current_turn = Color.WHITE
        self.status = GameStatus.IN_PROGRESS
        self.winner = None
        self.captured_by_white.clear()
        self.captured_by_black.clear()
        self.white_points = 0
        self.black_points = 0
        self.move_history.clear()
        self.san_history.clear()
        self.halfmove_clock = 0
        self.fullmove_number = 1
        self.position_counts.clear()
        self._record_position()

    def get_legal_moves(self, pos: Optional[Position] = None) -> list[Move]:
        """Return legal moves for `pos` (if given) or all legal moves for the current player."""
        if self.is_game_over:
            return []
        if pos is not None:
            piece = self.board.get_piece(pos)
            if piece is None or piece.color is not self.current_turn:
                return []
            return get_legal_moves_for_piece(self.board, pos)
        return get_all_legal_moves(self.board, self.current_turn)

    def make_move(
        self,
        from_pos: Position,
        to_pos: Position,
        promotion: Optional[PieceType] = None,
    ) -> Move:
        """Validate and execute a move for the current player.

        Raises ValueError if the game is over or the move is illegal.
        """
        if self.is_game_over:
            raise ValueError(f"Game is already over ({self.status.value})")

        legal_moves = self.get_legal_moves(from_pos)
        matching = [
            m
            for m in legal_moves
            if m.to_pos == to_pos and m.promotion == promotion
        ]
        # Default pawn promotion to Queen if caller omitted promotion piece
        if not matching and promotion is None:
            matching = [
                m
                for m in legal_moves
                if m.to_pos == to_pos and m.promotion is PieceType.QUEEN
            ]
        if not matching:
            raise ValueError(f"Illegal move from {from_pos} to {to_pos}")

        move = matching[0]
        san = move_to_san(self.board, move, get_all_legal_moves(self.board, self.current_turn))

        moving_piece = self.board.get_piece(move.from_pos)
        captured = self.board.apply_move(move)

        if captured is not None:
            if captured.color is Color.WHITE:
                self.black_points += captured.value
                self.captured_by_black.append(captured)
            else:
                self.white_points += captured.value
                self.captured_by_white.append(captured)

        # Update 50-move clock & fullmove counter
        if (
            moving_piece is not None and moving_piece.piece_type is PieceType.PAWN
        ) or captured is not None:
            self.halfmove_clock = 0
        else:
            self.halfmove_clock += 1

        if self.current_turn is Color.BLACK:
            self.fullmove_number += 1

        self.move_history.append(move)
        self.san_history.append(san)

        # Switch turn and evaluate resulting status
        self.current_turn = self.current_turn.opponent
        self._record_position()
        self._update_status()
        return move

    def make_move_uci(self, uci: str) -> Move:
        """Parse a UCI move string (e.g. 'e2e4', 'e7e8q') and execute it."""
        if self.is_game_over:
            raise ValueError(f"Game is already over ({self.status.value})")
        move = uci_to_move(self.board, uci, self.current_turn)
        return self.make_move(move.from_pos, move.to_pos, move.promotion)

    def resign(self, color: Color) -> None:
        """Resign the game on behalf of `color`."""
        if self.is_game_over:
            raise ValueError(f"Game is already over ({self.status.value})")
        self.status = GameStatus.RESIGNED
        self.winner = color.opponent

    def to_fen(self) -> str:
        """Return the current game state as a FEN string."""
        return board_to_fen(
            self.board,
            self.current_turn,
            self.halfmove_clock,
            self.fullmove_number,
        )

    @classmethod
    def from_fen(cls, fen: str) -> Game:
        """Create a Game initialized from a FEN string."""
        board, turn, halfmove, fullmove = fen_to_state(fen)
        game = cls.__new__(cls)
        game.board = board
        game.current_turn = turn
        game.status = GameStatus.IN_PROGRESS
        game.winner = None
        game.captured_by_white = []
        game.captured_by_black = []
        game.white_points = 0
        game.black_points = 0
        game.move_history = []
        game.san_history = []
        game.halfmove_clock = halfmove
        game.fullmove_number = fullmove
        game.position_counts = {}
        game._record_position()
        game._update_status()
        return game

    def _position_key(self) -> str:
        """Return the first 4 FEN fields used for threefold repetition detection."""
        return " ".join(self.to_fen().split()[:4])

    def _record_position(self) -> None:
        key = self._position_key()
        self.position_counts[key] = self.position_counts.get(key, 0) + 1

    def _update_status(self) -> None:
        if is_checkmate(self.board, self.current_turn):
            self.status = GameStatus.CHECKMATE
            self.winner = self.current_turn.opponent
        elif is_stalemate(self.board, self.current_turn):
            self.status = GameStatus.STALEMATE
            self.winner = None
        elif is_insufficient_material(self.board):
            self.status = GameStatus.DRAW_INSUFFICIENT_MATERIAL
            self.winner = None
        elif self.halfmove_clock >= 100:
            self.status = GameStatus.DRAW_FIFTY_MOVE
            self.winner = None
        elif self.position_counts.get(self._position_key(), 0) >= 3:
            self.status = GameStatus.DRAW_THREEFOLD_REPETITION
            self.winner = None
        elif is_in_check(self.board, self.current_turn):
            self.status = GameStatus.CHECK
        else:
            self.status = GameStatus.IN_PROGRESS
