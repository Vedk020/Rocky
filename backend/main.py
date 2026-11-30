"""FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import settings
from .database import Base, engine, get_db
from .routers import auth, games, ws


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables automatically in local dev if migrations haven't been run."""
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(games.router)
app.include_router(ws.router)


@app.get("/", tags=["health"])
def root() -> dict[str, str]:
    """Root endpoint with API metadata."""
    return {
        "name": settings.app_name,
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
    }


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Liveness check endpoint for Docker / load balancers."""
    return {"status": "ok"}


@app.get("/health/db", tags=["health"])
def db_health_check(db: Session = Depends(get_db)) -> dict[str, str]:
    """Readiness check verifying database connectivity."""
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database unavailable",
        ) from exc
    return {"status": "ok", "database": "connected"}
