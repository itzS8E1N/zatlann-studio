"""User settings: logo, logo position, background music library."""
import json

from . import config

PATH = config.ASSETS_DIR / "settings.json"
MUSIC_DIR = config.ASSETS_DIR / "music"
MUSIC_DIR.mkdir(exist_ok=True)
DEFAULTS = {"logo_pos": "tr", "logo_width": 220, "logo_opacity": 0.92, "default_voice": "nilar",
            "channel_name": "TTKCL'S AI WORLD",
            # AI: "auto" = Gemini first, Claude if Gemini is busy/out of quota; "claude" = Claude first; "gemini" = Gemini only
            "ai_provider": "auto", "claude_model": "claude-sonnet-5-5",
            # speech-to-text: "whisper" (free, on this server) or "gemini"
            "transcriber": "whisper", "whisper_model": "small"}
SECRETS = config.DATA_DIR / "secrets.json"


def load():
    d = dict(DEFAULTS)
    if PATH.exists():
        d.update(json.loads(PATH.read_text(encoding="utf-8")))
    return d


def save(new):
    d = load()
    d.update({k: v for k, v in new.items() if k in DEFAULTS})
    PATH.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def logo_path():
    p = config.ASSETS_DIR / "logo.png"
    return p if p.exists() else None


def music_list():
    return sorted(p.name for p in MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".m4a", ".wav", ".ogg"))


def music_path(name):
    p = MUSIC_DIR / name
    return p if name and p.exists() and p.parent == MUSIC_DIR else None


def secrets():
    try:
        return json.loads(SECRETS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def set_secret(key, value):
    d = secrets()
    if value:
        d[key] = value
    else:
        d.pop(key, None)
    SECRETS.write_text(json.dumps(d), encoding="utf-8")
    try:
        SECRETS.chmod(0o600)
    except OSError:
        pass
