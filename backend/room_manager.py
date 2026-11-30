"""Server-authoritative game room management, matchmaking, and WebSocket broadcasting."""

from __future__ import annotations

import asyncio
import secrets
import string
import time
from dataclasses import dataclass, field
from typing import Optional

from fastapi import WebSocket

from ai import Difficulty, StockfishEngine
from chess_engine import Color, Game, GameStatus, Move


def _generate_room_code(length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@dataclass
class GameRoom:
    """Server-authoritative chess room holding a chess_engine.Game and connected clients."""

    room_code: str
    time_control_seconds: int = 600
    game: Game = field(default_factory=Game)
    white_player_id: Optional[int] = None
    black_player_id: Optional[int] = None
    white_username: Optional[str] = None
    black_username: Optional[str] = None
    white_time_seconds: int = 600
    black_time_seconds: int = 600
    last_move_timestamp: Optional[float] = None
    is_ai_game: bool = False
    ai_color: Optional[Color] = None
    ai_difficulty: Difficulty = Difficulty.MEDIUM
    connections: dict[int, WebSocket] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.white_time_seconds = self.time_control_seconds
        self.black_time_seconds = self.time_control_seconds

    @property
    def is_full(self) -> bool:
        if self.is_ai_game:
            return self.white_player_id is not None or self.black_player_id is not None
        return self.white_player_id is not None and self.black_player_id is not None

    def assign_player(self, user_id: int, username: str, preferred_color: Optional[str] = None) -> Color:
        """Assign a player to White or Black, or return their existing color."""
        if self.white_player_id == user_id:
            return Color.WHITE
        if self.black_player_id == user_id:
            return Color.BLACK

        if preferred_color == "b" and self.black_player_id is None:
            self.black_player_id = user_id
            self.black_username = username
            return Color.BLACK
        if self.white_player_id is None:
            self.white_player_id = user_id
            self.white_username = username
            return Color.WHITE
        if self.black_player_id is None:
            self.black_player_id = user_id
            self.black_username = username
            return Color.BLACK

        raise ValueError("Room is already full")

    def player_color(self, user_id: int) -> Optional[Color]:
        if self.white_player_id == user_id:
            return Color.WHITE
        if self.black_player_id == user_id:
            return Color.BLACK
        return None

    def _deduct_elapsed_time(self) -> None:
        if self.last_move_timestamp is None or self.game.is_game_over:
            return
        now = time.monotonic()
        elapsed = int(now - self.last_move_timestamp)
        if elapsed <= 0:
            return
        if self.game.current_turn is Color.WHITE:
            self.white_time_seconds = max(0, self.white_time_seconds - elapsed)
        else:
            self.black_time_seconds = max(0, self.black_time_seconds - elapsed)

    def apply_move(self, user_id: int, uci: str) -> Move:
        """Validate turn & legality authoritatively on the server and apply the move."""
        color = self.player_color(user_id)
        if color is None:
            raise ValueError("You are not a player in this room")
        if not self.is_full:
            raise ValueError("Waiting for an opponent to join")
        if color is not self.game.current_turn:
            raise ValueError("It is not your turn")

        self._deduct_elapsed_time()
        move = self.game.make_move_uci(uci)
        self.last_move_timestamp = time.monotonic()
        return move

    def maybe_apply_ai_move(self) -> Optional[Move]:
        """If this is an AI game and it's the AI's turn, compute and apply its move."""
        if (
            not self.is_ai_game
            or self.ai_color is None
            or self.game.is_game_over
            or self.game.current_turn is not self.ai_color
        ):
            return None

        engine = StockfishEngine()
        ai_move = engine.choose_move(self.game, difficulty=self.ai_difficulty)
        if ai_move is None:
            return None
        self.game.make_move(ai_move.from_pos, ai_move.to_pos, ai_move.promotion)
        self.last_move_timestamp = time.monotonic()
        return ai_move

    def resign(self, user_id: int) -> None:
        """Resign the game for `user_id`."""
        color = self.player_color(user_id)
        if color is None:
            raise ValueError("You are not a player in this room")
        self.game.resign(color)

    def to_state_dict(self) -> dict:
        """Serialize the room and game state into a JSON-ready dictionary."""
        return {
            "room_code": self.room_code,
            "fen": self.game.to_fen(),
            "current_turn": self.game.current_turn.value,
            "status": "waiting" if not self.is_full and self.game.status is GameStatus.IN_PROGRESS else self.game.status.value,
            "winner": self.game.winner.value if self.game.winner else None,
            "white_player_id": self.white_player_id,
            "black_player_id": self.black_player_id,
            "white_username": self.white_username,
            "black_username": self.black_username,
            "white_time_seconds": self.white_time_seconds,
            "black_time_seconds": self.black_time_seconds,
            "white_points": self.game.white_points,
            "black_points": self.game.black_points,
            "captured_by_white": [p.code for p in self.game.captured_by_white],
            "captured_by_black": [p.code for p in self.game.captured_by_black],
            "san_history": list(self.game.san_history),
            "move_history": [m.uci for m in self.game.move_history],
        }

    async def broadcast_state(self) -> None:
        """Send the authoritative game state to all connected WebSocket clients."""
        payload = {"type": "game_state", "data": self.to_state_dict()}
        disconnected: list[int] = []
        for uid, ws in list(self.connections.items()):
            try:
                await ws.send_json(payload)
            except Exception:
                disconnected.append(uid)
        for uid in disconnected:
            self.connections.pop(uid, None)


class RoomManager:
    """Manages active game rooms and quick-matchmaking."""

    def __init__(self) -> None:
        self.rooms: dict[str, GameRoom] = {}
        self._lock = asyncio.Lock()

    async def create_room(
        self,
        user_id: int,
        username: str,
        time_control_seconds: int = 600,
        preferred_color: str = "w",
    ) -> GameRoom:
        async with self._lock:
            code = _generate_room_code()
            while code in self.rooms:
                code = _generate_room_code()
            room = GameRoom(room_code=code, time_control_seconds=time_control_seconds)
            room.assign_player(user_id, username, preferred_color=preferred_color)
            self.rooms[code] = room
            return room

    async def create_ai_room(
        self,
        user_id: int,
        username: str,
        difficulty: str = "medium",
        preferred_color: str = "w",
        time_control_seconds: int = 600,
    ) -> GameRoom:
        """Create a single-player room against the Chess AI."""
        async with self._lock:
            code = _generate_room_code()
            while code in self.rooms:
                code = _generate_room_code()
            diff = Difficulty(difficulty)
            ai_col = Color.BLACK if preferred_color == "w" else Color.WHITE
            room = GameRoom(
                room_code=code,
                time_control_seconds=time_control_seconds,
                is_ai_game=True,
                ai_color=ai_col,
                ai_difficulty=diff,
            )
            room.assign_player(user_id, username, preferred_color=preferred_color)
            if ai_col is Color.WHITE:
                room.white_username = f"Chusss AI ({diff.value})"
                room.maybe_apply_ai_move()
            else:
                room.black_username = f"Chusss AI ({diff.value})"
            self.rooms[code] = room
            return room

    async def join_room(self, room_code: str, user_id: int, username: str) -> GameRoom:
        async with self._lock:
            room = self.rooms.get(room_code.upper())
            if room is None:
                raise KeyError(f"Room {room_code!r} not found")
            room.assign_player(user_id, username)
            if room.is_full and room.last_move_timestamp is None:
                room.last_move_timestamp = time.monotonic()
            return room

    async def find_or_create_match(
        self,
        user_id: int,
        username: str,
        time_control_seconds: int = 600,
    ) -> GameRoom:
        """Join an open waiting room or create a new one if none are available."""
        async with self._lock:
            for room in self.rooms.values():
                if (
                    not room.is_full
                    and not room.game.is_game_over
                    and room.white_player_id != user_id
                    and room.black_player_id != user_id
                ):
                    room.assign_player(user_id, username)
                    room.last_move_timestamp = time.monotonic()
                    return room

            code = _generate_room_code()
            while code in self.rooms:
                code = _generate_room_code()
            room = GameRoom(room_code=code, time_control_seconds=time_control_seconds)
            room.assign_player(user_id, username, preferred_color="w")
            self.rooms[code] = room
            return room

    def get_room(self, room_code: str) -> Optional[GameRoom]:
        return self.rooms.get(room_code.upper())

    def list_rooms(self) -> list[GameRoom]:
        return list(self.rooms.values())


room_manager = RoomManager()
