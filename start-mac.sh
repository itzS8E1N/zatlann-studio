#!/usr/bin/env bash
# ZatLann Studio on your own Mac — no server, no password, AI through your Claude subscription (Claude Code).
#
# First time (Terminal):
#   curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/start-mac.sh | bash
# Every time after that: double-click "ZatLann Studio.command" in your ZatLann folder (or run this script again).
set -euo pipefail

DIR="${ZATLANN_DIR:-$HOME/ZatLann}"
PORT="${PORT:-8765}"
REPO="https://github.com/itzS8E1N/zatlann-studio.git"

ok()   { printf '\033[1;32m✅ %s\033[0m\n' "$*"; }
info() { printf '\033[1;36m== %s\033[0m\n' "$*"; }
warn() { printf '\033[1;33m⚠️  %s\033[0m\n' "$*"; }

[ "$(uname)" = "Darwin" ] || { echo "This script is for macOS. On a server use secure-setup.sh."; exit 1; }

# ------------------------------------------------------------- tools (only installed once)
if ! command -v brew >/dev/null 2>&1; then
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)"; done
fi
if ! command -v brew >/dev/null 2>&1; then
  info "Installing Homebrew (asks for your Mac password once)"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  for b in /opt/homebrew/bin/brew /usr/local/bin/brew; do [ -x "$b" ] && eval "$("$b" shellenv)"; done
fi
need=()
command -v ffmpeg >/dev/null 2>&1 || need+=(ffmpeg)
command -v git >/dev/null 2>&1 || need+=(git)
[ -x "$(brew --prefix)/bin/python3.12" ] || need+=(python@3.12)
if [ ${#need[@]} -gt 0 ]; then info "Installing ${need[*]} (first time only, a few minutes)"; brew install "${need[@]}"; fi
PY="$(brew --prefix)/bin/python3.12"

# ------------------------------------------------------------- code
if [ -d "$DIR/.git" ]; then
  info "Updating ZatLann Studio"
  git -C "$DIR" pull --ff-only || warn "Couldn't update — starting the version you have"
else
  info "Downloading ZatLann Studio into $DIR"
  git clone --depth 1 "$REPO" "$DIR"
fi
cd "$DIR"

# ------------------------------------------------------------- python packages
if [ ! -x .venv/bin/python ]; then "$PY" -m venv .venv; fi
STAMP=.venv/.req-$(shasum requirements.txt | cut -c1-12)
if [ ! -f "$STAMP" ]; then
  info "Installing Python packages (first time ~5 minutes)"
  .venv/bin/pip install -q -U pip
  .venv/bin/pip install -q -r requirements.txt
  .venv/bin/python -m playwright install chromium
  rm -f .venv/.req-*; touch "$STAMP"
fi
.venv/bin/pip install -q -U yt-dlp >/dev/null 2>&1 || true    # TikTok/YouTube change often

# ------------------------------------------------------------- double-click starter
LAUNCHER="$DIR/ZatLann Studio.command"
if [ ! -f "$LAUNCHER" ]; then
  printf '#!/bin/bash\nexec bash "%s/start-mac.sh"\n' "$DIR" > "$LAUNCHER"; chmod +x "$LAUNCHER"
fi

# ------------------------------------------------------------- Claude Code (the AI writer, uses your subscription)
CLAUDE_BIN="$(command -v claude || true)"
[ -n "$CLAUDE_BIN" ] || for c in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" /opt/homebrew/bin/claude; do [ -x "$c" ] && CLAUDE_BIN="$c" && break; done
if [ -z "$CLAUDE_BIN" ]; then
  warn "Claude Code isn't installed. Install it in a new Terminal window, then run 'claude' once to sign in:"
  echo "      curl -fsSL https://claude.ai/install.sh | bash"
  echo "   The website still opens; AI writing needs Claude Code (or a Gemini key in Settings)."
else
  ok "Claude Code found — AI writing uses your Claude subscription"
  export PATH="$(dirname "$CLAUDE_BIN"):$PATH"
fi

# ------------------------------------------------------------- run (this Mac only)
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  ok "Already running → http://localhost:$PORT"; open "http://localhost:$PORT"; exit 0
fi
export LOCAL_MODE=1 APP_PASSWORD="" COOKIE_SECURE=0 DATA_DIR="$DIR/data" WHISPER_THREADS="$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || echo 4)"
unset ANTHROPIC_API_KEY
ok "Starting → http://localhost:$PORT   (keep this window open; close it to stop)"
( sleep 3; open "http://localhost:$PORT" ) &
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
