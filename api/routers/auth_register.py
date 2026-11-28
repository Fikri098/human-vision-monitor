"""Endpoint registrasi pengguna."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from app.db.models import User

from ..core import (
    COOKIE_SECURE,
    check_rate_limit,
    get_client_ip,
    hash_password,
)
from ..schemas import RegisterPayload

router = APIRouter()


@router.post("/api/v1/auth/register", response_model=dict, status_code=201)
def register(
    payload: RegisterPayload,
    request: Request,
    response: Response,
    db: OrmSession = Depends(get_db),
):
    client_ip = get_client_ip(request)
    if not check_rate_limit(f"register:{client_ip}"):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded. Max 5 requests per 15 minutes.",
        )

    username = payload.username.lower()
    email = payload.email.lower()

    existing_user = (
        db.query(User)
        .filter((User.username == username) | (User.email == email))
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=409, detail="Username or email already registered"
        )

    hashed = hash_password(payload.password)
    new_user = User(username=username, email=email, hashed_password=hashed)
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    csrf_token = secrets.token_urlsafe(32)
    resp = JSONResponse(
        content={"status": "created", "username": username},
        status_code=201,
    )
    resp.set_cookie(
        key="hvm_csrf_token",
        value=csrf_token,
        httponly=False,
        secure=COOKIE_SECURE,
        samesite="lax",
        path="/",
    )
    return resp


__all__ = ["router", "register"]
