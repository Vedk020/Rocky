"""Initial schema for users, games, and moves.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-30
"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("username", sa.String(length=32), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False, server_default="1200"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_users_id", "users", ["id"])
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.create_table(
        "games",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("room_code", sa.String(length=16), nullable=False),
        sa.Column("white_player_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("black_player_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="waiting"),
        sa.Column("winner_color", sa.String(length=1), nullable=True),
        sa.Column("fen", sa.String(length=128), nullable=False),
        sa.Column("pgn_moves", sa.Text(), nullable=False, server_default=""),
        sa.Column("white_time_remaining", sa.Integer(), nullable=False, server_default="600"),
        sa.Column("black_time_remaining", sa.Integer(), nullable=False, server_default="600"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_games_id", "games", ["id"])
    op.create_index("ix_games_room_code", "games", ["room_code"], unique=True)

    op.create_table(
        "moves",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("game_id", sa.Integer(), sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("move_number", sa.Integer(), nullable=False),
        sa.Column("color", sa.String(length=1), nullable=False),
        sa.Column("uci", sa.String(length=8), nullable=False),
        sa.Column("san", sa.String(length=16), nullable=False),
        sa.Column("fen_after", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_moves_id", "moves", ["id"])
    op.create_index("ix_moves_game_id", "moves", ["game_id"])


def downgrade() -> None:
    op.drop_index("ix_moves_game_id", table_name="moves")
    op.drop_index("ix_moves_id", table_name="moves")
    op.drop_table("moves")

    op.drop_index("ix_games_room_code", table_name="games")
    op.drop_index("ix_games_id", table_name="games")
    op.drop_table("games")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_index("ix_users_id", table_name="users")
    op.drop_table("users")
