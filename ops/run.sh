#!/bin/sh
# Tek seferlik bakim islerini deploy sirasinda calistiran "ops" konteyneri.
# docker compose up her calistiginda baslar; yapilmis isler /backups/.ops-*.done
# isaretleriyle atlanir. Hata olsa bile 0 ile cikar (deploy'u bozmasin).
#
# 1) Sunucunun SSH host public key'ini /uploads/ops-hostkey.pub olarak yayinlar
#    (gizli degil). Boylece repo'ya SADECE bu sunucunun acabilecegi sekilde
#    'age' ile sifrelenmis dosya konabilir.
# 2) ops/payload/db.sql.gz.age varsa: veritabanini bu yedekle degistirir.
# 3) ops/payload/uploads.tar.gz.age varsa: dosyalari uploads'a acar (ayni adli dosyalari ezer).
set -u
log() { echo "[ops $(date '+%F %T')] $*"; }

cp /run/hostkey.pub /opspub/hostkey.txt 2>/dev/null && log "host key yayinlandi"

need_age() { command -v age >/dev/null 2>&1 || apk add --no-cache -q age >/dev/null 2>&1; }

P=/ops/payload
if [ -f "$P/db.sql.gz.age" ]; then
  SUM=$(sha256sum "$P/db.sql.gz.age" | cut -c1-16)
  MARK="/backups/.ops-db-$SUM.done"
  if [ ! -f "$MARK" ]; then
    need_age
    if age -d -i /run/hostkey -o /tmp/db.sql.gz "$P/db.sql.gz.age" && gzip -t /tmp/db.sql.gz; then
      TS=$(date +%Y%m%d_%H%M%S)
      pg_dump -h postgres -U wteo wteo | gzip > "/backups/pre_ops_restore_$TS.sql.gz"
      log "mevcut DB yedeklendi: pre_ops_restore_$TS.sql.gz"
      psql -h postgres -U wteo -d postgres -v ON_ERROR_STOP=1 -q \
        -c "DROP DATABASE IF EXISTS wteo WITH (FORCE);" -c "CREATE DATABASE wteo OWNER wteo;" \
      && gunzip -c /tmp/db.sql.gz | psql -h postgres -U wteo -d wteo -v ON_ERROR_STOP=1 -q >/tmp/restore.log 2>&1 \
      && { touch "$MARK"; log "DB geri yuklendi: $(psql -h postgres -U wteo -d wteo -tAc 'select count(*) from users') kullanici"; } \
      || { log "HATA: DB geri yukleme basarisiz"; tail -20 /tmp/restore.log; }
    else
      log "HATA: db payload cozulemedi"
    fi
    rm -f /tmp/db.sql.gz
  fi
fi

if [ -f "$P/uploads.tar.gz.age" ]; then
  SUM=$(sha256sum "$P/uploads.tar.gz.age" | cut -c1-16)
  MARK="/backups/.ops-uploads-$SUM.done"
  if [ ! -f "$MARK" ]; then
    need_age
    if age -d -i /run/hostkey "$P/uploads.tar.gz.age" | tar xzf - -C /uploads; then
      touch "$MARK"; log "uploads acildi: $(ls /uploads | wc -l) dosya"
    else
      log "HATA: uploads payload acilamadi"
    fi
  fi
fi

{
  echo "zaman: $(date '+%F %T')"
  echo "isaretler:"; ls -1 /backups/.ops-*.done 2>/dev/null
  echo "backend: $(wget -qO- -T 5 http://backend:8000/api/health 2>&1 | head -c 200)"
  echo "db: $(psql -h postgres -U wteo -d wteo -tAc "select 'users='||(select count(*) from users)||' schools='||(select count(*) from schools)||' media='||(select count(*) from media)||' alembic='||(select version_num from alembic_version)" 2>&1 | head -c 300)"
  echo "uploads: $(ls /uploads | wc -l) dosya"
} > /opspub/status.txt 2>&1
exit 0
