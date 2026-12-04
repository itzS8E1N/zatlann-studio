"""Picks the brain for each request and falls back to the other one when it is busy or out of quota.

ai_provider (Settings): "auto" = Gemini first, then Claude · "claude" = Claude first, then Gemini · "gemini" = Gemini only.
Requests with audio always go to Gemini (Claude can't listen); normal transcription uses Whisper instead.
"""
from .. import config, settings
from . import claude, gemini


def order(has_audio=False):
    if has_audio:
        return ["gemini"]
    prov = settings.load().get("ai_provider") or "auto"
    if prov == "gemini":
        return ["gemini"]
    if prov == "claude":
        return ["claude", "gemini"] if gemini_ok() else ["claude"]
    return (["gemini", "claude"] if gemini_ok() else ["claude"])


def gemini_ok():
    return bool(config.GEMINI_API_KEYS)


def ask(prompt, media=None, as_json=True, system=None, mock=None, need_audio=False, temperature=0.9):
    """media: list of str or (bytes, mime). mock: value returned in MOCK_MODE."""
    if config.MOCK_MODE:
        return mock
    has_audio = need_audio or any(not isinstance(m, str) and not m[1].startswith("image/") for m in media or [])
    last = None
    for who in order(has_audio):
        if who == "claude" and not claude.available():
            continue
        try:
            if who == "claude":
                return claude.generate_text(prompt, media, as_json, system, temperature)
            return gemini.generate_text(prompt, media, as_json, system, temperature)
        except (gemini.GeminiError, claude.ClaudeError) as e:
            last = e
    if last:
        raise last
    raise gemini.GeminiError("AI key မရှိပါ — Settings မှာ Gemini သို့ Claude key ထည့်ပါ")
