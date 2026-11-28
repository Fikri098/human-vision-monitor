"""repair sessions.id primary key / autoincrement

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-11-25 00:00:00.000000

Beberapa database lama memiliki tabel sessions tanpa PRIMARY KEY pada kolom
id (akibat batch_alter_table yang tidak mempertahankan PK). Migrasi ini
merekonstruksi tabel sessions agar id kembali menjadi INTEGER PRIMARY KEY
AUTOINCREMENT, tanpa kehilangan data.
"""

from alembic import op

revision = "c3d4e5f6a7b8"
down_revision = "b2c3d4e5f6a7"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != "sqlite":
        # initial_migration sudah membuat sessions.id sebagai PRIMARY KEY
        # berupa SERIAL pada PostgreSQL; tidak ada yang perlu direkonstruksi.
        return

    op.execute("PRAGMA foreign_keys=OFF")
    op.execute("""
        CREATE TABLE IF NOT EXISTS sessions_new (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            title VARCHAR(200),
            description TEXT,
            start_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            end_time DATETIME,
            owner_id INTEGER NOT NULL,
            CONSTRAINT fk_sessions_owner_id_users FOREIGN KEY(owner_id)
                REFERENCES users (id) ON DELETE RESTRICT
        )
    """)
    op.execute(
        "INSERT INTO sessions_new (id, title, description, start_time, end_time, owner_id) "
        "SELECT id, title, description, start_time, end_time, owner_id FROM sessions"
    )
    op.execute("DROP TABLE sessions")
    op.execute("ALTER TABLE sessions_new RENAME TO sessions")
    op.execute("CREATE INDEX IF NOT EXISTS idx_sessions_start_time ON sessions (start_time)")
    op.execute("PRAGMA foreign_keys=ON")


def downgrade():
    pass