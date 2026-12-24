"""Picks the brain for each request and falls back to the next one when it is busy or out of quota.

ai_provider (Settings):
  "auto"        = Claude Code (subscription) → Gemini via agy (Google AI Pro) → Gemini API → Claude API
  "agy"         = Gemini through Antigravity CLI (Google AI Pro subscription) first
  "claude_code" = Claude Code first, then the others
  "claude"      = Claude API first, then Gemini
  "gemini"      = Gemini only
Requests with audio always go to Gemini (Claude can't listen); normal transcription uses Whisper instead.
"""
from .. import config, settings
from . import agy_cli, claude, claude_cli, gemini

ERRORS = (gemini.GeminiError, claude.ClaudeError, claude_cli.ClaudeCodeError, agy_cli.AgyError)


def order(has_audio=False):
    if has_audio:
        return ["gemini"]
    prov = settings.load().get("ai_provider") or "auto"
    if prov == "gemini":
        return ["gemini"]
    if prov == "claude":
        return ["claude", "gemini", "claude_code", "agy"]
    if prov == "agy":
        return ["agy", "claude_code", "gemini", "claude"]
    return ["claude_code", "agy", "gemini", "claude"]          # auto and claude_code


def usable(who):
    if who == "gemini":
        return bool(config.GEMINI_API_KEYS)
    if who == "claude":
        return claude.available()
    if who == "agy":
        return agy_cli.available()
    return claude_cli.available()


def gemini_ok():
    return bool(config.GEMINI_API_KEYS)


LAST = {"who": None}       # which brain answered the last request (shown in the editor Assistant)
NAMES = {"claude_code": "Claude", "claude": "Claude", "agy": "Gemini", "gemini": "Gemini"}


def ask(prompt, media=None, as_json=True, system=None, mock=None, need_audio=False, temperature=0.9, quick=False,
        prefer=None):
    """media: list of str or (bytes, mime). mock: value returned in MOCK_MODE.
    quick=True: a small helper task (keywords etc.) — fastest brain first, short time limit."""
    if config.MOCK_MODE:
        return mock
    has_audio = need_audio or any(not isinstance(m, str) and not m[1].startswith("image/") for m in media or [])
    last = None
    who_list = order(has_audio)
    if quick and "gemini" in who_list:
        who_list = ["gemini"] + [w for w in who_list if w != "gemini"]
    if prefer in ("claude", "gemini") and not has_audio:      # a brain the user picked goes first
        first = ["claude_code", "claude"] if prefer == "claude" else ["agy", "gemini"]
        who_list = first + [w for w in who_list if w not in first]
    limit = 150 if quick else 900
    for who in who_list:
        if not usable(who):
            continue
        LAST["who"] = NAMES.get(who)
        try:
            if who == "claude_code":
                return claude_cli.generate_text(prompt, media, as_json, system, temperature, timeout=limit)
            if who == "agy":
                return agy_cli.generate_text(prompt, media, as_json, system, temperature, timeout=limit)
            if who == "claude":
                return claude.generate_text(prompt, media, as_json, system, temperature)
            return gemini.generate_text(prompt, media, as_json, system, temperature)
        except ERRORS as e:
            last = e
    if last:
        raise last
    if has_audio:
        raise gemini.GeminiError("ဒီအလုပ်က Gemini key လိုတယ် (အသံနားထောင်ဖို့) — Settings မှာ ထည့်ပါ")
    raise gemini.GeminiError("AI မရှိပါ — Mac မှာ Claude Code ထည့်ပါ၊ ဒါမှမဟုတ် Settings မှာ Gemini/Claude key ထည့်ပါ")
