"""merge drowsiness and sessions-pk heads into a single head

Revision ID: m9n0o1p2q3r4
Revises: 7x8y9z0a1b2c, c3d4e5f6a7b8
Create Date: 2026-11-25 18:00:00.000000

Two migrations branched from ``b2c3d4e5f6a7``:

1. ``7x8y9z0a1b2c`` — creates the ``drowsiness_events`` table (Fase 2).
2. ``c3d4e5f6a7b8`` — repairs ``sessions.id`` primary key / autoincrement.

Both are additive and independent, so this merge simply unifies the two
heads into one, allowing ``alembic upgrade head`` (used throughout the test
suite and CI) to resolve to a single target revision without ambiguity.
"""

from alembic import op

revision = "m9n0o1p2q3r4"
down_revision = ("7x8y9z0a1b2c", "c3d4e5f6a7b8")
branch_labels = None
depends_on = None


def upgrade():
    # Tidak ada perubahan skema — hanya menggabungkan dua cabang migrasi.
    pass


def downgrade():
    # Mengembalikan kondisi dua head terpisah (tidak ada perubahan skema).
    pass
