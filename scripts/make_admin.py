"""Promosikan user menjadi admin.

Usage:
    python scripts/make_admin.py <username>
"""
import os
import sys
from pathlib import Path

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))

from app.db.database import get_db, engine, Base
from app.db.models import User

Base.metadata.create_all(bind=engine)


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/make_admin.py <username>")
        raise SystemExit(1)
    username = sys.argv[1]
    db = next(get_db())
    user = db.query(User).filter(User.username == username).first()
    if not user:
        print(f"User '{username}' tidak ditemukan.")
        raise SystemExit(1)
    user.is_admin = True
    db.commit()
    print(f"User '{username}' sekarang admin.")


if __name__ == "__main__":
    main()