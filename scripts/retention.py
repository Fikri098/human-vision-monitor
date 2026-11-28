import os
import sqlite3
from urllib.parse import urlparse

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_SIZE_BYTES = 500 * 1024 * 1024  # 500 MB


def _resolve_db_path() -> str:
    db_url = os.getenv("DATABASE_URL", "")
    if db_url.startswith("sqlite:///"):
        # e.g. sqlite:////app/data/hvm.db or sqlite:///hvm.db
        path = db_url.replace("sqlite:///", "")
        if not os.path.isabs(path):
            path = os.path.join(_PROJECT_ROOT, path)
        return path
    return os.path.join(_PROJECT_ROOT, "hvm.db")


def _db_size_bytes(db_path: str) -> int:
    """Return the actual file size of the SQLite database."""
    if not os.path.exists(db_path):
        return 0
    return os.path.getsize(db_path)


def _purge_old_records(keep_days: int = 30) -> int:
    """
    Delete detection_results and monitoring_logs older than keep_days
    until the database file size is below MAX_SIZE_BYTES.
    Performs VACUUM on SQLite to genuinely reclaim disk space.
    Returns the number of deleted rows.
    """
    db_path = _resolve_db_path()
    if not os.path.exists(db_path):
        return 0

    total_deleted = 0

    while True:
        db_size = _db_size_bytes(db_path)
        if db_size <= MAX_SIZE_BYTES:
            break

        # Connect and delete oldest records
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()

        cur.execute(
            """
            DELETE FROM monitoring_logs
            WHERE timestamp < datetime('now', ? || ' days')
            """,
            (f"-{keep_days}",),
        )
        deleted_mon = cur.rowcount

        cur.execute(
            """
            DELETE FROM detection_results
            WHERE captured_at < datetime('now', ? || ' days')
            """,
            (f"-{keep_days}",),
        )
        deleted_det = cur.rowcount

        total_deleted += deleted_mon + deleted_det
        conn.commit()

        # VACUUM to reclaim disk space in SQLite file
        if (deleted_mon + deleted_det) > 0:
            cur.execute("VACUUM")
            conn.commit()

        conn.close()

        if (deleted_mon + deleted_det) == 0:
            # Nothing left to delete under keep_days constraint
            break

    return total_deleted


def run_retention(keep_days: int = 30) -> dict:
    """Run the retention policy and return a summary."""
    db_path = _resolve_db_path()
    deleted = _purge_old_records(keep_days=keep_days)
    new_size = _db_size_bytes(db_path)
    return {
        "deleted_rows": deleted,
        "db_size_bytes": new_size,
        "db_size_mb": round(new_size / (1024 * 1024), 2),
        "max_allowed_mb": 500,
        "kept_days": keep_days,
    }
