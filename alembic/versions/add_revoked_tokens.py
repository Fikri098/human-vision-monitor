"""add revoked_tokens table for DB-backed token revocation

Revision ID: f3c8a1d29e47
Revises: e4a7192bf5d1
Create Date: 2026-11-14 14:00:00.000000
"""

from alembic import op
import sqlalchemy as sa

revision = "f3c8a1d29e47"
down_revision = "e4a7192bf5d1"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "revoked_tokens",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("token_jti", sa.String(), nullable=False, unique=True),
        sa.Column("revoked_at", sa.DateTime(), server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_revoked_tokens_token_jti", "revoked_tokens", ["token_jti"])


def downgrade():
    op.drop_index("ix_revoked_tokens_token_jti", table_name="revoked_tokens")
    op.drop_table("revoked_tokens")
