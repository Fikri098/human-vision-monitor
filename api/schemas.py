"""Pydantic schemas yang dipakai bersama oleh router API."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterPayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr = Field(..., description="email address")
    password: str = Field(..., min_length=8)


class LoginPayload(BaseModel):
    identifier: str = Field(..., description="username or email")
    password: str


class RefreshPayload(BaseModel):
    # no body needed; token supplied via cookie
    pass


class CreateSessionPayload(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None


class SessionResponse(BaseModel):
    id: int
    title: Optional[str] = None
    description: Optional[str] = None
    start_time: str
    end_time: Optional[str] = None
    owner_id: int


class ListSessionsResponse(BaseModel):
    sessions: List[SessionResponse]


class HeadPose(BaseModel):
    yaw: float
    pitch: float
    roll: float


class SubmitDetectionPayload(BaseModel):
    session_id: int
    frame_seq: int
    eye_state: str  # open | closed | squint
    head_pose: Optional[HeadPose] = None
    expression: Optional[str] = (
        None  # neutral | smile | surprised | angry | sad | fear | disgust
    )
    expression_confidence: Optional[float] = None
    eye_aspect_ratio: Optional[float] = None
    face_detected: Optional[bool] = True


class DetectionResultResponse(BaseModel):
    id: int
    session_id: int
    frame_seq: int
    eye_state: Optional[str] = None
    eye_aspect_ratio: Optional[float] = None
    expression: Optional[str] = None
    expression_confidence: Optional[float] = None
    head_pose: Optional[dict] = None
    head_pitch: Optional[float] = None
    head_yaw: Optional[float] = None
    head_roll: Optional[float] = None
    face_detected: Optional[bool] = True
    captured_at: str


class ListDetectionResultsResponse(BaseModel):
    results: List[DetectionResultResponse]


class MobileRefreshPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(..., min_length=20, max_length=4096)


class MobileDetectionFrame(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    frame_seq: int = Field(..., ge=0)
    eye_state: str = Field(..., pattern="^(open|closed|squint)$")
    face_detected: bool = True
    head_pose: HeadPose | None = None
    expression: str | None = Field(None, max_length=32)
    expression_confidence: float | None = Field(None, ge=0, le=1)
    eye_aspect_ratio: float | None = Field(None, ge=0, le=10)
    captured_at: str | None = Field(None, max_length=40)


class MobileDetectionBatchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: int = Field(..., gt=0)
    frames: list[MobileDetectionFrame] = Field(..., min_length=1, max_length=500)


class AdminUserResponse(BaseModel):
    id: int
    username: str
    email: str
    is_active: bool
    is_admin: bool
    created_at: Optional[str] = None


class CreateAdminUserPayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    password: str = Field(..., min_length=8)
    is_admin: Optional[bool] = False


class UpdateAdminUserPayload(BaseModel):
    is_active: Optional[bool] = None
    is_admin: Optional[bool] = None
    password: Optional[str] = Field(None, min_length=8)


__all__ = [
    "RegisterPayload",
    "LoginPayload",
    "RefreshPayload",
    "CreateSessionPayload",
    "SessionResponse",
    "ListSessionsResponse",
    "HeadPose",
    "SubmitDetectionPayload",
    "DetectionResultResponse",
    "ListDetectionResultsResponse",
    "MobileRefreshPayload",
    "MobileDetectionFrame",
    "MobileDetectionBatchPayload",
    "AdminUserResponse",
    "CreateAdminUserPayload",
    "UpdateAdminUserPayload",
]
