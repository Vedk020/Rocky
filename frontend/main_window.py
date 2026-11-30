"""Main PySide6 window for online multiplayer chess."""

from __future__ import annotations

from typing import Any, Optional

import httpx
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from chess_engine import Color, Piece

from .api_client import ChessApiClient, GameWebSocketClient
from .board_widget import ChessBoardWidget


def _format_time(seconds: int) -> str:
    seconds = max(0, seconds)
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


class MainWindow(QMainWindow):
    """Desktop chess client window connected to the FastAPI backend."""

    def __init__(self, api_client: ChessApiClient) -> None:
        super().__init__()
        self.api_client = api_client
        self.ws_client = GameWebSocketClient(self)
        self.current_room_code: Optional[str] = None
        self.latest_state: Optional[dict[str, Any]] = None
        self.white_time = 600
        self.black_time = 600
        self._game_over_notified = False

        username = (api_client.user or {}).get("username", "Player")
        self.setWindowTitle(f"Chusss Chess — {username}")
        self.resize(980, 700)

        self._build_ui()
        self._connect_signals()

        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(self._tick_local_clock)
        self._clock_timer.start(1000)

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)

        # Left/Center: Top info bar + ChessBoardWidget
        left_col = QVBoxLayout()
        top_bar = QHBoxLayout()

        self.status_label = QLabel("Create or join a room to play")
        self.status_label.setFont(QFont("Arial", 14, QFont.Weight.Bold))
        self.white_clock_label = QLabel("White: 10:00")
        self.black_clock_label = QLabel("Black: 10:00")
        self.points_label = QLabel("Points — W: 0 | B: 0")

        top_bar.addWidget(self.status_label, stretch=2)
        top_bar.addWidget(self.white_clock_label)
        top_bar.addWidget(self.black_clock_label)
        top_bar.addWidget(self.points_label)
        left_col.addLayout(top_bar)

        self.board_widget = ChessBoardWidget()
        left_col.addWidget(self.board_widget, stretch=1)
        root.addLayout(left_col, stretch=3)

        # Right panel: Room controls, captured pieces, move history
        right_col = QVBoxLayout()

        self.room_label = QLabel("Room: —")
        self.room_label.setFont(QFont("Arial", 12, QFont.Weight.Bold))
        right_col.addWidget(self.room_label)

        self.create_btn = QPushButton("Create Room")
        self.join_btn = QPushButton("Join Room by Code")
        self.match_btn = QPushButton("Quick Match")
        self.ai_btn = QPushButton("Play vs AI")
        self.resign_btn = QPushButton("Resign")
        self.resign_btn.setEnabled(False)

        for btn in (self.create_btn, self.join_btn, self.match_btn, self.ai_btn, self.resign_btn):
            right_col.addWidget(btn)

        self.captured_white_label = QLabel("Captured by White: —")
        self.captured_black_label = QLabel("Captured by Black: —")
        self.captured_white_label.setWordWrap(True)
        self.captured_black_label.setWordWrap(True)
        right_col.addWidget(self.captured_white_label)
        right_col.addWidget(self.captured_black_label)

        right_col.addWidget(QLabel("Move History (SAN):"))
        self.moves_list = QListWidget()
        right_col.addWidget(self.moves_list, stretch=1)

        root.addLayout(right_col, stretch=1)

    def _connect_signals(self) -> None:
        self.create_btn.clicked.connect(self._on_create_room)
        self.join_btn.clicked.connect(self._on_join_room)
        self.match_btn.clicked.connect(self._on_quick_match)
        self.ai_btn.clicked.connect(self._on_play_ai)
        self.resign_btn.clicked.connect(self._on_resign)

        self.board_widget.move_requested.connect(self.ws_client.send_move)
        self.ws_client.state_received.connect(self._on_state_received)
        self.ws_client.error_received.connect(
            lambda msg: QMessageBox.warning(self, "Server Message", msg)
        )

    def _connect_room_ws(self, state: dict[str, Any]) -> None:
        self.current_room_code = state["room_code"]
        self._game_over_notified = False
        self._on_state_received(state)
        if self.api_client.token and self.current_room_code:
            self.ws_client.connect_to_room(
                self.api_client.base_url,
                self.current_room_code,
                self.api_client.token,
            )

    def _on_create_room(self) -> None:
        try:
            state = self.api_client.create_room()
            self._connect_room_ws(state)
        except httpx.HTTPError as exc:
            QMessageBox.warning(self, "Error", f"Could not create room:\n{exc}")

    def _on_join_room(self) -> None:
        code, ok = QInputDialog.getText(self, "Join Room", "Enter 6-character room code:")
        if not ok or not code.strip():
            return
        try:
            state = self.api_client.join_room(code.strip())
            self._connect_room_ws(state)
        except httpx.HTTPError as exc:
            QMessageBox.warning(self, "Error", f"Could not join room:\n{exc}")

    def _on_quick_match(self) -> None:
        try:
            state = self.api_client.quick_match()
            self._connect_room_ws(state)
        except httpx.HTTPError as exc:
            QMessageBox.warning(self, "Error", f"Matchmaking failed:\n{exc}")

    def _on_play_ai(self) -> None:
        difficulty, ok = QInputDialog.getItem(
            self, "Play vs AI", "Select difficulty:", ["easy", "medium", "hard", "expert"], 1, False
        )
        if not ok:
            return
        try:
            state = self.api_client.create_ai_game(difficulty=difficulty)
            self._connect_room_ws(state)
        except httpx.HTTPError as exc:
            QMessageBox.warning(self, "Error", f"Could not start AI game:\n{exc}")

    def _on_resign(self) -> None:
        confirm = QMessageBox.question(
            self, "Resign", "Are you sure you want to resign?"
        )
        if confirm == QMessageBox.StandardButton.Yes:
            self.ws_client.send_resign()

    def _on_state_received(self, state: dict[str, Any]) -> None:
        if not state:
            return
        self.latest_state = state
        self.room_label.setText(f"Room: {state.get('room_code', '—')}")

        my_id = (self.api_client.user or {}).get("id")
        player_color: Optional[Color] = None
        if my_id == state.get("white_player_id"):
            player_color = Color.WHITE
        elif my_id == state.get("black_player_id"):
            player_color = Color.BLACK

        status = state.get("status", "in_progress")
        interactive = status in ("in_progress", "check") and player_color is not None
        self.board_widget.set_state(state["fen"], player_color, interactive)

        self.white_time = int(state.get("white_time_seconds", 600))
        self.black_time = int(state.get("black_time_seconds", 600))
        self._update_clock_labels()

        self.points_label.setText(
            f"Points — W: {state.get('white_points', 0)} | B: {state.get('black_points', 0)}"
        )

        w_caps = "".join(Piece.from_code(c).symbol for c in state.get("captured_by_white", []))
        b_caps = "".join(Piece.from_code(c).symbol for c in state.get("captured_by_black", []))
        self.captured_white_label.setText(f"Captured by White: {w_caps or '—'}")
        self.captured_black_label.setText(f"Captured by Black: {b_caps or '—'}")

        self.moves_list.clear()
        sans = state.get("san_history", [])
        for idx in range(0, len(sans), 2):
            move_no = idx // 2 + 1
            w_san = sans[idx]
            b_san = sans[idx + 1] if idx + 1 < len(sans) else ""
            self.moves_list.addItem(f"{move_no}. {w_san} {b_san}".strip())
        self.moves_list.scrollToBottom()

        w_name = state.get("white_username") or "Waiting..."
        b_name = state.get("black_username") or "Waiting..."
        turn_name = w_name if state.get("current_turn") == "w" else b_name
        self.status_label.setText(f"{w_name} vs {b_name} — {status.upper()} ({turn_name})")

        is_over = status not in ("waiting", "in_progress", "check")
        self.resign_btn.setEnabled(not is_over and player_color is not None and status != "waiting")

        if is_over and not self._game_over_notified:
            self._game_over_notified = True
            winner = state.get("winner")
            winner_text = "Draw" if not winner else ("White wins!" if winner == "w" else "Black wins!")
            QMessageBox.information(self, "Game Over", f"{status.upper()}: {winner_text}")

    def _tick_local_clock(self) -> None:
        if not self.latest_state:
            return
        if self.latest_state.get("status") not in ("in_progress", "check"):
            return
        if self.latest_state.get("current_turn") == "w":
            self.white_time = max(0, self.white_time - 1)
        else:
            self.black_time = max(0, self.black_time - 1)
        self._update_clock_labels()

    def _update_clock_labels(self) -> None:
        self.white_clock_label.setText(f"White: {_format_time(self.white_time)}")
        self.black_clock_label.setText(f"Black: {_format_time(self.black_time)}")

    def closeEvent(self, event) -> None:
        self.ws_client.disconnect_ws()
        self.api_client.close()
        super().closeEvent(event)
