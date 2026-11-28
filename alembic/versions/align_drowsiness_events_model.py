"""selaraskan drowsiness_events dengan model ORM

Revision ID: p1q2r3s4t5u6
Revises: m9n0o1p2q3r4
Create Date: 2026-11-29 07:00:00.000000

Migrasi ``7x8y9z0a1b2c`` membuat tabel tanpa ``ear``, ``yaw``, dan ``pitch``,
serta ``started_at NOT NULL`` tanpa ``server_default``. Model
``app.db.models.DrowsinessEvent`` memakai ketiga kolom tersebut dan
``server_default=func.now()``, sehingga endpoint event mengembalikan 500 pada
database yang dibuat hanya lewat migrasi. Revision ini menambahkan kolom yang
hilang dan memberi default pada sisi server.
"""

from alembic import op
import sqlalchemy as sa

revision = "p1q2r3s4t5u6"
down_revision = "m9n0o1p2q3r4"
branch_labels = None
depends_on = None


def upgrade():
    # batch_alter_table dipakai supaya perubahan juga bekerja di SQLite,
    # yang tidak mendukung ALTER COLUMN secara langsung.
    with op.batch_alter_table("drowsiness_events") as batch_op:
        batch_op.add_column(sa.Column("ear", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("yaw", sa.Float(), nullable=True))
        batch_op.add_column(sa.Column("pitch", sa.Float(), nullable=True))
        batch_op.alter_column(
            "started_at",
            existing_type=sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        )


def downgrade():
    with op.batch_alter_table("drowsiness_events") as batch_op:
        batch_op.alter_column(
            "started_at",
            existing_type=sa.DateTime(),
            nullable=False,
            server_default=None,
        )
        batch_op.drop_column("pitch")
        batch_op.drop_column("yaw")
        batch_op.drop_column("ear")
