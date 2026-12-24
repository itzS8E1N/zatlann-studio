#!/usr/bin/env bash
# ZatLann Studio on your own Mac — no server bill, no password, AI through your Claude subscription (Claude Code).
#
# Run once in Terminal:
#   curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/start-mac.sh | bash
# It sets everything up and makes the app "ZatLann Studio" (in ~/Applications, opens from Launchpad / Spotlight).
# After that just open the app. Run this script again only to rebuild the app.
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
# ffmpeg-full: the plain Homebrew ffmpeg has no libass, so subtitles can't be burned in
[ -x /opt/homebrew/opt/ffmpeg-full/bin/ffmpeg ] || [ -x /usr/local/opt/ffmpeg-full/bin/ffmpeg ] || need+=(ffmpeg-full)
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

# ------------------------------------------------------------- Claude Code (the AI writer, uses your subscription)
CLAUDE_BIN="$(command -v claude || true)"
[ -n "$CLAUDE_BIN" ] || for c in "$HOME/.local/bin/claude" "$HOME/.claude/local/claude" /opt/homebrew/bin/claude; do [ -x "$c" ] && CLAUDE_BIN="$c" && break; done
if [ -z "$CLAUDE_BIN" ]; then
  warn "Claude Code isn't installed. Install it in a new Terminal window, then run 'claude' once to sign in:"
  echo "      curl -fsSL https://claude.ai/install.sh | bash"
  echo "   The app still opens; AI writing needs Claude Code (or a Gemini key in Settings)."
else
  ok "Claude Code found — AI writing uses your Claude subscription"
  export PATH="$(dirname "$CLAUDE_BIN"):$PATH"
fi

# ------------------------------------------------------------- Gemini via Antigravity CLI (Google AI Pro, optional)
AGY_BIN="$(command -v agy || true)"
[ -n "$AGY_BIN" ] || for c in "$HOME/.local/bin/agy" /opt/homebrew/bin/agy; do [ -x "$c" ] && AGY_BIN="$c" && break; done
if [ -z "$AGY_BIN" ]; then
  info "Installing Antigravity CLI (Gemini with your Google AI Pro account)"
  if curl -fsSL https://antigravity.google/cli/install.sh | bash; then
    ok "agy installed — run 'agy' once in Terminal and sign in with your Google AI Pro account"
  else
    warn "Couldn't install agy — the app works without it (Claude Code / Gemini key)"
  fi
else
  ok "agy found — Gemini can write with your Google AI Pro account"
fi

# ------------------------------------------------------------- the Mac app
rm -f "$DIR/ZatLann Studio.command"      # older starter, replaced by the app
info "Building the ZatLann Studio app"
if bash "$DIR/mac/build-app.sh"; then
  ok "ZatLann Studio is in your Applications folder (~/Applications). Opening it now…"
  echo "   Tip: right-click its Dock icon → Options → Keep in Dock"
  open "$HOME/Applications/ZatLann Studio.app"
  exit 0
fi

# ------------------------------------------------------------- fallback: run in this Terminal window
warn "Couldn't build the app — running in this Terminal window instead (close it to stop)"
( for i in $(seq 1 60); do sleep 1; curl -fs "http://localhost:$PORT/health" >/dev/null 2>&1 && { open "http://localhost:$PORT"; break; }; done ) &
ZATLANN_PORT="$PORT" exec bash "$DIR/mac/server.sh"
