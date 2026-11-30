"""WebSocket endpoint for real-time server-authoritative gameplay."""

from __future__ import annotations

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status

from ..auth import decode_access_token
from ..database import SessionLocal
from ..room_manager import room_manager
from .games import _sync_room_to_db

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/games/{room_code}")
async def game_websocket(
    websocket: WebSocket,
    room_code: str,
    token: str = Query(...),
) -> None:
    """Real-time WebSocket channel for a chess room.

    Client messages:
      - {"type": "move", "uci": "e2e4"}
      - {"type": "resign"}
      - {"type": "sync"}
      - {"type": "ping"}
    """
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user_id = int(payload["sub"])
    room = room_manager.get_room(room_code)
    if room is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    room.connections[user_id] = websocket
    await websocket.send_json({"type": "game_state", "data": room.to_state_dict()})

    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")

            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
            elif msg_type == "sync":
                await websocket.send_json({"type": "game_state", "data": room.to_state_dict()})
            elif msg_type == "move":
                uci = str(msg.get("uci", ""))
                try:
                    move = room.apply_move(user_id, uci)
                except ValueError as exc:
                    await websocket.send_json({"type": "error", "detail": str(exc)})
                    continue

                with SessionLocal() as db:
                    _sync_room_to_db(db, room, last_move_uci=move.uci)
                await room.broadcast_state()

                ai_move = room.maybe_apply_ai_move()
                if ai_move is not None:
                    with SessionLocal() as db:
                        _sync_room_to_db(db, room, last_move_uci=ai_move.uci)
                    await room.broadcast_state()
            elif msg_type == "resign":
                try:
                    room.resign(user_id)
                except ValueError as exc:
                    await websocket.send_json({"type": "error", "detail": str(exc)})
                    continue

                with SessionLocal() as db:
                    _sync_room_to_db(db, room)
                await room.broadcast_state()
            else:
                await websocket.send_json({"type": "error", "detail": f"Unknown message type: {msg_type!r}"})
    except WebSocketDisconnect:
        room.connections.pop(user_id, None)
