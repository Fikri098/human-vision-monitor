# --- Frontend build: TS -> ESM yang bisa diimpor langsung oleh browser -----
# Modul vision dikompilasi lebih dulu supaya image runtime tidak perlu Node.
FROM node:20-alpine AS frontend-build
WORKDIR /build
COPY package.json package-lock.json ./
# --ignore-scripts mencegah openapi-generator-cli mengunduh JAR Java yang
# tidak dibutuhkan oleh build TypeScript.
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY frontend ./frontend
RUN npm run build:frontend

# --- Runtime ---------------------------------------------------------------
FROM python:3.11-slim

WORKDIR /app

# bcrypt dan pymysql butuh toolchain saat build wheel. Image final tetap
# menyimpan gcc agar layer tidak pecah saat pip menjalankan build wheel
# untuk paket yang belum menyediakan wheel manylinux.
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Dependency python dicopy lebih dulu supaya layer cache tidak busted
# setiap kali kode aplikasi berubah.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Paket 'app' wajib ikut: api/main.py mengimpor app.db.database dan
# app.db.models. Tanpa ini container gagal start dengan ModuleNotFoundError.
COPY app ./app
COPY api ./api
COPY alembic ./alembic
COPY alembic.ini .

# Dashboard dan aset vision. index.html sebelumnya tidak ikut ter-copy,
# sehingga container hanya menampilkan fallback JSON di "/".
COPY index.html .
COPY admin.html .
COPY sw.js .
# Halaman memuat /frontend/app.js, ui.js, admin.js, dan styles.css secara
# langsung; tanpa file ini container menyajikan HTML tanpa JS/CSS.
COPY frontend/app.js frontend/ui.js frontend/admin.js frontend/styles.css ./frontend/
COPY frontend/vendor ./frontend/vendor
COPY --from=frontend-build /build/frontend/dist ./frontend/dist

# Database SQLite disimpan di volume agar data monitoring tidak hilang
# saat container dibangun ulang.
RUN mkdir -p /app/data && \
    useradd --create-home --uid 1000 appuser && \
    chown -R appuser:appuser /app
VOLUME ["/app/data"]

USER appuser

ENV DATABASE_URL="sqlite:////app/data/hvm.db" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

CMD ["sh", "-c", "alembic upgrade head && uvicorn api.main:app --host 0.0.0.0 --port 8000"]
