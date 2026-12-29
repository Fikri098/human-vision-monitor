"""Endpoint pengaturan sistem (BAB VI 6.3)."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.database import get_db
from ..core import get_user_db
from app.db.models import SystemSetting

router = APIRouter()

DEFAULT_SYSTEM_SETTINGS = {
    "ear_threshold": "0.20",
    "yaw_threshold": "15.0",
    "pitch_threshold_up": "15.0",
    "pitch_threshold_down": "10.0",
    "session_timeout_minutes": "30",
    "save_interval_ms": "33",
    "perclos_threshold": "0.35",
    "minimal_tertutup_ms": "1500",
    "cooldown_peringatan_ms": "5000",
}


@router.get("/api/v1/settings")
def get_settings(request: Request, db: OrmSession = Depends(get_db)):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    settings_rows = db.query(SystemSetting).all()
    result = dict(DEFAULT_SYSTEM_SETTINGS)
    for row in settings_rows:
        result[row.setting_key] = row.setting_value
    return {"status": "ok", "settings": result}


@router.put("/api/v1/settings")
def update_settings(
    request: Request, payload: Dict[str, Any], db: OrmSession = Depends(get_db)
):
    user = getattr(request.state, "user", None)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")

    db_user = get_user_db(user, db)
    if not getattr(db_user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin privileges required")

    valid_keys = {k.lower() for k in DEFAULT_SYSTEM_SETTINGS.keys()}
    for key, val in payload.items():
        key_lower = key.lower()
        if key_lower not in valid_keys:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid setting key: {key}. Valid keys: {list(DEFAULT_SYSTEM_SETTINGS.keys())}",
            )
        row = db.query(SystemSetting).filter(SystemSetting.setting_key == key).first()
        val_str = str(val)
        if row:
            row.setting_value = val_str
        else:
            db.add(SystemSetting(setting_key=key, setting_value=val_str))
    db.commit()
    return get_settings(request, db)


__all__ = ["router", "DEFAULT_SYSTEM_SETTINGS", "get_settings", "update_settings"]
