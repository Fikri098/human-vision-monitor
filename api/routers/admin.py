"""Endpoint manajemen pengguna (admin only)."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import AdminAuditLog, User

from ..core import check_rate_limit, get_client_ip, get_user_db, hash_password
from ..schemas import (
    AdminUserResponse,
    CreateAdminUserPayload,
    UpdateAdminUserPayload,
)

router = APIRouter()


def _require_admin(request: Request, db: OrmSession) -> User:
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    db_user = get_user_db(user, db)
    if not getattr(db_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin privileges required")
    return db_user


def _audit(db, admin, action, target_type=None, target_id=None, details=None, ip=None):
    db.add(
        AdminAuditLog(
            admin_username=admin.username,
            action=action,
            target_type=target_type,
            target_id=target_id,
            details=details,
            ip_address=ip,
        )
    )
    db.commit()


def _to_response(u: User) -> AdminUserResponse:
    return AdminUserResponse(
        id=u.id,
        username=u.username,
        email=u.email,
        is_active=bool(u.is_active),
        is_admin=bool(getattr(u, "is_admin", False)),
        created_at=u.created_at.isoformat() if u.created_at else None,
    )


@router.get("/api/v1/admin/users", response_model=List[AdminUserResponse])
def list_users(request: Request, db: OrmSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"admin:{client_ip}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    _require_admin(request, db)
    users = db.query(User).order_by(User.id).all()
    return [_to_response(u) for u in users]


@router.post("/api/v1/admin/users", response_model=AdminUserResponse, status_code=201)
def create_user(
    request: Request,
    payload: CreateAdminUserPayload,
    db: OrmSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"admin:{client_ip}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    admin = _require_admin(request, db)
    norm_username = payload.username.lower().strip()
    norm_email = payload.email.lower().strip()
    if db.query(User).filter(User.username == norm_username).first():
        raise HTTPException(status_code=409, detail="Username already exists")
    if db.query(User).filter(User.email == norm_email).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    user = User(
        username=norm_username,
        email=norm_email,
        hashed_password=hash_password(payload.password),
        is_active=True,
        is_admin=bool(payload.is_admin),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _audit(
        db,
        admin=admin,
        action="create_user",
        target_type="user",
        target_id=user.id,
        details={"username": user.username, "is_admin": user.is_admin},
        ip=client_ip,
    )
    return _to_response(user)


@router.put("/api/v1/admin/users/{user_id}", response_model=AdminUserResponse)
def update_user(
    user_id: int,
    request: Request,
    payload: UpdateAdminUserPayload,
    db: OrmSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"admin:{client_ip}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    admin = _require_admin(request, db)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    # Prevent removing admin from self
    if user.id == admin.id and payload.is_admin is False:
        raise HTTPException(status_code=400, detail="Cannot revoke own admin role")
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_admin is not None:
        user.is_admin = payload.is_admin
    if payload.password:
        user.hashed_password = hash_password(payload.password)
    db.commit()
    db.refresh(user)
    _audit(
        db,
        admin=admin,
        action="update_user",
        target_type="user",
        target_id=user.id,
        details={"is_active": user.is_active, "is_admin": user.is_admin},
        ip=client_ip,
    )
    return _to_response(user)


@router.delete("/api/v1/admin/users/{user_id}")
def delete_user(user_id: int, request: Request, db: OrmSession = Depends(get_db)):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"admin:{client_ip}"):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    admin = _require_admin(request, db)
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(status_code=400, detail="Cannot delete own account")
    # Soft-delete: mark as inactive instead of hard-delete to avoid FK IntegrityError
    # when user has existing sessions with RESTRICT foreign key.
    user.is_active = False
    db.commit()
    _audit(
        db,
        admin=admin,
        action="delete_user",
        target_type="user",
        target_id=user_id,
        details={"username": user.username},
        ip=client_ip,
    )
    return {"detail": f"User {user.id} deactivated"}


__all__ = ["router", "list_users", "create_user", "update_user", "delete_user"]
