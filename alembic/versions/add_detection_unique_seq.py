"""add unique detection sequence and restrict session ownership cascade

Revision ID: b7d2e5a41c93
Revises: c91484631827
Create Date: 2026-09-30 10:15:00.000000

Dua perubahan yang diminta blueprint:

1. ``uq_detection_session_seq``: satu frame hanya boleh tercatat sekali per
   sesi. Ini menutup celah duplikasi ketika klien mengirim ulang frame yang
   sama setelah reconnect.

2. ``sessions.owner_id`` berubah dari ON DELETE CASCADE menjadi ON DELETE
   RESTRICT. Safeguard: menghapus user tidak boleh diam-diam menghapus
   riwayat monitoring miliknya. Profile deletion harus eksplisit.
"""

from alembic import op
import sqlalchemy as sa

revision = "b7d2e5a41c93"
down_revision = "c91484631827"
branch_labels = None
depends_on = None


def upgrade():
    # existing dev database mungkin sudah berisi baris duplikat dari frame
    # yang terkirim ulang; batasan unik tidak bisa dibuat sampai bersih.
    op.execute("""
        DELETE FROM detection_results
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM detection_results
            GROUP BY session_id, frame_seq
        )
        """)

    if op.get_bind().dialect.name != "sqlite":
        with op.batch_alter_table("detection_results") as batch:
            batch.create_unique_constraint(
                "uq_detection_session_seq", ["session_id", "frame_seq"]
            )
        op.drop_constraint(
            "fk_sessions_owner_id_users", "sessions", type_="foreignkey"
        )
        op.create_foreign_key(
            "fk_sessions_owner_id_users",
            "sessions",
            "users",
            ["owner_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        return

    with op.batch_alter_table("detection_results") as batch:
        batch.create_unique_constraint(
            "uq_detection_session_seq", ["session_id", "frame_seq"]
        )

    # SQLite tidak mendukung ALTER untuk foreign key, dan tidak menyimpan
    # nama constraint FK sehingga drop_constraint tidak bisa mencocokkan.
    # Pola resmi Alembic: batalkan refleksi dan berikan definisi target
    # lewat copy_from, lalu paksa rekonstruksi tabel.
    # Rekonstruksi manual: batch_alter_table pada SQLite tidak mempertahankan
    # PRIMARY KEY saat recreate, sehingga id kehilangan autoincrement. Bangun
    # tabel baru secara eksplisit agar id tetap INTEGER PRIMARY KEY.
    op.execute("PRAGMA foreign_keys=OFF")
    op.execute("""
        CREATE TABLE sessions_new (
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
    op.execute("INSERT INTO sessions_new (id, title, description, start_time, end_time, owner_id) SELECT id, title, description, start_time, end_time, owner_id FROM sessions")
    op.execute("DROP TABLE sessions")
    op.execute("ALTER TABLE sessions_new RENAME TO sessions")
    op.execute("PRAGMA foreign_keys=ON")


def downgrade():
    if op.get_bind().dialect.name != "sqlite":
        op.drop_constraint(
            "uq_detection_session_seq", "detection_results", type_="unique"
        )
        op.drop_constraint(
            "fk_sessions_owner_id_users", "sessions", type_="foreignkey"
        )
        op.create_foreign_key(
            "fk_sessions_owner_id_users",
            "sessions",
            "users",
            ["owner_id"],
            ["id"],
            ondelete="CASCADE",
        )
        return

    op.execute("PRAGMA foreign_keys=OFF")
    op.execute("""
        CREATE TABLE sessions_new (
            id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
            title VARCHAR(200),
            description TEXT,
            start_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            end_time DATETIME,
            owner_id INTEGER NOT NULL,
            CONSTRAINT fk_sessions_owner_id_users FOREIGN KEY(owner_id)
                REFERENCES users (id) ON DELETE CASCADE
        )
    """)
    op.execute("INSERT INTO sessions_new (id, title, description, start_time, end_time, owner_id) SELECT id, title, description, start_time, end_time, owner_id FROM sessions")
    op.execute("DROP TABLE sessions")
    op.execute("ALTER TABLE sessions_new RENAME TO sessions")
    op.execute("PRAGMA foreign_keys=ON")

    with op.batch_alter_table("detection_results") as batch:
        batch.drop_constraint("uq_detection_session_seq", type_="unique")
