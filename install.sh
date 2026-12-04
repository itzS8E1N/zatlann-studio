#!/usr/bin/env bash
# ZatLann Studio — one-command installer for an Ubuntu/Debian server (e.g. Hetzner).
#   From GitHub:  curl -fsSL https://raw.githubusercontent.com/<you>/zatlann-studio/main/install.sh | sudo bash
#   From a folder you uploaded:  cd zatlann-studio && sudo bash install.sh
set -euo pipefail

REPO="${REPO:-https://github.com/itzS8E1N/zatlann-studio.git}"
APP_DIR_DEFAULT="/opt/zatlann-studio"

c_ok() { printf '\033[1;32m%s\033[0m\n' "$*"; }
c_info() { printf '\033[1;36m%s\033[0m\n' "$*"; }
c_warn() { printf '\033[1;33m%s\033[0m\n' "$*"; }
rand() { head -c 2000 /dev/urandom | tr -dc 'A-Za-z0-9' | cut -c1-"$1"; }  # no SIGPIPE under pipefail
ask() { # ask "question" default -> answer (reads from the keyboard even when piped from curl)
  local q="$1" def="${2:-}" ans=""
  if [ -r /dev/tty ]; then read -r -p "$q " ans < /dev/tty || true; fi
  echo "${ans:-$def}"
}

[ "$(id -u)" -eq 0 ] || { echo "Run as root:  sudo bash install.sh"; exit 1; }

c_info "== ZatLann Studio installer =="

# 1) basic tools + Docker
export DEBIAN_FRONTEND=noninteractive
command -v git >/dev/null && command -v curl >/dev/null || { apt-get update -y && apt-get install -y git curl ca-certificates; }
if ! command -v docker >/dev/null; then
  c_info "Installing Docker..."
  curl -fsSL https://get.docker.com | sh
fi
docker compose version >/dev/null 2>&1 || { apt-get update -y && apt-get install -y docker-compose-plugin; }

# 2) get the code
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || echo /nonexistent)"
if [ -f "$SCRIPT_DIR/docker-compose.yml" ] && [ -f "$SCRIPT_DIR/app/main.py" ]; then
  APP_DIR="$SCRIPT_DIR"
elif [ -d "$APP_DIR_DEFAULT/.git" ]; then
  APP_DIR="$APP_DIR_DEFAULT"; git -C "$APP_DIR" pull --ff-only
else
  APP_DIR="$APP_DIR_DEFAULT"; c_info "Downloading code from $REPO ..."
  git clone --depth 1 "$REPO" "$APP_DIR"
fi
cd "$APP_DIR"
mkdir -p data
c_ok "Code: $APP_DIR"

# 3) settings (.env) — only asked the first time
IP="$(curl -4 -fsS --max-time 8 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"
# an .env without a password means an earlier run was cut off — ask again
if [ -f .env ] && { ! grep -qE '^APP_PASSWORD=.+' .env || grep -q '^APP_PASSWORD=change-me-123' .env; }; then rm -f .env; fi
if [ ! -f .env ]; then
  echo
  # answers can also come from the environment: APP_PASSWORD=.. GEMINI_API_KEYS=.. DOMAIN=.. bash install.sh
  PW="${APP_PASSWORD:-}"; KEYS="${GEMINI_API_KEYS:-}"; DOMAIN="${DOMAIN:-}"
  if [ -z "$PW" ]; then c_info "Website password (Enter = make one for me):"; PW="$(ask '>' '')"; fi
  [ -n "$PW" ] || PW="$(rand 12)"
  if [ -z "$KEYS" ] && [ -z "${APP_PASSWORD:-}" ]; then
    c_info "Gemini API key(s) from aistudio.google.com/apikey — comma separated (Enter = add later):"; KEYS="$(ask '>' '')"
  fi
  if [ -z "$DOMAIN" ] && [ -z "${APP_PASSWORD:-}" ]; then
    c_info "Domain, e.g. zatlann.duckdns.org (Enter = free ${IP//./-}.sslip.io):"; DOMAIN="$(ask '>' '')"
  fi
  [ -n "$DOMAIN" ] || DOMAIN="${IP//./-}.sslip.io"
  AGENT="$(rand 32)"
  cp .env.example .env.tmp && mv .env.tmp .env
  sed -i "s|^APP_PASSWORD=.*|APP_PASSWORD=$PW|; s|^GEMINI_API_KEYS=.*|GEMINI_API_KEYS=$KEYS|; s|^DOMAIN=.*|DOMAIN=$DOMAIN|; s|^AGENT_API_KEY=.*|AGENT_API_KEY=$AGENT|" .env
  chmod 600 .env
fi
DOMAIN="$(grep -E '^DOMAIN=' .env | cut -d= -f2-)"
PW="$(grep -E '^APP_PASSWORD=' .env | cut -d= -f2-)"
[ -n "$DOMAIN" ] || { DOMAIN="${IP//./-}.sslip.io"; sed -i "s|^DOMAIN=.*|DOMAIN=$DOMAIN|" .env; }

# 4) ports 80/443 must be free for HTTPS
if ss -ltnH '( sport = :80 or sport = :443 )' 2>/dev/null | grep -v docker-proxy | grep -q .; then
  if ! docker ps --format '{{.Names}}' | grep -q '^zatlann-caddy$'; then
    c_warn "Port 80 or 443 is already used by another program:"; ss -ltnp '( sport = :80 or sport = :443 )' || true
    c_warn "Stop it (or tell Claude what it is) and run this installer again."; exit 1
  fi
fi
if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; ufw allow 443/udp >/dev/null; fi

# 5) start
c_info "Building and starting (first time takes ~5–10 minutes)..."
docker compose up -d --build

c_info "Waiting for HTTPS on https://$DOMAIN ..."
for i in $(seq 1 60); do
  if curl -fsS --max-time 5 "https://$DOMAIN/health" >/dev/null 2>&1; then break; fi
  sleep 5
done

echo
if curl -fsS --max-time 5 "https://$DOMAIN/health" >/dev/null 2>&1; then
  c_ok "✅ ZatLann Studio is live!"
else
  c_warn "Started, but HTTPS isn't answering yet. Wait a minute, then open the link. Logs: docker compose -f $APP_DIR/docker-compose.yml logs --tail 50"
fi
echo
echo "   Website : https://$DOMAIN"
echo "   Password: $PW"
echo "   Update  : sudo bash $APP_DIR/update.sh"
echo
