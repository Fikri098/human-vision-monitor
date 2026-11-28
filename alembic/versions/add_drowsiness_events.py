"""add drowsiness events table for driver monitoring

Revision ID: 7x8y9z0a1b2c
Revises: 6d4e9a1b2c73
Create Date: 2026-11-25 14:00:00.000000

Adds a drowsiness_events table to track driver drowsiness alerts:
- event_type: NORMAL / WARN / ALARM
- level: current drowsiness level
- started_at/ended_at: event duration
- duration_ms: total duration in milliseconds
- ear_min: minimum EAR during event
- acknowledged: whether user acknowledged the alert

This is an additive migration — it does not modify or drop any existing tables/columns.
"""

from alembic import op
import sqlalchemy as sa

revision = "7x8y9z0a1b2c"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "drowsiness_events",
        sa.Column("id", sa.Integer(), nullable=False, primary_key=True),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=10), nullable=False),
        sa.Column("level", sa.String(length=10), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("ended_at", sa.DateTime(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("ear_min", sa.Float(), nullable=True),
        sa.Column("acknowledged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.ForeignKeyConstraint(["session_id"], ["sessions.id"], ondelete="CASCADE"),
    )
    # Index untuk query laporan per session
    op.create_index(
        "idx_drowsiness_session_id",
        "drowsiness_events",
        ["session_id"],
        unique=False,
    )
    op.create_index(
        "idx_drowsiness_started_at",
        "drowsiness_events",
        ["started_at"],
        unique=False,
    )


def downgrade():
    op.drop_index("idx_drowsiness_started_at", table_name="drowsiness_events")
    op.drop_index("idx_drowsiness_session_id", table_name="drowsiness_events")
    op.drop_table("drowsiness_events")