"""HTTP and WebSocket clients for connecting the PySide6 desktop app to FastAPI."""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx
from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtWebSockets import QWebSocket


class ChessApiClient:
    """Synchronous REST client for authentication and room management."""

    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        self.base_url = base_url.rstrip("/")
        self.token: Optional[str] = None
        self.user: Optional[dict[str, Any]] = None
        self._client = httpx.Client(base_url=self.base_url, timeout=10.0)

    def _headers(self) -> dict[str, str]:
        if not self.token:
            return {}
        return {"Authorization": f"Bearer {self.token}"}

    def register(self, username: str, email: str, password: str) -> dict[str, Any]:
        resp = self._client.post(
            "/auth/register",
            json={"username": username, "email": email, "password": password},
        )
        resp.raise_for_status()
        data = resp.json()
        self.token = data["access_token"]
        self.user = data["user"]
        return data

    def login(self, username: str, password: str) -> dict[str, Any]:
        resp = self._client.post(
            "/auth/login",
            json={"username": username, "password": password},
        )
        resp.raise_for_status()
        data = resp.json()
        self.token = data["access_token"]
        self.user = data["user"]
        return data

    def create_room(self, time_control_seconds: int = 600, preferred_color: str = "w") -> dict[str, Any]:
        resp = self._client.post(
            "/games/rooms",
            json={
                "time_control_seconds": time_control_seconds,
                "preferred_color": preferred_color,
            },
            headers=self._headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def join_room(self, room_code: str) -> dict[str, Any]:
        resp = self._client.post(
            f"/games/rooms/{room_code.strip().upper()}/join",
            headers=self._headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def quick_match(self) -> dict[str, Any]:
        resp = self._client.post("/games/matchmaking", headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def create_ai_game(
        self,
        difficulty: str = "medium",
        preferred_color: str = "w",
        time_control_seconds: int = 600,
    ) -> dict[str, Any]:
        resp = self._client.post(
            "/games/ai",
            json={
                "difficulty": difficulty,
                "preferred_color": preferred_color,
                "time_control_seconds": time_control_seconds,
            },
            headers=self._headers(),
        )
        resp.raise_for_status()
        return resp.json()

    def close(self) -> None:
        self._client.close()


class GameWebSocketClient(QObject):
    """Qt-native WebSocket client emitting signals on server state updates."""

    connected = Signal()
    disconnected = Signal()
    state_received = Signal(dict)
    error_received = Signal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._ws = QWebSocket()
        self._ws.connected.connect(self.connected.emit)
        self._ws.disconnected.connect(self.disconnected.emit)
        self._ws.textMessageReceived.connect(self._on_text_message)
        self._ws.errorOccurred.connect(lambda err: self.error_received.emit(self._ws.errorString()))

    def connect_to_room(self, base_url: str, room_code: str, token: str) -> None:
        ws_base = base_url.rstrip("/").replace("https://", "wss://").replace("http://", "ws://")
        url = QUrl(f"{ws_base}/ws/games/{room_code}?token={token}")
        self._ws.close()
        self._ws.open(url)

    def send_move(self, uci: str) -> None:
        self._ws.sendTextMessage(json.dumps({"type": "move", "uci": uci}))

    def send_resign(self) -> None:
        self._ws.sendTextMessage(json.dumps({"type": "resign"}))

    def request_sync(self) -> None:
        self._ws.sendTextMessage(json.dumps({"type": "sync"}))

    def disconnect_ws(self) -> None:
        self._ws.close()

    def _on_text_message(self, message: str) -> None:
        try:
            payload = json.loads(message)
        except json.JSONDecodeError:
            self.error_received.emit("Received invalid JSON from server")
            return

        msg_type = payload.get("type")
        if msg_type == "game_state":
            self.state_received.emit(payload.get("data", {}))
        elif msg_type == "error":
            self.error_received.emit(str(payload.get("detail", "Server error")))
