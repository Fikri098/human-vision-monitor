"""Endpoint profil pengguna."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db

from ..core import get_user_db

router = APIRouter()


@router.get("/api/v1/users/me")
def read_current_user(request: Request, db: OrmSession = Depends(get_db)):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user_obj = get_user_db(user, db)
    return {
        "username": user_obj.username,
        "email": user_obj.email,
        "is_active": user_obj.is_active,
        "is_admin": bool(user_obj.is_admin),
        "created_at": user_obj.created_at.isoformat() if user_obj.created_at else None,
    }


@router.get("/api/v1/auth/me")
def api_v1_auth_me(request: Request, db: OrmSession = Depends(get_db)):
    return read_current_user(request, db)


@router.get("/api/v1/auth/status")
def auth_status(request: Request, db: OrmSession = Depends(get_db)):
    username = getattr(request.state, "user", None)
    if not username:
        return {"authenticated": False}
    user = get_user_db(username, db)
    return {
        "authenticated": True,
        "username": user.username,
        "is_admin": bool(user.is_admin),
    }


__all__ = ["router", "read_current_user", "api_v1_auth_me", "auth_status"]
