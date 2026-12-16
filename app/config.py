"""Settings, read from environment / .env file."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv():
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def env(name, default=""):
    return os.environ.get(name, default)


DATA_DIR = Path(env("DATA_DIR", str(BASE_DIR / "data")))
JOBS_DIR = DATA_DIR / "jobs"
ASSETS_DIR = DATA_DIR / "assets"          # logo, music
FONTS_DIR = BASE_DIR / "fonts"
STATIC_DIR = BASE_DIR / "static"
for d in (DATA_DIR, JOBS_DIR, ASSETS_DIR):
    d.mkdir(parents=True, exist_ok=True)

APP_PASSWORD = env("APP_PASSWORD", "")
# key for AI agents / bots that call the API (header: X-API-Key)
AGENT_API_KEY = env("AGENT_API_KEY", "")

# Gemini: one or more free/paid keys, comma separated. When one hits its limit (429)
# the next key is used automatically.
GEMINI_API_KEYS = [k.strip() for k in env("GEMINI_API_KEYS", env("GEMINI_API_KEY", "")).split(",") if k.strip()]
ANTHROPIC_API_KEY = env("ANTHROPIC_API_KEY", "")

# Model ids change often — keep them here so they can be updated without code changes.
GEMINI_TEXT_MODEL = env("GEMINI_TEXT_MODEL", "gemini-flash-latest")
GEMINI_TEXT_FALLBACKS = [m.strip() for m in env("GEMINI_TEXT_FALLBACKS", "gemini-3.5-flash,gemini-flash-lite-latest").split(",") if m.strip()]
GEMINI_IMAGE_MODEL = env("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
GEMINI_TTS_MODEL = env("GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
GEMINI_VIDEO_MODEL = env("GEMINI_VIDEO_MODEL", "gemini-omni-1.1-flash")
CLAUDE_MODEL = env("CLAUDE_MODEL", "claude-sonnet-5-5")
# which brain writes scripts/translations: "gemini" or "claude"
TEXT_PROVIDER = env("TEXT_PROVIDER", "gemini")
WHISPER_MODEL = env("WHISPER_MODEL", "small")
WHISPER_THREADS = int(env("WHISPER_THREADS", "2"))
WHISPER_DIR = Path(env("WHISPER_DIR", str(DATA_DIR / "whisper")))

# Optional cookies file (Netscape format) for yt-dlp / TikTok search
COOKIES_FILE = env("COOKIES_FILE", "")

# LOCAL_MODE=1 when running on the user's own Mac (start-mac.sh): no password, only reachable from this computer
LOCAL_MODE = env("LOCAL_MODE", "0") == "1"

# MOCK_MODE=1 runs everything offline with fake AI output (for testing the pipeline)
MOCK_MODE = env("MOCK_MODE", "0") == "1"

# ZatLann Vids Chrome extension id (fixed by the "key" in extension/manifest.json)
VIDS_EXTENSION_ID = env("VIDS_EXTENSION_ID", "mlogkncjbkomenbffpiccmkonkjlnfil")

FONT_NAME = "Noto Sans Myanmar"
OUT_W, OUT_H = 1080, 1920
