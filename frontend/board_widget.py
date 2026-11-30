"""Interactive PySide6 chessboard widget backed by chess_engine for local move hints."""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QGridLayout,
    QInputDialog,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from chess_engine import (
    Color,
    Game,
    PieceType,
    Position,
    get_legal_moves_for_piece,
)

LIGHT_SQUARE = "#F0D9B5"
DARK_SQUARE = "#B58863"
SELECTED_SQUARE = "#F6F669"
LEGAL_MOVE_LIGHT = "#BACA44"
LEGAL_MOVE_DARK = "#8CA237"
CHECK_SQUARE = "#E74C3C"


class ChessBoardWidget(QWidget):
    """8x8 interactive chessboard widget emitting UCI move strings."""

    move_requested = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._game: Game = Game()
        self._player_color: Optional[Color] = None
        self._flipped: bool = False
        self._interactive: bool = False
        self._selected: Optional[Position] = None
        self._legal_targets: set[Position] = set()

        self._layout = QGridLayout(self)
        self._layout.setSpacing(0)
        self._layout.setContentsMargins(0, 0, 0, 0)

        self._buttons: list[list[QPushButton]] = []
        piece_font = QFont("Arial", 32, QFont.Weight.Bold)

        for r in range(8):
            row_btns: list[QPushButton] = []
            for c in range(8):
                btn = QPushButton("")
                btn.setFont(piece_font)
                btn.setMinimumSize(64, 64)
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
                btn.clicked.connect(lambda _checked=False, row=r, col=c: self._on_square_clicked(row, col))
                self._layout.addWidget(btn, r, c)
                row_btns.append(btn)
            self._buttons.append(row_btns)

        self.refresh()

    def set_state(
        self,
        fen: str,
        player_color: Optional[Color],
        interactive: bool,
    ) -> None:
        """Update board state from an authoritative server FEN."""
        self._game = Game.from_fen(fen)
        self._player_color = player_color
        self._flipped = player_color is Color.BLACK
        self._interactive = interactive
        self._selected = None
        self._legal_targets.clear()
        self.refresh()

    def _display_to_board(self, disp_row: int, disp_col: int) -> Position:
        if self._flipped:
            return Position(7 - disp_row, 7 - disp_col)
        return Position(disp_row, disp_col)

    def _on_square_clicked(self, disp_row: int, disp_col: int) -> None:
        if not self._interactive or self._player_color is None:
            return
        if self._game.current_turn is not self._player_color or self._game.is_game_over:
            return

        pos = self._display_to_board(disp_row, disp_col)
        clicked_piece = self._game.board.get_piece(pos)

        if self._selected is None:
            if clicked_piece is not None and clicked_piece.color is self._player_color:
                self._selected = pos
                legal = get_legal_moves_for_piece(self._game.board, pos)
                self._legal_targets = {m.to_pos for m in legal}
                self.refresh()
            return

        if pos == self._selected:
            self._selected = None
            self._legal_targets.clear()
            self.refresh()
            return

        if pos in self._legal_targets:
            legal = [
                m
                for m in get_legal_moves_for_piece(self._game.board, self._selected)
                if m.to_pos == pos
            ]
            chosen = legal[0]
            if any(m.promotion is not None for m in legal):
                promo = self._ask_promotion()
                if promo is None:
                    return
                chosen = next(m for m in legal if m.promotion is promo)

            self._selected = None
            self._legal_targets.clear()
            self.refresh()
            self.move_requested.emit(chosen.uci)
            return

        # Re-select another friendly piece
        if clicked_piece is not None and clicked_piece.color is self._player_color:
            self._selected = pos
            legal = get_legal_moves_for_piece(self._game.board, pos)
            self._legal_targets = {m.to_pos for m in legal}
        else:
            self._selected = None
            self._legal_targets.clear()
        self.refresh()

    def _ask_promotion(self) -> Optional[PieceType]:
        choices = ["Queen (Q)", "Rook (R)", "Bishop (B)", "Knight (N)"]
        mapping = {
            "Queen (Q)": PieceType.QUEEN,
            "Rook (R)": PieceType.ROOK,
            "Bishop (B)": PieceType.BISHOP,
            "Knight (N)": PieceType.KNIGHT,
        }
        item, ok = QInputDialog.getItem(
            self, "Pawn Promotion", "Choose promotion piece:", choices, 0, False
        )
        return mapping[item] if ok and item in mapping else None

    def refresh(self) -> None:
        """Re-render all 64 squares."""
        king_in_check_pos: Optional[Position] = None
        if self._game.status.value in ("check", "checkmate"):
            king_in_check_pos = self._game.board.find_king(self._game.current_turn)

        for disp_r in range(8):
            for disp_c in range(8):
                pos = self._display_to_board(disp_r, disp_c)
                btn = self._buttons[disp_r][disp_c]
                piece = self._game.board.get_piece(pos)

                is_light = (pos.row + pos.col) % 2 == 0
                bg = LIGHT_SQUARE if is_light else DARK_SQUARE
                if king_in_check_pos == pos:
                    bg = CHECK_SQUARE
                elif self._selected == pos:
                    bg = SELECTED_SQUARE
                elif pos in self._legal_targets:
                    bg = LEGAL_MOVE_LIGHT if is_light else LEGAL_MOVE_DARK

                btn.setText(piece.symbol if piece else "")
                fg = "#FFFFFF" if (piece and piece.color is Color.WHITE) else "#111111"
                btn.setStyleSheet(
                    f"QPushButton {{ background-color: {bg}; color: {fg}; border: 1px solid #555; }}"
                )
