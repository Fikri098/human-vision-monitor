"""add is_admin column to users

Revision ID: a1b2c3d4e5f6
Revises: 6d4e9a1b2c73
Create Date: 2026-11-24 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa

revision = "a1b2c3d4e5f6"
down_revision = "6d4e9a1b2c73"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "users",
        sa.Column("is_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade():
    op.drop_column("users", "is_admin")