#!/bin/bash
# Yeni sunucuda calisir: eski sunucudan alinan yedekleri (db_*.sql.gz + uploads_*.tar.gz)
# geri yukler. MEVCUT VERITABANINI SILER ve yedektekiyle degistirir.
#
# Kullanim (sunucuda, root/sudo ile):
#   sudo bash /opt/wteo/scripts/restore-backup.sh /yol/db_XXXX.sql.gz /yol/uploads_XXXX.tar.gz
set -euo pipefail

DB_FILE="${1:?db_*.sql.gz dosya yolu gerekli}"
UPLOADS_FILE="${2:-}"
PROJECT_DIR="/opt/wteo"
cd "$PROJECT_DIR"

[ -f "$DB_FILE" ] || { echo "Bulunamadi: $DB_FILE"; exit 1; }
gzip -t "$DB_FILE"

echo "==> Guvenlik icin mevcut veritabaninin yedegi aliniyor"
mkdir -p backups
docker compose exec -T postgres pg_dump -U wteo wteo | gzip > "backups/pre_restore_$(date +%Y%m%d_%H%M%S).sql.gz"

echo "==> Backend durduruluyor"
docker compose stop backend

echo "==> Veritabani sifirlaniyor ve yedek yukleniyor"
docker compose exec -T postgres psql -U wteo -d postgres -v ON_ERROR_STOP=1 \
  -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='wteo' AND pid<>pg_backend_pid();" \
  -c "DROP DATABASE IF EXISTS wteo;" \
  -c "CREATE DATABASE wteo OWNER wteo;"
gunzip -c "$DB_FILE" | docker compose exec -T postgres psql -U wteo -d wteo -v ON_ERROR_STOP=1 -q

if [ -n "$UPLOADS_FILE" ]; then
  [ -f "$UPLOADS_FILE" ] || { echo "Bulunamadi: $UPLOADS_FILE"; exit 1; }
  echo "==> Fotograflar (uploads) yukleniyor"
  UPLOADS_VOLUME=$(docker volume ls -q --filter name=uploads_data | head -n1)
  docker run --rm -v "${UPLOADS_VOLUME}:/data" -v "$(cd "$(dirname "$UPLOADS_FILE")" && pwd):/in:ro" \
    alpine sh -c "tar xzf /in/$(basename "$UPLOADS_FILE") -C /data"
fi

echo "==> Backend baslatiliyor (migration'lar otomatik)"
docker compose up -d backend
sleep 8
docker compose exec -T postgres psql -U wteo -d wteo -t -c \
  "SELECT 'kullanici: '||(SELECT count(*) FROM users)||', okul: '||(SELECT count(*) FROM schools)||', medya: '||(SELECT count(*) FROM media);"
echo "==> Geri yukleme tamamlandi."
