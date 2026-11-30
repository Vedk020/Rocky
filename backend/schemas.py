"""Pydantic v2 request and response schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    """Payload for registering a new user."""

    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    """Payload for logging in."""

    username: str
    password: str


class UserOut(BaseModel):
    """Public user representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: EmailStr
    rating: int
    created_at: datetime


class Token(BaseModel):
    """JWT access token response."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RoomCreateRequest(BaseModel):
    """Request to create a new game room."""

    time_control_seconds: int = Field(default=600, ge=60, le=7200)
    preferred_color: str = Field(default="w", pattern=r"^(w|b)$")


class AiGameCreateRequest(BaseModel):
    """Request to create a single-player game against the Chess AI."""

    difficulty: str = Field(default="medium", pattern=r"^(easy|medium|hard|expert)$")
    preferred_color: str = Field(default="w", pattern=r"^(w|b)$")
    time_control_seconds: int = Field(default=600, ge=60, le=7200)


class MoveRequest(BaseModel):
    """UCI move payload."""

    uci: str = Field(min_length=4, max_length=5)


class RoomSummaryOut(BaseModel):
    """Summary of an active game room."""

    room_code: str
    white_username: Optional[str] = None
    black_username: Optional[str] = None
    status: str
    is_full: bool


class GameStateOut(BaseModel):
    """Authoritative game state snapshot sent over REST and WebSocket."""

    room_code: str
    fen: str
    current_turn: str
    status: str
    winner: Optional[str] = None
    white_player_id: Optional[int] = None
    black_player_id: Optional[int] = None
    white_username: Optional[str] = None
    black_username: Optional[str] = None
    white_time_seconds: int
    black_time_seconds: int
    white_points: int
    black_points: int
    captured_by_white: list[str]
    captured_by_black: list[str]
    san_history: list[str]
    move_history: list[str]
