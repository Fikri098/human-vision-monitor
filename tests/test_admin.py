"""Pengujian endpoint manajemen pengguna admin."""

import os  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

AKAR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AKAR))
os.environ["SECRET_KEY"] = "super-secret-development-key-32bytes-min"

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from starlette.requests import Request  # noqa: E402
from fastapi import HTTPException  # noqa: E402

from app.db.models import Base, User  # noqa: E402
from api.main import register  # noqa: E402
from api.routers.admin import (  # noqa: E402
    list_users,
    create_user,
    update_user,
    delete_user,
)
from api.schemas import (  # noqa: E402
    RegisterPayload,
    CreateAdminUserPayload,
    UpdateAdminUserPayload,
)

engine = create_engine("sqlite:///:memory:")
Base.metadata.create_all(bind=engine)
SessionMaker = sessionmaker(bind=engine)


def mkreq(user=None, ip="127.0.0.1"):
    scope = {"type": "http", "client": (ip, 12345), "headers": [], "method": "GET"}
    r = Request(scope)
    r.state.user = user
    return r


def main():
    db = SessionMaker()
    # Register admin & normal user
    req = mkreq(ip="10.0.0.1")
    from starlette.responses import Response

    res = Response()
    register(
        RegisterPayload(username="admin1", email="a@x.com", password="password123"),
        req,
        res,
        db,
    )
    register(
        RegisterPayload(username="user1", email="u@x.com", password="password123"),
        mkreq(ip="10.0.0.2"),
        res,
        db,
    )
    # Promote admin1
    u = db.query(User).filter(User.username == "admin1").first()
    u.is_admin = True
    db.commit()

    # Admin can list
    users = list_users(mkreq(user="admin1"), db)
    assert len(users) == 2, users
    print("OK list_users")

    # Non-admin forbidden
    try:
        list_users(mkreq(user="user1"), db)
        raise AssertionError("should be 403")
    except HTTPException as e:
        assert e.status_code == 403
    print("OK non-admin 403")

    # Create user
    created = create_user(
        mkreq(user="admin1"),
        CreateAdminUserPayload(
            username="newu", email="n@x.com", password="password123"
        ),
        db,
    )
    assert created.username == "newu"
    print("OK create_user")

    # Update (deactivate)
    updated = update_user(
        created.id, mkreq(user="admin1"), UpdateAdminUserPayload(is_active=False), db
    )
    assert updated.is_active is False
    print("OK update_user")

    # Delete
    r = delete_user(created.id, mkreq(user="admin1"), db)
    assert "deleted" in r["detail"]
    print("OK delete_user")

    # Prevent self-delete
    admin = db.query(User).filter(User.username == "admin1").first()
    try:
        delete_user(admin.id, mkreq(user="admin1", ip="10.0.0.99"), db)
        raise AssertionError("should fail self-delete")
    except HTTPException as e:
        assert e.status_code == 400
    print("OK self-delete blocked")

    print("\nAll admin tests passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
