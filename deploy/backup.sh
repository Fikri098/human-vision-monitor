#!/bin/sh
# Backup PostgreSQL produksi HumanVisionMonitor.
# Pakai: ENV_FILE=/etc/hvm/hvm.env OUTPUT_DIR=/var/backups/hvm ./deploy/backup.sh
# File backup mengandung data sensitif: simpan di lokasi terenkripsi dengan mode 600.
set -eu

ENV_FILE=${ENV_FILE:-/etc/hvm/hvm.env}
OUTPUT_DIR=${OUTPUT_DIR:-/var/backups/hvm}
RETENTION_DAYS=${RETENTION_DAYS_BACKUP:-14}
COMPOSE_PROJECT_DIR=${COMPOSE_PROJECT_DIR:-$(cd "$(dirname "$0")/.." && pwd)}

if [ ! -f "$ENV_FILE" ]; then
  echo "GAGAL: file env tidak ditemukan: $ENV_FILE" >&2
  exit 2
fi

mkdir -p "$OUTPUT_DIR"
chmod 700 "$OUTPUT_DIR"

# Nilai dipakai shell untuk pg_dump; docker compose membaca file yang sama.
set -a
# shellcheck disable=SC1090
. "$ENV_FILE"
set +a

STAMP=$(date -u +%Y%m%dT%H%M%SZ)
OUTPUT="$OUTPUT_DIR/hvm_${STAMP}.dump.tmp"
FINAL="$OUTPUT_DIR/hvm_${STAMP}.dump"

cd "$COMPOSE_PROJECT_DIR"
docker compose --env-file "$ENV_FILE" \
  -f docker-compose.yml -f deploy/docker-compose.prod.yml \
  exec -T db pg_dump -Fc -U "${POSTGRES_USER:-hvm_user}" "${POSTGRES_DB:-hvm_db}" > "$OUTPUT"

if [ ! -s "$OUTPUT" ]; then
  echo "GAGAL: dump kosong" >&2
  rm -f "$OUTPUT"
  exit 3
fi

mv "$OUTPUT" "$FINAL"
chmod 600 "$FINAL"
find "$OUTPUT_DIR" -name 'hvm_*.dump' -type f -mtime +"$RETENTION_DAYS" -delete

echo "BACKUP_OK $FINAL $(wc -c < "$FINAL") bytes"
