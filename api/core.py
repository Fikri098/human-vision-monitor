"""Konfigurasi dan helper bersama untuk seluruh modul API.

Modul ini sengaja tidak mengimpor modul `api.*` lain supaya bisa dipakai
oleh router mana pun tanpa menciptakan import melingkar.
"""

from __future__ import annotations

import datetime
import ipaddress
import os
import uuid
from collections import defaultdict

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import HTTPException, Request
from sqlalchemy.orm import Session as OrmSession

from app.db.models import RevokedToken, Session, User

from .rate_limit import create_rate_limiter

load_dotenv()  # reads .env in the same directory

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
DEFAULT_SECRET_KEY = "super-secret-development-key-32bytes-min"
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
SECRET_KEY = os.getenv("SECRET_KEY", DEFAULT_SECRET_KEY)
if SECRET_KEY == DEFAULT_SECRET_KEY:
    import warnings

    warnings.warn(
        "SECRET_KEY menggunakan nilai default yang tidak aman. "
        "Set SECRET_KEY di .env untuk production.",
        stacklevel=2,
    )
ALGORITHM = "HS256"
# Masa berlaku dapat diatur lewat environment (lihat .env.example).
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
REFRESH_TOKEN_EXPIRE_MINUTES = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", "1440"))

# Penanda klaim `client` untuk token yang diterbitkan khusus klien mobile.
# Token web sengaja tidak memakai klaim ini agar cookie lama tetap valid.
MOBILE_CLIENT = "hvm-mobile"

# Gunakan `COOKIE_SECURE=true` saat deploy di HTTPS. Default false hanya untuk
# development lokal (http://localhost) agar cookie tetap terkirim.
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() in {
    "1",
    "true",
    "yes",
    "on",
}

# Durasi maksimum satu sesi monitoring. Setelah lewat, sesi dianggap
# berakhir walau klien belum pernah mengirim permintaan end.
MONITORING_SESSION_TIMEOUT_MINUTES = int(
    os.getenv("MONITORING_SESSION_TIMEOUT_MINUTES", "30")
)

# Rate limiting. Backend dipilih lewat RATE_LIMIT_BACKEND / REDIS_URL;
# `rate_limit_store` tetap ada untuk kompatibilitas dan dipakai mode memory.
rate_limit_store: dict[str, list[float]] = defaultdict(list)
RATE_LIMIT_MAX_REQUESTS = 5
RATE_LIMIT_WINDOW_SECONDS = 15 * 60  # 15 minutes
rate_limiter = create_rate_limiter(store=rate_limit_store)

# Daftar proxy terpercaya. Hanya IP dalam daftar ini yang boleh menginjeksikan
# X-Forwarded-For/X-Real-IP. Default KOSONG: mempercayai loopback secara default
# membuat siapa pun yang memanggil uvicorn di localhost bisa memilih sendiri IP
# rate-limit-nya lewat header X-Forwarded-For. Set eksplisit di deployment yang
# memang berada di belakang reverse proxy (lihat .env.example).
TRUSTED_PROXIES = tuple(
    item.strip() for item in os.getenv("TRUSTED_PROXIES", "").split(",") if item.strip()
)


class KonfigurasiProduksiInvalid(RuntimeError):
    """Konfigurasi produksi tidak memenuhi syarat minimum keamanan."""


def validasi_konfigurasi_produksi(
    *,
    app_env: str | None = None,
    secret_key: str | None = None,
    cookie_secure: bool | None = None,
    database_url: str | None = None,
) -> None:
    """Fail-fast untuk deployment produksi.

    Development tidak dibatasi supaya tes dan setup lokal tetap ringan.
    Produksi wajib memakai secret unik, cookie Secure (HTTPS), dan database
    selain SQLite. Fungsi ini sengaja menerima argumen agar dapat diuji tanpa
    mengubah environment proses.
    """
    if (app_env or APP_ENV) != "production":
        return

    masalah: list[str] = []
    secret = secret_key if secret_key is not None else SECRET_KEY
    if not secret or secret == DEFAULT_SECRET_KEY or len(secret) < 32:
        masalah.append("SECRET_KEY harus unik dan minimal 32 karakter")

    secure = COOKIE_SECURE if cookie_secure is None else cookie_secure
    if not secure:
        masalah.append("COOKIE_SECURE harus true pada HTTPS produksi")

    db_url = (
        database_url
        if database_url is not None
        else os.getenv("DATABASE_URL", "sqlite:///./hvm.db")
    )
    if not db_url or db_url.startswith("sqlite:"):
        masalah.append("DATABASE_URL harus memakai database produksi, bukan SQLite")

    if masalah:
        raise KonfigurasiProduksiInvalid(
            "Konfigurasi produksi tidak valid: " + "; ".join(masalah)
        )


# ---------------------------------------------------------------------------
# Auth / user helpers
# ---------------------------------------------------------------------------


def verify_access_token(token: str) -> dict:
    """Validate JWT access token dari cookie web maupun header Bearer mobile.

    Returns decoded payload (``sub`` = username) atau raises HTTPException.
    Refresh token sengaja ditolak walaupun memilikiClaim ``sub`` yang valid.
    """
    if not token:
        raise HTTPException(status_code=401, detail="Missing authentication token")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.PyJWTError:
        # Jangan kembalikan detail parser JWT ke klien (informasi internal).
        raise HTTPException(status_code=401, detail="Invalid token")

    if payload.get("type") == "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")
    username: str | None = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    return payload


def parse_bearer_header(value: str | None) -> tuple[str | None, bool]:
    """Parse header Authorization.

    Returns ``(token, invalid)``. ``invalid=True`` berarti header hadir tetapi
    bukan skema Bearer yang valid; middleware harus menolaknya dan tidak boleh
    jatuh kembali ke autentikasi cookie.
    """
    if not value:
        return None, False
    bagian = value.split(None, 1)
    if len(bagian) != 2 or bagian[0].lower() != "bearer":
        return None, True
    token = bagian[1].strip()
    if not token:
        return None, True
    return token, False


def verify_refresh_token(token: str, expected_client: str | None = None) -> dict:
    """Validasi refresh token; opsional batasi klaim ``client``."""
    if not token:
        raise HTTPException(status_code=401, detail="Missing refresh token")
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Refresh token expired")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")
    if expected_client is not None and payload.get("client") != expected_client:
        raise HTTPException(status_code=401, detail="Invalid token client")
    username: str | None = payload.get("sub")
    if not username:
        raise HTTPException(status_code=401, detail="Invalid token payload")
    return payload


def buat_pasangan_token(username: str, client: str | None = None) -> dict:
    """Terbitkan pasangan access + refresh token untuk klien mobile."""
    sekarang = datetime.datetime.now(datetime.UTC)
    access_exp = sekarang + datetime.timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    refresh_exp = sekarang + datetime.timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES)

    access_payload: dict = {
        "sub": username,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "exp": access_exp,
    }
    refresh_payload: dict = {
        "sub": username,
        "type": "refresh",
        "jti": str(uuid.uuid4()),
        "exp": refresh_exp,
    }
    if client:
        access_payload["client"] = client
        refresh_payload["client"] = client

    return {
        "access_token": jwt.encode(access_payload, SECRET_KEY, algorithm=ALGORITHM),
        "refresh_token": jwt.encode(refresh_payload, SECRET_KEY, algorithm=ALGORITHM),
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "refresh_expires_in": REFRESH_TOKEN_EXPIRE_MINUTES * 60,
    }


def jti_dari_token(token: str) -> tuple[str, datetime.datetime]:
    """Ambil ``jti`` dan ``exp`` dari token; fallback untuk token rusak."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        exp = datetime.datetime.now(datetime.UTC) + datetime.timedelta(
            minutes=REFRESH_TOKEN_EXPIRE_MINUTES
        )
        return token, exp
    jti = payload.get("jti") or token
    exp = datetime.datetime.fromtimestamp(payload.get("exp", 0), tz=datetime.UTC)
    return jti, exp


def catat_pencabutan(db: OrmSession, jti: str, exp: datetime.datetime) -> None:
    """Catat jti ke tabel revoked_tokens; IntegrityError diteruskan caller."""
    db.add(RevokedToken(token_jti=jti, expires_at=exp))
    db.commit()


def token_is_revoked(db: OrmSession, jti: str | None) -> bool:
    """True bila ``jti`` sudah dicabut (logout/rotasi token)."""
    if not jti:
        return False
    return (
        db.query(RevokedToken.id).filter(RevokedToken.token_jti == jti).first()
        is not None
    )


def get_user_db(username: str, db: OrmSession) -> User:
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def hash_password(plain: str) -> str:
    """Return a bcrypt hash of the plain password."""
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def check_password(plain: str, hashed: str) -> bool:
    """Verify a plain password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("utf-8"))
    except Exception:
        return False


def check_rate_limit(
    identifier: str,
    max_requests: int = RATE_LIMIT_MAX_REQUESTS,
    window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
) -> bool:
    """Cek kuota request. True bila diizinkan, False bila kena rate limit.

    Backend (memory/Redis) dipilih sekali saat import lewat `rate_limiter`.
    """
    return rate_limiter.allow(identifier, max_requests, window_seconds)


# ---------------------------------------------------------------------------
# Session lifetime helpers
# ---------------------------------------------------------------------------


def _as_utc(value: datetime.datetime | None) -> datetime.datetime | None:
    """Normalisasi naive datetime (dari SQLite) menjadi UTC-aware."""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=datetime.timezone.utc)
    return value.astimezone(datetime.timezone.utc)


def session_is_timed_out(session: Session) -> bool:
    """True bila sesi monitoring melewati batas durasi maksimum.

    Sesi dianggap aktif hanya bila end_time masih kosong DAN belum melewati
    MONITORING_SESSION_TIMEOUT_MINUTES sejak start_time.
    """
    if session.end_time is not None:
        return False
    mulai = _as_utc(session.start_time)
    if mulai is None:
        return False
    batas = mulai + datetime.timedelta(minutes=MONITORING_SESSION_TIMEOUT_MINUTES)
    return datetime.datetime.now(datetime.timezone.utc) >= batas


def expire_session_if_needed(db: OrmSession, session: Session) -> bool:
    """Tutup sesi yang sudah melewati batas durasi. True bila ditutup."""
    if not session_is_timed_out(session):
        return False
    session.end_time = datetime.datetime.now(datetime.timezone.utc)
    db.commit()
    db.refresh(session)
    return True


# ---------------------------------------------------------------------------
# Proxy-aware client IP
# ---------------------------------------------------------------------------


def _is_trusted_proxy(ip: str) -> bool:
    """True bila IP cocok dengan entri literal atau CIDR di TRUSTED_PROXIES."""
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return False

    for entry in TRUSTED_PROXIES:
        try:
            if address in ipaddress.ip_network(entry, strict=False):
                return True
        except ValueError:
            # Entri bukan IP/CIDR valid — abaikan agar tidak menggagalkan request.
            continue
    return False


def get_client_ip(request: Request) -> str:
    """Ambil IP asli klien, memperhitungkan header proxy.

    Urutan prioritas:
    1. X-Forwarded-For (header pertama dari proxy terpercaya)
    2. X-Real-IP
    3. request.client.host (fallback langsung)
    """
    client_host = request.client.host if request.client else "unknown"

    # Hanya baca header proxy bila request datang dari proxy terpercaya
    if _is_trusted_proxy(client_host):
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            # X-Forwarded-For: client, proxy1, proxy2 — ambil yang pertama
            return forwarded.split(",")[0].strip()
        real_ip = request.headers.get("x-real-ip")
        if real_ip:
            return real_ip.strip()

    return client_host
