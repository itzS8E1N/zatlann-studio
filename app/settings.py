"""User settings: logo, logo position, background music library."""
import json

from . import config

PATH = config.ASSETS_DIR / "settings.json"
MUSIC_DIR = config.ASSETS_DIR / "music"
MUSIC_DIR.mkdir(exist_ok=True)
DEFAULTS = {"logo_pos": "tr", "logo_width": 220, "logo_opacity": 0.92, "default_voice": "nilar",
            "channel_name": "TTKCL'S AI WORLD"}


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
