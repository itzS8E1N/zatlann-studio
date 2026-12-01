#!/usr/bin/env bash
# Pull the newest code and restart. Your settings (.env) and data/ stay as they are.
set -euo pipefail
cd "$(dirname "$0")"
[ -d .git ] && git pull --ff-only
docker compose up -d --build
docker image prune -f >/dev/null
echo "✅ Updated. Open: https://$(grep -E '^DOMAIN=' .env | cut -d= -f2-)"
