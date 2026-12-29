"""Endpoint login, refresh token, dan logout."""

from __future__ import annotations

import datetime
import secrets
import uuid

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import RevokedToken, User

from ..core import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    COOKIE_SECURE,
    MOBILE_CLIENT,
    REFRESH_TOKEN_EXPIRE_MINUTES,
    SECRET_KEY,
    catat_pencabutan,
    check_password,
    check_rate_limit,
    get_client_ip,
    jti_dari_token,
)
from ..schemas import LoginPayload

router = APIRouter()


@router.post("/api/v1/auth/login", response_model=dict)
def login(
    payload: LoginPayload,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"login:{client_ip}"):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 5 requests per 15 minutes.",
        )

    identifier = payload.identifier.lower()

    user = (
        db.query(User)
        .filter((User.username == identifier) | (User.email == identifier))
        .first()
    )

    if not user or not check_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if not user.is_active:
        raise HTTPException(status_code=401, detail="Account is deactivated")

    access_token_expires = datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = jwt.encode(
        {
            "sub": user.username,
            "type": "access",
            "jti": str(uuid.uuid4()),
            "exp": datetime.datetime.now(datetime.timezone.utc) + access_token_expires,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    refresh_token_expires = datetime.timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES)
    refresh_token = jwt.encode(
        {
            "sub": user.username,
            "type": "refresh",
            "jti": str(uuid.uuid4()),
            "exp": datetime.datetime.now(datetime.timezone.utc) + refresh_token_expires,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    resp = JSONResponse(content={"status": "ok", "username": user.username})

    resp.set_cookie(
        key="hvm_access_token",
        value=access_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    resp.set_cookie(
        key="hvm_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
        max_age=REFRESH_TOKEN_EXPIRE_MINUTES * 60,
    )

    csrf_token = secrets.token_urlsafe(64)
    resp.set_cookie(
        key="hvm_csrf_token",
        value=csrf_token,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    return resp


@router.post("/api/v1/auth/refresh", response_model=dict)
def refresh(request: Request, response: Response, db: OrmSession = Depends(get_db)):
    refresh_token = request.cookies.get("hvm_refresh_token")
    if not refresh_token:
        raise HTTPException(status_code=401, detail="Missing refresh token")

    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        token_client = payload.get("client")
        if payload.get("type") != "refresh":
            raise HTTPException(status_code=401, detail="Invalid token type")
        # Token web tidak memakai klaim `client`; token mobile memakai
        # MOBILE_CLIENT. Tolak token mobile yang dicoba di endpoint web.
        if token_client == MOBILE_CLIENT:
            raise HTTPException(status_code=401, detail="Token client mismatch")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    jti = payload.get("jti")
    if jti:
        db_revoked = (
            db.query(RevokedToken).filter(RevokedToken.token_jti == jti).first()
        )
        if db_revoked:
            raise HTTPException(
                status_code=401, detail="Refresh token revoked (possible reuse)"
            )
    else:
        jti = refresh_token
        db_revoked = (
            db.query(RevokedToken).filter(RevokedToken.token_jti == jti).first()
        )
        if db_revoked:
            raise HTTPException(
                status_code=401, detail="Refresh token revoked (possible reuse)"
            )

    # Cabut access token lama agar tidak bisa dipakai lagi setelah rotasi.
    old_access = request.cookies.get("hvm_access_token")
    if old_access:
        try:
            old_jti, old_exp = jti_dari_token(old_access)
            catat_pencabutan(db, old_jti, old_exp)
        except IntegrityError:
            # Sudah tercatat dicabut; bukan masalah.
            db.rollback()
        except Exception:
            db.rollback()

    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or deactivated")

    exp_time = datetime.datetime.fromtimestamp(
        payload.get("exp", 0), tz=datetime.timezone.utc
    )
    try:
        catat_pencabutan(db, jti, exp_time)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=401, detail="Refresh token revoked (possible reuse)"
        )

    access_token_expires = datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    new_access = jwt.encode(
        {
            "sub": username,
            "type": "access",
            "jti": str(uuid.uuid4()),
            "exp": datetime.datetime.now(datetime.timezone.utc) + access_token_expires,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    new_refresh_expires = datetime.timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES)
    new_refresh = jwt.encode(
        {
            "sub": username,
            "type": "refresh",
            "jti": str(uuid.uuid4()),
            "exp": datetime.datetime.now(datetime.timezone.utc) + new_refresh_expires,
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )

    new_csrf = secrets.token_urlsafe(64)
    resp = JSONResponse(content={"status": "refreshed", "username": username})
    resp.set_cookie(
        key="hvm_access_token",
        value=new_access,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    resp.set_cookie(
        key="hvm_refresh_token",
        value=new_refresh,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
        max_age=REFRESH_TOKEN_EXPIRE_MINUTES * 60,
    )
    resp.set_cookie(
        key="hvm_csrf_token",
        value=new_csrf,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )

    return resp


@router.post("/api/v1/auth/logout", response_model=dict)
def logout(request: Request, response: Response, db: OrmSession = Depends(get_db)):
    # Revoke refresh token JTI
    refresh_token = request.cookies.get("hvm_refresh_token")
    if refresh_token:
        try:
            jti_refresh, exp_refresh = jti_dari_token(refresh_token)
            catat_pencabutan(db, jti_refresh, exp_refresh)
        except Exception:
            db.rollback()

    # Revoke access token JTI if present
    access_token = request.cookies.get("hvm_access_token")
    if access_token:
        try:
            jti_access, exp_access = jti_dari_token(access_token)
            catat_pencabutan(db, jti_access, exp_access)
        except Exception:
            db.rollback()

    resp = JSONResponse(content={"status": "ok"})
    resp.delete_cookie("hvm_access_token", path="/")
    resp.delete_cookie("hvm_refresh_token", path="/")
    resp.delete_cookie("hvm_csrf_token", path="/")
    return resp


__all__ = ["router", "login", "refresh", "logout"]
