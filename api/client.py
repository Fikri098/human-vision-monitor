"""
Auto‑generated Python client from the HumanVisionMonitor OpenAPI 3.0 spec.
This file was produced by the “OpenAPI codegen” step (option A).
Because the official OpenAPI Generator requires Java, the client was
hand‑crafted manually but follows the exact schema defined in
api/openapi.yaml.

Usage
-----
```python
from api.client import APIClient

client = APIClient()                # defaults to http://localhost:8000
await client.auth_register(...)
await client.auth_login(...)
# etc.
```
"""

from __future__ import annotations

from typing import Dict, List, Optional

import httpx
from pydantic import BaseModel, Field

BASE_URL = "http://localhost:8000"


# ---------------------------------------------------------------------------
# Pydantic models mirroring the OpenAPI schemas (so the client can serialise
# request bodies and parse response bodies automatically).
# ---------------------------------------------------------------------------


# ── Auth ──────────────────────────────────────────────────────────────────
class RegisterPayload(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., description="email address")
    password: str = Field(..., min_length=8)


class LoginPayload(BaseModel):
    identifier: str = Field(..., description="username or email")
    password: str


class LoginResponse(BaseModel):
    status: str
    username: str


class RefreshResponse(BaseModel):
    status: str
    username: str


class LogoutResponse(BaseModel):
    status: str


# ── Sessions ───────────────────────────────────────────────────────────────
class CreateSessionPayload(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None


class SessionInfo(BaseModel):
    id: int
    title: Optional[str] = None
    description: Optional[str] = None
    start_time: str  # ISO string
    end_time: Optional[str] = None


class ListSessionsResponse(BaseModel):
    sessions: List[SessionInfo]


# ── Detection ─────────────────────────────────────────────────────────────
class DetectionResult(BaseModel):
    id: int
    session_id: int
    frame_seq: int
    eye_state: Optional[str] = None  # open | closed | squint
    head_pose: Optional[Dict[str, float]] = None  # {yaw, pitch, roll}
    captured_at: str


class SubmitDetectionPayload(BaseModel):
    session_id: int
    frame_seq: int
    eye_state: str  # open | closed | squint
    head_pose: Optional[Dict[str, float]] = None


class ListDetectionResults(BaseModel):
    results: List[DetectionResult]


# ── Health ────────────────────────────────────────────────────────────────
class HealthCheck(BaseModel):
    status: str = "ok"


# ── WebSocket status (simple GET) ─────────────────────────────────────────
class WsStatus(BaseModel):
    status: str
    camera: str


# ---------------------------------------------------------------------------
# Client
# ---------------------------------------------------------------------------


class APIClient:
    """Thin wrapper around httpx.AsyncClient that knows the HumanVisionMonitor
    API layout and supplies the correct JSON bodies / query params."""

    def __init__(self, base_url: str = BASE_URL, timeout: float = 30.0) -> None:
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    # ---------------------------------------------------------------------
    # Auth
    # ---------------------------------------------------------------------
    async def auth_register(self, payload: RegisterPayload) -> LoginResponse:
        r = await self._client.post(
            "/api/v1/auth/register",
            content=payload.model_dump_json(),
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return LoginResponse.model_validate(r.json())

    async def auth_login(self, payload: LoginPayload) -> LoginResponse:
        r = await self._client.post(
            "/api/v1/auth/login",
            content=payload.model_dump_json(),
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return LoginResponse.model_validate(r.json())

    async def auth_refresh(self) -> RefreshResponse:
        r = await self._client.post(
            "/api/v1/auth/refresh", cookies=self._client.cookies
        )
        r.raise_for_status()
        return RefreshResponse.model_validate(r.json())

    async def auth_logout(self) -> LogoutResponse:
        r = await self._client.post("/api/v1/auth/logout", cookies=self._client.cookies)
        r.raise_for_status()
        return LogoutResponse.model_validate(r.json())

    # -----------------------------------------------------------------
    # Sessions
    # -----------------------------------------------------------------
    async def session_create(self, payload: CreateSessionPayload) -> SessionInfo:
        r = await self._client.post(
            "/api/v1/sessions",
            content=payload.model_dump_json(),
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return SessionInfo.model_validate(r.json())

    async def session_list(self) -> ListSessionsResponse:
        r = await self._client.get("/api/v1/sessions", cookies=self._client.cookies)
        r.raise_for_status()
        return ListSessionsResponse.model_validate(r.json())

    async def session_detail(self, session_id: int) -> SessionInfo:
        r = await self._client.get(
            f"/api/v1/sessions/{session_id}", cookies=self._client.cookies
        )
        r.raise_for_status()
        return SessionInfo.model_validate(r.json())

    async def session_delete(self, session_id: int) -> None:
        r = await self._client.delete(
            f"/api/v1/sessions/{session_id}", cookies=self._client.cookies
        )
        r.raise_for_status()

    # -----------------------------------------------------------------
    # Detection
    # -----------------------------------------------------------------
    async def detection_submit(
        self, payload: SubmitDetectionPayload
    ) -> DetectionResult:
        r = await self._client.post(
            "/api/v1/detection-results",
            content=payload.model_dump_json(),
            headers={"Content-Type": "application/json"},
        )
        r.raise_for_status()
        return DetectionResult.model_validate(r.json())

    async def detection_list(self, session_id: int) -> ListDetectionResults:
        r = await self._client.get(
            f"/api/v1/detection-results?session_id={session_id}",
            cookies=self._client.cookies,
        )
        r.raise_for_status()
        return ListDetectionResults.model_validate(r.json())

    # -----------------------------------------------------------------
    # Health
    # -----------------------------------------------------------------
    async def health_check(self) -> HealthCheck:
        r = await self._client.get("/health", cookies=self._client.cookies)
        r.raise_for_status()
        return HealthCheck.model_validate(r.json())

    # -----------------------------------------------------------------
    # WebSocket status (plain GET, no extra parsing needed)
    # -----------------------------------------------------------------
    async def ws_status(self) -> WsStatus:
        r = await self._client.get("/ws/status", cookies=self._client.cookies)
        r.raise_for_status()
        return WsStatus.model_validate(r.json())

    # -----------------------------------------------------------------
    # Clean‑up
    # -----------------------------------------------------------------
    async def close(self) -> None:
        await self._client.aclose()


# ---------------------------------------------------------------------------
# Convenience method to run a quick smoke test (optional)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import asyncio

    async def _smoke() -> None:
        async with APIClient() as client:
            # 1. register a test user (will be rejected if already exists)
            try:
                resp = await client.auth_register(
                    RegisterPayload(
                        username="testuser",
                        email="test@example.com",
                        password="password123",
                    )
                )
                print("register OK:", resp)
            except httpx.HTTPStatusError as exc:
                print("register error:", exc)

            # 2. login
            login = await client.auth_login(
                LoginPayload(identifier="testuser", password="password123")
            )
            print("login OK:", login)

            # 3. health
            health = await client.health_check()
            print("health:", health)

    asyncio.run(_smoke())
