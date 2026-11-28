"""Autentikasi Bearer khusus klien Android.

Endpoint ini sengaja terpisah dari endpoint cookie web agar model keamanan
web tidak berubah. Token mobile memakai klaim ``client=hvm-mobile`` dan
``type=access|refresh``.
"""

from __future__ import annotations

import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import RevokedToken, User

from ..core import (
    MOBILE_CLIENT,
    buat_pasangan_token,
    catat_pencabutan,
    check_password,
    check_rate_limit,
    get_client_ip,
    verify_refresh_token,
)
from ..schemas import LoginPayload, MobileRefreshPayload

router = APIRouter()


def _user_aktif(db: OrmSession, username: str) -> User:
    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or deactivated")
    return user


def _user_dari_identifier(db: OrmSession, identifier: str, password: str) -> User:
    ident = identifier.lower()
    user = (
        db.query(User).filter((User.username == ident) | (User.email == ident)).first()
    )
    if not user or not check_password(password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    if not user.is_active:
        raise HTTPException(status_code=401, detail="Account is deactivated")
    return user


@router.post("/api/v1/auth/mobile/login", response_model=dict)
def mobile_login(
    payload: LoginPayload,
    request: Request,
    db: OrmSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"mobile_login:{client_ip}"):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 5 requests per 15 minutes.",
        )

    user = _user_dari_identifier(db, payload.identifier, payload.password)
    return {
        "status": "ok",
        "username": user.username,
        "is_admin": bool(user.is_admin),
        **buat_pasangan_token(user.username, client=MOBILE_CLIENT),
    }


@router.post("/api/v1/auth/mobile/refresh", response_model=dict)
def mobile_refresh(
    payload: MobileRefreshPayload,
    request: Request,
    db: OrmSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"mobile_refresh:{client_ip}"):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 5 requests per 15 minutes.",
        )

    token = payload.refresh_token.strip()
    claims = verify_refresh_token(token, expected_client=MOBILE_CLIENT)
    username: str = claims["sub"]
    jti = claims.get("jti") or token

    sudah_dicabut = db.query(RevokedToken).filter(RevokedToken.token_jti == jti).first()
    if sudah_dicabut:
        raise HTTPException(
            status_code=401, detail="Refresh token revoked (possible reuse)"
        )

    user = _user_aktif(db, username)
    exp = datetime.datetime.fromtimestamp(claims["exp"], tz=datetime.UTC)
    try:
        catat_pencabutan(db, jti, exp)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=401, detail="Refresh token revoked (possible reuse)"
        )

    return {
        "status": "refreshed",
        "username": user.username,
        **buat_pasangan_token(user.username, client=MOBILE_CLIENT),
    }


@router.post("/api/v1/auth/mobile/logout", response_model=dict)
def mobile_logout(
    payload: MobileRefreshPayload,
    request: Request,
    db: OrmSession = Depends(get_db),
):
    username = getattr(request.state, "user", None)
    if not username:
        raise HTTPException(status_code=401, detail="Authentication required")

    token = payload.refresh_token.strip()
    claims = verify_refresh_token(token, expected_client=MOBILE_CLIENT)
    if claims["sub"] != username:
        raise HTTPException(
            status_code=403, detail="Refresh token does not belong to current user"
        )

    jti = claims.get("jti") or token
    exp = datetime.datetime.fromtimestamp(claims["exp"], tz=datetime.UTC)
    try:
        catat_pencabutan(db, jti, exp)
    except IntegrityError:
        # Logout memang idempotent: token yang sudah dicabut tidak perlu error.
        db.rollback()

    return {"status": "ok"}


__all__ = ["mobile_login", "mobile_logout", "mobile_refresh", "router"]
