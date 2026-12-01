"""Picks the brain: Gemini (default, handles audio/video) or Claude (text/images)."""
from .. import config
from . import claude, gemini


def ask(prompt, media=None, as_json=True, system=None, mock=None, need_audio=False, temperature=0.9):
    """media: list of str or (bytes, mime). mock: value returned in MOCK_MODE."""
    if config.MOCK_MODE:
        return mock
    has_audio = need_audio or any(not isinstance(m, str) and not m[1].startswith("image/") for m in media or [])
    if config.TEXT_PROVIDER == "claude" and claude.available() and not has_audio:
        return claude.generate_text(prompt, media, as_json, system, temperature)
    return gemini.generate_text(prompt, media, as_json, system, temperature)
