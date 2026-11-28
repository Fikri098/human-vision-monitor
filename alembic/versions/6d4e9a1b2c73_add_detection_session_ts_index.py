"""add composite index on detection_results(session_id, captured_at)

Revision ID: 6d4e9a1b2c73
Revises: f3c8a1d29e47
Create Date: 2026-11-19 00:00:00.000000

Endpoint detail sesi mengambil deteksi yang diurutkan per session_id dan
captured_at. Tanpa indeks komposit, query tersebut melakukan full-table scan
seiring bertambahnya frame (~30 fps per sesi).
"""

from alembic import op

revision = "6d4e9a1b2c73"
down_revision = "f3c8a1d29e47"
branch_labels = None
depends_on = None

INDEX_NAME = "idx_detection_session_ts"


def upgrade():
    op.create_index(
        INDEX_NAME,
        "detection_results",
        ["session_id", "captured_at"],
        unique=False,
    )


def downgrade():
    op.drop_index(INDEX_NAME, table_name="detection_results")
