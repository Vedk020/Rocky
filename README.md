# Rooky / Chusss

A multiplayer Python chess application converted from the original JavaFX `Main.java` implementation.

## Implemented Phases

### Phase 1 — Chess Engine (`chess_engine/`)
- `pieces.py`: `Color`, `PieceType`, `Piece`, piece point values, and Unicode symbols.
- `moves.py`: `Position`, `Move`, path-blocking checks, and pseudo-legal move generation.
- `board.py`: `Board` (8x8 grid), `CastlingRights`, move application, and ASCII rendering.
- `rules.py`: Attack detection, check, full legal move validation (pins, castling through/out of check), checkmate, stalemate, and insufficient material.
- `notation.py`: Algebraic coordinates, UCI, SAN, and FEN serialization/parsing.
- `game.py`: `Game` state machine (turns, captures, points, move history, 50-move & threefold repetition draws, resignation, reset).

### Phase 2 — Backend with FastAPI (`backend/`)
- `auth.py` & `routers/auth.py`: PBKDF2-HMAC-SHA256 password hashing, JWT authentication (`/auth/register`, `/auth/login`, `/auth/me`).
- `room_manager.py`: Server-authoritative `GameRoom` & `RoomManager` with room codes, quick matchmaking, and clock tracking.
- `routers/games.py`: REST endpoints for room creation, joining, matchmaking, state, moves, and resignation.
- `routers/ws.py`: Real-time WebSocket endpoint (`/ws/games/{room_code}?token=...`).

### Phase 3 — Desktop Client with PySide6 (`frontend/`)
- `api_client.py`: `ChessApiClient` (REST) and `GameWebSocketClient` (Qt `QWebSocket`).
- `auth_dialog.py`: Login / Register dialog.
- `board_widget.py`: Interactive 8x8 chessboard with legal-move highlights, board flipping, and pawn promotion picker.
- `main_window.py` & `app.py`: Full desktop UI with clocks, material points, captured pieces, SAN move history, and room controls.

### Phase 4 — Database, Docker & CI/CD
- `backend/models.py` & `backend/database.py`: SQLAlchemy 2.0 models (`User`, `GameRecord`, `MoveRecord`).
- `alembic.ini` & `alembic/`: Alembic migration setup with `0001_initial_schema.py`.
- `Dockerfile` & `docker-compose.yml`: PostgreSQL 16 + FastAPI backend stack.
- `.github/workflows/ci.yml`: Automated tests, syntax check, and Docker image build.

## Quick Start

### Run Chess Engine Tests
```bash
python3 -m unittest discover -s tests -v
```

### Run Backend + PostgreSQL via Docker
```bash
cp .env.example .env
docker compose up --build
```
The API will be available at `http://localhost:8000` (Swagger docs at `/docs`).

### Run Desktop Client
```bash
pip install -r requirements-client.txt
python3 -m frontend.app
```

### Phase 5 — Chess AI (`ai/`)
- `evaluator.py`: Centipawn material + piece-square table evaluation.
- `search.py`: Minimax with alpha-beta pruning, MVV-LVA move ordering, and `Difficulty` levels (`easy`, `medium`, `hard`, `expert`).
- `stockfish.py`: Optional Stockfish UCI wrapper with automatic fallback to the built-in Minimax engine.
- Integrated into the backend (`POST /games/ai`) and desktop client ("Play vs AI").

## Hosting & Deployment

### Option 1: Docker Compose (Local or VPS)
```bash
cp .env.example .env
docker compose up --build -d
```

### Option 2: Render (One-Click Blueprint)
Push this repository to GitHub and create a new **Blueprint** on Render using [render.yaml](render.yaml). Render will automatically provision the PostgreSQL database (`chusss-db`), inject `DATABASE_URL` and `JWT_SECRET_KEY`, run Alembic migrations, and expose the FastAPI + WebSocket server.

### Run Desktop Client (Connecting to Local or Hosted Backend)
```bash
source venv/bin/activate
python3 -m pip install --default-timeout=300 --retries=10 -r requirements-client.txt
python3 -m frontend.app
```
Enter your hosted backend URL (e.g. `https://chusss-backend.onrender.com`) in the Sign In dialog.
