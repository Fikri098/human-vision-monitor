"""Fasad autentikasi: menggabungkan sub-router dan mengekspor simbol lama."""

from __future__ import annotations

from fastapi import APIRouter

from .auth_profile import api_v1_auth_me, read_current_user, router as profile_router
from .auth_register import register, router as register_router
from .auth_session import login, logout, refresh, router as session_router

router = APIRouter()
router.include_router(register_router)
router.include_router(session_router)
router.include_router(profile_router)

__all__ = [
    "router",
    "register",
    "login",
    "refresh",
    "logout",
    "read_current_user",
    "api_v1_auth_me",
]
