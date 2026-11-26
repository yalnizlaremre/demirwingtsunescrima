#!/bin/bash
# Yeni (bos) bir Ubuntu 24.04 sunucusuna WTEO'yu sifirdan kurar.
# 2026-11-26: Hetzner hesabi kapatildiktan sonra yeni sunucuya tasinmak icin yazildi.
#
# Kullanim (sunucuya root olarak SSH ile baglandiktan sonra TEK satir):
#   curl -fsSL https://raw.githubusercontent.com/yalnizlaremre/demirwingtsunescrima/main/scripts/setup-new-server.sh | bash
#
# Yaptiklari:
#   1) Sistem guncellemesi, git/curl/ufw, Docker kurulumu
#   2) Guvenlik duvari: sadece SSH (22), HTTP (80), HTTPS (443)
#   3) Repo'yu /opt/wteo'ya klonlar, .env'i guclu rastgele sifrelerle olusturur
#   4) docker compose up -d --build (veritabani migration'lari otomatik)
#   5) Otomatik deploy (main'e push -> sunucu kendini gunceller)
#   6) Her gece 03:30'da veritabani + yuklenen dosyalar yedegi (14 gun saklanir)
# Tekrar calistirmak guvenlidir: var olan .env ve veriler korunur.
set -euo pipefail

REPO_URL="https://github.com/yalnizlaremre/demirwingtsunescrima.git"
PROJECT_DIR="/opt/wteo"

if [ "$(id -u)" -ne 0 ]; then
  echo "Bu betik root olarak calistirilmali (once: sudo -i)" >&2
  exit 1
fi

step() { echo; echo "==> $*"; }

step "1/6 Sistem paketleri"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get upgrade -y -qq
apt-get install -y -qq git curl ufw ca-certificates

if ! command -v docker >/dev/null 2>&1; then
  step "Docker kuruluyor"
  # Resmi Docker betigi yeni Ubuntu surumlerini (orn. 26.04) henuz desteklemeyebilir;
  # basarisiz olursa Ubuntu'nun kendi deposundaki paketlere dus.
  if ! curl -fsSL https://get.docker.com | sh; then
    echo "get.docker.com basarisiz, Ubuntu deposundan kuruluyor..."
    apt-get install -y -qq docker.io docker-compose-v2 || apt-get install -y -qq docker.io docker-compose-plugin
  fi
fi
if ! docker compose version >/dev/null 2>&1; then
  apt-get install -y -qq docker-compose-v2 || apt-get install -y -qq docker-compose-plugin
fi
systemctl enable --now docker

step "2/6 Guvenlik duvari (22, 80, 443)"
ufw allow OpenSSH >/dev/null
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw --force enable >/dev/null
ufw status | head -n 8

step "3/6 Proje dosyalari ($PROJECT_DIR)"
if [ -d "$PROJECT_DIR/.git" ]; then
  git -C "$PROJECT_DIR" pull --no-edit -q origin main
else
  git clone -q "$REPO_URL" "$PROJECT_DIR"
fi
cd "$PROJECT_DIR"

if [ ! -f .env ]; then
  step "4/6 .env olusturuluyor (rastgele guclu sifrelerle)"
  DB_PASS="$(openssl rand -hex 24)"
  SECRET="$(openssl rand -base64 48 | tr -d '\n/+=')"
  sed -e "s/CHANGE_ME_STRONG_DB_PASSWORD/${DB_PASS}/g" \
      -e "s/CHANGE_ME_GENERATE_A_STRONG_RANDOM_32_PLUS_CHAR_KEY/${SECRET}/" \
      .env.production.example > .env
  chmod 600 .env
  echo ".env olusturuldu (sifreler sadece bu sunucuda, /opt/wteo/.env)."
else
  step "4/6 .env zaten var, korunuyor"
fi

step "5/6 Site derleniyor ve baslatiliyor (birkac dakika surebilir)"
docker compose up -d --build
for i in $(seq 1 40); do
  if docker compose exec -T backend python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/api/health',timeout=3)" >/dev/null 2>&1; then
    echo "Backend ayakta: /api/health OK"
    break
  fi
  sleep 5
done

step "6/6 Otomatik deploy ve gece yedeklemesi"
# Otomatik deploy (dakikada bir main'i kontrol eder)
git show origin/main:scripts/install-auto-deploy.sh | bash || echo "UYARI: otomatik deploy kurulumu basarisiz, sonra tekrar deneyin."
# Gece 03:30 yedek (scripts/backup.sh: postgres dump + uploads, 14 gun saklar)
chmod +x "$PROJECT_DIR/scripts/backup.sh"
cat > /etc/cron.d/wteo-backup <<'CRON'
30 3 * * * root /opt/wteo/scripts/backup.sh >> /var/log/wteo-backup.log 2>&1
CRON
chmod 644 /etc/cron.d/wteo-backup
"$PROJECT_DIR/scripts/backup.sh" || echo "UYARI: ilk yedek alinamadi"

IP="$(curl -fsS -4 https://ifconfig.me 2>/dev/null || hostname -I | awk '{print $1}')"
cat <<EOF

============================================================
 KURULUM TAMAMLANDI
============================================================
 Sunucu IP adresi : $IP

 Simdi yapilacaklar:
 1) GoDaddy DNS: demirwingtsun.com, www, app, api icin A kaydini
    $IP olarak degistirin. DNS yayilinca HTTPS sertifikasi
    otomatik alinir.
 2) Ilk yonetici hesabini olusturun:
      cd /opt/wteo && docker compose exec backend python create_superuser.py
 3) Durum: cd /opt/wteo && docker compose ps
    Deploy kaydi: tail -f /var/log/wteo-deploy.log
    Yedekler: ls /opt/wteo/backups
============================================================
EOF
