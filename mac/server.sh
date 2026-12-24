#!/usr/bin/env bash
# Runs the ZatLann server for the Mac app (started by "ZatLann Studio.app", output goes to data/server.log).
set -uo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"
PORT="${ZATLANN_PORT:-8765}"
export PATH="$HOME/.local/bin:$HOME/.claude/local:/opt/homebrew/bin:/usr/local/bin:$PATH"

# subtitles need ffmpeg with libass; Homebrew's plain "ffmpeg" no longer has it → use "ffmpeg-full" (put first on PATH)
export PATH="/opt/homebrew/opt/ffmpeg-full/bin:/usr/local/opt/ffmpeg-full/bin:$PATH"

echo "== $(date '+%Y-%m-%d %H:%M') starting ZatLann Studio"
echo "Checking for updates…"
git pull --ff-only -q 2>/dev/null && echo "Up to date" || echo "Couldn't update — using the version you have"

if [ ! -x .venv/bin/python ]; then
  echo "Python packages are missing — run start-mac.sh in Terminal once"; exit 1
fi
STAMP=.venv/.req-$(shasum requirements.txt | cut -c1-12)
if [ ! -f "$STAMP" ]; then
  echo "Installing new Python packages (a few minutes)…"
  .venv/bin/pip install -q -r requirements.txt && rm -f .venv/.req-* && touch "$STAMP"
fi
( .venv/bin/pip install -q -U yt-dlp >/dev/null 2>&1 & )   # TikTok/YouTube change often; don't wait for it

export LOCAL_MODE=1 APP_PASSWORD="" COOKIE_SECURE=0 DATA_DIR="$DIR/data"
export WHISPER_THREADS="$(sysctl -n hw.perflevel0.physicalcpu 2>/dev/null || sysctl -n hw.physicalcpu 2>/dev/null || echo 4)"
if ! ffmpeg -hide_banner -filters 2>/dev/null | grep -q " ass "; then
  echo "ffmpeg has no subtitle support — installing ffmpeg-full in the background (one time)…"
  ( HOMEBREW_NO_AUTO_UPDATE=1 brew install ffmpeg-full >>"$DIR/data/brew-ffmpeg.log" 2>&1 & )
fi
# Demucs splits voices from background music (big: PyTorch) — install once in the background
if ! .venv/bin/python -c "import demucs" 2>/dev/null; then
  echo "Installing Demucs (voice / music splitter) in the background (one time)…"
  ( .venv/bin/pip install -q "demucs==4.0.1" "torch<2.9" "torchaudio<2.9" soundfile >>"$DIR/data/pip-demucs.log" 2>&1 & )
fi
unset ANTHROPIC_API_KEY   # Claude Code should use the Claude subscription, not API credit
command -v claude >/dev/null && echo "Claude Code: $(command -v claude)" || echo "Claude Code not found — AI writing needs it (or a Gemini key)"
echo "Starting the studio…"
exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port "$PORT" --log-level warning
