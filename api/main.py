"""HumanVisionMonitor API entry point.

Modul ini hanya merakit aplikasi (app, middleware, exception handler,
router) dan melakukan re-export simbol untuk kompatibilitas dengan tests
dan kode lama yang mengimport langsung dari ``api.main``. Logika endpoint
tinggal di paket ``api.routers``, ``api.realtime``, dan ``api.core``.
"""

from __future__ import annotations

import asyncio
import datetime
import logging
import os
import re
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

import uvicorn
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from . import maintenance, realtime
from .alerts import kirim_alert_5xx
from .core import (  # noqa: F401  (re-export untuk kompatibilitas)
    ACCESS_TOKEN_EXPIRE_MINUTES,
    ALGORITHM,
    COOKIE_SECURE,
    MONITORING_SESSION_TIMEOUT_MINUTES,
    RATE_LIMIT_MAX_REQUESTS,
    RATE_LIMIT_WINDOW_SECONDS,
    REFRESH_TOKEN_EXPIRE_MINUTES,
    SECRET_KEY,
    TRUSTED_PROXIES,
    _as_utc,
    _is_trusted_proxy,
    check_password,
    check_rate_limit,
    validasi_konfigurasi_produksi,
    expire_session_if_needed,
    get_client_ip,
    get_user_db,
    hash_password,
    parse_bearer_header,
    rate_limit_store,
    rate_limiter,
    session_is_timed_out,
    token_is_revoked,
    verify_access_token,
)
from .rate_limit import (  # noqa: F401
    InMemoryRateLimiter,
    RedisRateLimiter,
    create_rate_limiter,
)
from .realtime import (  # noqa: F401  (re-export untuk kompatibilitas)
    FLUSH_INTERVAL_SECONDS,
    MAX_BUFFERED_BATCH,
    VALID_EYE_STATES,
    WS_PING_INTERVAL_SECONDS,
    WS_PONG_TIMEOUT_SECONDS,
    ConnectionManager,
    DetectionBuffer,
    HasilProses,
    _commit_detections,
    _periodic_flush,
    detection_buffer,
    kirim,
    manager,
    parse_head_pose,
    proses_buffered,
    proses_detection,
    verify_ws_token,
    websocket_detection,
)
from .maintenance import (  # noqa: F401
    CLEANUP_INTERVAL_SECONDS,
    RETENTION_DAYS,
    purge_expired_revoked_tokens,
    purge_old_records,
    run_cleanup,
)
from app.db.database import SessionLocal

logger = logging.getLogger("hvm.api")
from .routers import admin as admin_router
from .routers import auth as auth_router
from .routers import auth_mobile as auth_mobile_router
from .routers import detections as detection_router
from .routers import drowsiness as drowsiness_router
from .routers import mobile_monitoring as mobile_monitoring_router
from .routers import reports as report_router
from .routers import sessions as session_router
from .routers import settings as setting_router
from .routers.auth import (  # noqa: F401
    api_v1_auth_me,
    login,
    logout,
    read_current_user,
    refresh,
    register,
)
from .routers.detections import (  # noqa: F401
    list_detections,
    submit_detection,
    ws_status,
)
from .routers.reports import report_export, report_summary  # noqa: F401
from .routers.sessions import (  # noqa: F401
    api_v1_monitoring_delete,
    api_v1_monitoring_detail,
    api_v1_monitoring_history,
    api_v1_monitoring_start,
    api_v1_monitoring_status,
    api_v1_monitoring_stop,
    create_session,
    delete_session,
    list_sessions,
    session_detail,
)
from .routers.settings import (  # noqa: F401
    DEFAULT_SYSTEM_SETTINGS,
    get_settings,
    update_settings,
)
from .schemas import (  # noqa: F401
    CreateSessionPayload,
    DetectionResultResponse,
    HeadPose,
    ListDetectionResultsResponse,
    ListSessionsResponse,
    LoginPayload,
    RefreshPayload,
    RegisterPayload,
    SessionResponse,
    SubmitDetectionPayload,
)


# ---------------------------------------------------------------------------
# FastAPI app
# ---------------------------------------------------------------------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup/shutdown hook untuk flush deteksi dan cleanup berkala."""
    validasi_konfigurasi_produksi()
    tasks = [
        asyncio.create_task(realtime._periodic_flush()),
        asyncio.create_task(maintenance._periodic_cleanup()),
    ]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass


app = FastAPI(
    title="HumanVisionMonitor API",
    version="v1.0.0",
    description="API untuk sistem pemantauan vision manusia – OpenAPI-first dengan autentikasi cookie JWT",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Standardized Error Response (Blueprint Error_Handling_Resilience_Guide)
# ---------------------------------------------------------------------------
ERROR_CODE_MAP: dict[int, str] = {
    400: "BAD_REQUEST",
    401: "AUTH_001",
    403: "AUTH_003",
    404: "NOT_FOUND",
    409: "CONFLICT",
    # Kode mengikuti API Specification: VAL_001 (422) dan RATE_001 (429).
    422: "VAL_001",
    429: "RATE_001",
    500: "SERVER_ERROR",
}


def buat_respons_error(
    status_code: int,
    code: str,
    message: str,
    details: object | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    """Satu-satunya pembentuk respons error agar formatnya konsisten."""
    return JSONResponse(
        status_code=status_code,
        content={
            "status": "error",
            "code": code,
            "message": message,
            "details": details if details is not None else {},
            "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        },
        headers=headers,
    )


@app.exception_handler(HTTPException)
async def blueprint_http_exception_handler(request: Request, exc: HTTPException):
    """Format semua HTTPException sesuai standar blueprint."""
    # Gunakan kode error dari header X-Error-Code jika ada (mis. MON_003)
    error_code = None
    if hasattr(exc, "headers") and exc.headers:
        error_code = exc.headers.get("X-Error-Code")
    if not error_code:
        error_code = ERROR_CODE_MAP.get(exc.status_code, f"HTTP_{exc.status_code}")

    return buat_respons_error(
        exc.status_code,
        error_code,
        str(exc.detail),
        headers=exc.headers if exc.headers else None,
    )


@app.exception_handler(RequestValidationError)
async def blueprint_validation_exception_handler(
    request: Request, exc: RequestValidationError
):
    """Validasi Pydantic juga memakai format blueprint dengan kode VAL_001.

    Handler HTTPException tidak menangkap RequestValidationError (FastAPI
    memprosesnya terpisah), jadi tanpa handler ini respons 422 kembali ke
    bentuk ``{"detail": [...]}`` bawaan yang tidak sesuai kontrak.
    """
    details = [
        {
            "loc": list(err.get("loc", ())),
            "msg": err.get("msg", ""),
            "type": err.get("type", ""),
        }
        for err in exc.errors()
    ]
    # Angka literal menghindari StarletteDeprecationWarning pada versi terbaru.
    return buat_respons_error(
        422,
        "VAL_001",
        "Validation error",
        details=details,
    )


@app.exception_handler(Exception)
async def blueprint_generic_exception_handler(request: Request, exc: Exception):
    """Tangkap exception tak terduga, format respons, dan kirim alert opsional."""
    await kirim_alert_5xx(request, exc)
    return buat_respons_error(
        status.HTTP_500_INTERNAL_SERVER_ERROR,
        "SERVER_ERROR",
        "Internal server error",
    )


ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
vendor_dir = os.path.join(ROOT_DIR, "frontend", "vendor")
if os.path.exists(vendor_dir):
    app.mount("/vendor", StaticFiles(directory=vendor_dir), name="vendor")

# Modul vision dikompilasi ke frontend/dist oleh `npm run build:frontend`.
# Mount hanya direktori hasil build, bukan source .ts, dan dijaga dengan
# pengecekan eksistensi agar import api.main tetap aman sebelum build pertama.
frontend_dir = os.path.join(ROOT_DIR, "frontend")
if os.path.exists(frontend_dir):
    app.mount(
        "/frontend",
        StaticFiles(directory=frontend_dir),
        name="frontend",
    )


@app.get("/", include_in_schema=False)
def serve_index():
    index_file = os.path.join(ROOT_DIR, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "HumanVisionMonitor API"}


@app.get("/admin", include_in_schema=False)
def serve_admin_page():
    """Halaman manajemen pengguna (hanya UI; otorisasi ada di endpoint API)."""
    admin_file = os.path.join(ROOT_DIR, "admin.html")
    if os.path.exists(admin_file):
        return FileResponse(admin_file)
    raise HTTPException(status_code=404, detail="Not found")


@app.get("/sw.js", include_in_schema=False)
def serve_service_worker():
    sw_file = os.path.join(ROOT_DIR, "sw.js")
    if os.path.exists(sw_file):
        return FileResponse(sw_file, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="Not found")


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    return Response(
        content=(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
            '<rect width="64" height="64" rx="14" fill="#0e7490"/>'
            '<text x="32" y="43" fill="#fff" font-family="Arial,sans-serif" '
            'font-size="27" font-weight="700" text-anchor="middle">HV</text>'
            "</svg>"
        ),
        media_type="image/svg+xml",
    )


def _host_untuk_csp(request: Request) -> str | None:
    """Ambil host bersih untuk source WebSocket di CSP.

    Host berasal dari header request, jadi hanya menerima bentuk aman. Bila
    tidak valid, WebSocket source tidak ditambahkan daripada menyuntikkan
    nilai sembarangan ke header CSP.
    """
    host = (request.headers.get("host") or "").strip().lower()
    if not re.fullmatch(r"[a-z0-9.-]+(?::\d{1,5})?", host):
        return None
    return host


def _token_tercabut(jti: str | None) -> bool:
    """Cek apakah jti sudah dicabut.

    Kegagalan database (mis. tabel belum dibuat saat tes) tidak boleh membuat
    seluruh API error; pencabutan hanya dilewati dan dicatat sebagai warning.
    """
    db = SessionLocal()
    try:
        return token_is_revoked(db, jti)
    except SQLAlchemyError:
        logger.warning("Gagal memeriksa revoked_tokens; cek pencabutan dilewati")
        return False
    finally:
        db.close()


# ---------------------------------------------------------------------------
# Middleware – inject current user into request.state.user & CSRF check
# ---------------------------------------------------------------------------
@app.middleware("http")
async def auth_and_csrf_middleware(request: Request, call_next):
    # ----- Authentication -----
    # Bearer mobile lebih prioritas daripada cookie. Header Authorization yang
    # malformed atau token expired ditolak lebih awal dan TIDAK jatuh kembali ke
    # cookie, supaya tidak ada jalur alternatif yang melewati kontrol auth.
    bearer_token, bearer_invalid = parse_bearer_header(
        request.headers.get("authorization")
    )
    auth_invalid = False
    hapus_cookie_auth = False
    request.state.auth_scheme = "none"
    request.state.user = None

    if bearer_invalid:
        auth_invalid = True
    elif bearer_token:
        try:
            payload = verify_access_token(bearer_token)
            if await run_in_threadpool(_token_tercabut, payload.get("jti")):
                auth_invalid = True
            else:
                request.state.user = payload.get("sub")  # username
                request.state.auth_scheme = "bearer"
        except HTTPException:
            auth_invalid = True
    else:
        # Jalur web lama: cookie HttpOnly. Token invalid ditandai untuk dihapus
        # di respons akhir, bukan langsung memanggil handler.
        cookie_val = request.cookies.get("hvm_access_token")
        if cookie_val:
            try:
                payload = verify_access_token(cookie_val)
                if await run_in_threadpool(_token_tercabut, payload.get("jti")):
                    hapus_cookie_auth = True
                else:
                    request.state.user = payload.get("sub")  # username
                    request.state.auth_scheme = "cookie"
            except HTTPException:
                hapus_cookie_auth = True
        else:
            request.state.user = None

    # ----- CSRF protection for cookie-auth state-changing methods -----
    # Request Bearer tidak memakai cookie sama sekali, jadi CSRF cookie tidak
    # relevan dan tidak boleh memblokir klien native.
    csrf_invalid = False
    if (
        not bearer_token
        and not bearer_invalid
        and request.method
        in (
            "POST",
            "PUT",
            "DELETE",
            "PATCH",
        )
    ):
        csrf_cookie = request.cookies.get("hvm_csrf_token")
        csrf_header = request.headers.get("x-csrf-token")
        origin = request.headers.get("origin")
        is_cross_origin = False
        if origin:
            origin_netloc = urlsplit(origin).netloc.lower()
            host = (request.headers.get("host") or "").lower()
            is_cross_origin = origin_netloc != host
        if is_cross_origin and (not csrf_header or csrf_header != csrf_cookie):
            csrf_invalid = True
        if csrf_header and csrf_cookie and csrf_header != csrf_cookie:
            csrf_invalid = True

    # ----- Tolak SEBELUM handler berjalan -----
    # Memanggil handler dulu lalu membuang responsnya tidak cukup: efek samping
    # (INSERT/DELETE/UPDATE) tetap terjadi.
    if auth_invalid:
        response = buat_respons_error(
            status.HTTP_401_UNAUTHORIZED,
            "AUTH_001",
            "Invalid or expired authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    elif csrf_invalid:
        response = buat_respons_error(
            status.HTTP_403_FORBIDDEN,
            "AUTH_003",
            "CSRF token missing or mismatched",
            headers={"WWW-Authenticate": 'csrf="verify origin"'},
        )
    else:
        response = await call_next(request)

    # ----- Add security headers to every response -----
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Strict-Transport-Security"] = (
        "max-age=31536000; includeSubDomains; preload"
    )
    response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
    response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    # Content-Security-Policy – dengan pengecualian minimum:
    # - 'unsafe-eval' diperlukan MediaPipe WASM.
    # - 'unsafe-inline' diperlukan handler onclick pada dashboard/admin.
    # - WebSocket hanya diizinkan ke host yang sama dengan permintaan.
    host = _host_untuk_csp(request)
    ws_sources = f" ws://{host} wss://{host}" if host else ""
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval' blob: https://cdn.jsdelivr.net; "
        "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com data:; "
        "img-src 'self' blob: data:; "
        f"connect-src 'self' blob:{ws_sources}; "
        "worker-src 'self' blob:; "
        "media-src 'self' blob:; "
        "frame-src 'none'; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none';"
    )
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    if hapus_cookie_auth:
        response.delete_cookie("hvm_access_token", path="/")

    return response


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
app.include_router(admin_router.router)
app.include_router(auth_router.router)
app.include_router(auth_mobile_router.router)
app.include_router(session_router.router)
app.include_router(mobile_monitoring_router.router)
app.include_router(detection_router.router)
app.include_router(setting_router.router)
app.include_router(report_router.router)
app.include_router(drowsiness_router.router)
app.include_router(realtime.ws_router)


@app.get("/health", response_model=dict)
def health():
    return {"status": "ok"}


@app.get("/api/v1/health", response_model=dict)
def api_v1_health():
    return {"status": "ok"}


__all__ = [
    "app",
    "lifespan",
    "health",
    "api_v1_health",
    "serve_index",
    "ERROR_CODE_MAP",
    "buat_respons_error",
    "auth_and_csrf_middleware",
    "blueprint_http_exception_handler",
    "blueprint_validation_exception_handler",
    "blueprint_generic_exception_handler",
    "kirim_alert_5xx",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "ALGORITHM",
    "COOKIE_SECURE",
    "MONITORING_SESSION_TIMEOUT_MINUTES",
    "RATE_LIMIT_MAX_REQUESTS",
    "RATE_LIMIT_WINDOW_SECONDS",
    "REFRESH_TOKEN_EXPIRE_MINUTES",
    "SECRET_KEY",
    "TRUSTED_PROXIES",
    "_as_utc",
    "_is_trusted_proxy",
    "check_password",
    "check_rate_limit",
    "expire_session_if_needed",
    "get_client_ip",
    "get_user_db",
    "hash_password",
    "rate_limit_store",
    "rate_limiter",
    "InMemoryRateLimiter",
    "RedisRateLimiter",
    "create_rate_limiter",
    "session_is_timed_out",
    "verify_access_token",
    "FLUSH_INTERVAL_SECONDS",
    "MAX_BUFFERED_BATCH",
    "VALID_EYE_STATES",
    "WS_PING_INTERVAL_SECONDS",
    "WS_PONG_TIMEOUT_SECONDS",
    "ConnectionManager",
    "DetectionBuffer",
    "HasilProses",
    "_commit_detections",
    "_periodic_flush",
    "detection_buffer",
    "kirim",
    "manager",
    "parse_head_pose",
    "proses_buffered",
    "proses_detection",
    "verify_ws_token",
    "websocket_detection",
    "CLEANUP_INTERVAL_SECONDS",
    "RETENTION_DAYS",
    "purge_expired_revoked_tokens",
    "purge_old_records",
    "run_cleanup",
    "api_v1_auth_me",
    "login",
    "logout",
    "read_current_user",
    "refresh",
    "register",
    "list_detections",
    "submit_detection",
    "ws_status",
    "report_export",
    "report_summary",
    "api_v1_monitoring_delete",
    "api_v1_monitoring_detail",
    "api_v1_monitoring_history",
    "api_v1_monitoring_start",
    "api_v1_monitoring_status",
    "api_v1_monitoring_stop",
    "create_session",
    "delete_session",
    "list_sessions",
    "session_detail",
    "DEFAULT_SYSTEM_SETTINGS",
    "get_settings",
    "update_settings",
    "CreateSessionPayload",
    "DetectionResultResponse",
    "HeadPose",
    "ListDetectionResultsResponse",
    "ListSessionsResponse",
    "LoginPayload",
    "RefreshPayload",
    "RegisterPayload",
    "SessionResponse",
    "SubmitDetectionPayload",
]


# ---------------------------------------------------------------------------
# Run the server
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    uvicorn.run("api.main:app", host="127.0.0.1", port=8000, reload=True)
