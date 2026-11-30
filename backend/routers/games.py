"""REST endpoints for room creation, joining, matchmaking, and game state."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import GameRecord, MoveRecord, User
from ..room_manager import GameRoom, room_manager
from ..schemas import AiGameCreateRequest, GameStateOut, MoveRequest, RoomCreateRequest, RoomSummaryOut

router = APIRouter(prefix="/games", tags=["games"])


def _sync_room_to_db(db: Session, room: GameRoom, last_move_uci: str | None = None) -> None:
    """Persist or update the room's GameRecord (and optional latest MoveRecord) in the DB."""
    record = db.scalar(select(GameRecord).where(GameRecord.room_code == room.room_code))
    state = room.to_state_dict()
    if record is None:
        record = GameRecord(
            room_code=room.room_code,
            white_player_id=room.white_player_id,
            black_player_id=room.black_player_id,
            status=state["status"],
            winner_color=state["winner"],
            fen=state["fen"],
            pgn_moves=" ".join(state["san_history"]),
            white_time_remaining=room.white_time_seconds,
            black_time_remaining=room.black_time_seconds,
        )
        db.add(record)
        db.flush()
    else:
        record.white_player_id = room.white_player_id
        record.black_player_id = room.black_player_id
        record.status = state["status"]
        record.winner_color = state["winner"]
        record.fen = state["fen"]
        record.pgn_moves = " ".join(state["san_history"])
        record.white_time_remaining = room.white_time_seconds
        record.black_time_remaining = room.black_time_seconds

    if last_move_uci is not None and room.game.san_history:
        move_num = len(room.game.move_history)
        moved_color = room.game.current_turn.opponent.value
        db.add(
            MoveRecord(
                game_id=record.id,
                move_number=move_num,
                color=moved_color,
                uci=last_move_uci,
                san=room.game.san_history[-1],
                fen_after=state["fen"],
            )
        )
    db.commit()


@router.post("/rooms", response_model=GameStateOut, status_code=status.HTTP_201_CREATED)
async def create_room(
    payload: RoomCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameStateOut:
    """Create a new game room and join it."""
    room = await room_manager.create_room(
        user_id=current_user.id,
        username=current_user.username,
        time_control_seconds=payload.time_control_seconds,
        preferred_color=payload.preferred_color,
    )
    _sync_room_to_db(db, room)
    return GameStateOut(**room.to_state_dict())


@router.post("/ai", response_model=GameStateOut, status_code=status.HTTP_201_CREATED)
async def create_ai_game(
    payload: AiGameCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameStateOut:
    """Create a single-player game room against the Chess AI."""
    room = await room_manager.create_ai_room(
        user_id=current_user.id,
        username=current_user.username,
        difficulty=payload.difficulty,
        preferred_color=payload.preferred_color,
        time_control_seconds=payload.time_control_seconds,
    )
    _sync_room_to_db(db, room)
    return GameStateOut(**room.to_state_dict())


@router.post("/rooms/{room_code}/join", response_model=GameStateOut)
async def join_room(
    room_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameStateOut:
    """Join an existing game room by its room code."""
    try:
        room = await room_manager.join_room(room_code, current_user.id, current_user.username)
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    _sync_room_to_db(db, room)
    await room.broadcast_state()
    return GameStateOut(**room.to_state_dict())


@router.post("/matchmaking", response_model=GameStateOut)
async def quick_match(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameStateOut:
    """Join an open waiting room or create a new one for matchmaking."""
    room = await room_manager.find_or_create_match(current_user.id, current_user.username)
    _sync_room_to_db(db, room)
    await room.broadcast_state()
    return GameStateOut(**room.to_state_dict())


@router.get("/rooms", response_model=list[RoomSummaryOut])
def list_rooms() -> list[RoomSummaryOut]:
    """List all active game rooms."""
    return [
        RoomSummaryOut(
            room_code=r.room_code,
            white_username=r.white_username,
            black_username=r.black_username,
            status=r.to_state_dict()["status"],
            is_full=r.is_full,
        )
        for r in room_manager.list_rooms()
    ]


@router.get("/rooms/{room_code}", response_model=GameStateOut)
def get_room_state(room_code: str) -> GameStateOut:
    """Get the current authoritative state of a game room."""
    room = room_manager.get_room(room_code)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    return GameStateOut(**room.to_state_dict())


@router.post("/rooms/{room_code}/move", response_model=GameStateOut)
async def make_move_rest(
    room_code: str,
    payload: MoveRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameStateOut:
    """Submit a move via REST (server-authoritative) and broadcast to WebSocket clients."""
    room = room_manager.get_room(room_code)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    try:
        move = room.apply_move(current_user.id, payload.uci)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    _sync_room_to_db(db, room, last_move_uci=move.uci)
    ai_move = room.maybe_apply_ai_move()
    if ai_move is not None:
        _sync_room_to_db(db, room, last_move_uci=ai_move.uci)
    await room.broadcast_state()
    return GameStateOut(**room.to_state_dict())


@router.post("/rooms/{room_code}/resign", response_model=GameStateOut)
async def resign_rest(
    room_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GameStateOut:
    """Resign the game via REST and broadcast to WebSocket clients."""
    room = room_manager.get_room(room_code)
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found")
    try:
        room.resign(current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    _sync_room_to_db(db, room)
    await room.broadcast_state()
    return GameStateOut(**room.to_state_dict())
