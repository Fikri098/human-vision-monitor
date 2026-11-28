"""add expression metrics and system settings table

Revision ID: e4a7192bf5d1
Revises: b7d2e5a41c93
Create Date: 2026-11-14 13:30:00.000000

Adds:
1. detection_results columns: expression, expression_confidence, eye_aspect_ratio,
   face_detected, head_pitch, head_yaw, head_roll
2. system_settings table
3. index idx_sessions_start_time
"""

from alembic import op
import sqlalchemy as sa

revision = "e4a7192bf5d1"
down_revision = "b7d2e5a41c93"
branch_labels = None
depends_on = None


def upgrade():
    # 1. Add columns to detection_results using batch_alter_table for SQLite compatibility
    with op.batch_alter_table("detection_results") as batch:
        batch.add_column(
            sa.Column(
                "face_detected", sa.Boolean(), nullable=True, server_default=sa.true()
            )
        )
        batch.add_column(sa.Column("eye_aspect_ratio", sa.Float(), nullable=True))
        batch.add_column(sa.Column("expression", sa.String(length=20), nullable=True))
        batch.add_column(sa.Column("expression_confidence", sa.Float(), nullable=True))
        batch.add_column(sa.Column("head_pitch", sa.Float(), nullable=True))
        batch.add_column(sa.Column("head_yaw", sa.Float(), nullable=True))
        batch.add_column(sa.Column("head_roll", sa.Float(), nullable=True))

    # 2. Add index on sessions(start_time)
    with op.batch_alter_table("sessions") as batch:
        batch.create_index("idx_sessions_start_time", ["start_time"], unique=False)

    # 3. Create system_settings table
    op.create_table(
        "system_settings",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("setting_key", sa.String(length=100), nullable=False, unique=True),
        sa.Column("setting_value", sa.String(), nullable=False),
        sa.Column(
            "setting_type",
            sa.String(length=20),
            nullable=False,
            server_default="string",
        ),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=True
        ),
    )


def downgrade():
    op.drop_table("system_settings")

    op.execute("DROP INDEX IF EXISTS idx_sessions_start_time")

    with op.batch_alter_table("detection_results") as batch:
        batch.drop_column("head_roll")
        batch.drop_column("head_yaw")
        batch.drop_column("head_pitch")
        batch.drop_column("expression_confidence")
        batch.drop_column("expression")
        batch.drop_column("eye_aspect_ratio")
        batch.drop_column("face_detected")
