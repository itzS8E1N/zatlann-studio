"""Claude for writing, planning and looking at pictures (it can't listen to audio — Whisper does that)."""
import base64
import time

import httpx

from .. import config, settings
from .gemini import parse_json


class ClaudeError(RuntimeError):
    pass


def key():
    return settings.secrets().get("anthropic_key") or config.ANTHROPIC_API_KEY


def model():
    return settings.load().get("claude_model") or config.CLAUDE_MODEL


def available():
    return bool(key())


def generate_text(prompt, media=None, as_json=True, system=None, temperature=0.9):
    content = []
    for m in media or []:
        if isinstance(m, str):
            content.append({"type": "text", "text": m})
        else:
            data, mime = m
            if mime.startswith("image/"):
                content.append({"type": "image", "source": {"type": "base64", "media_type": mime,
                                                            "data": base64.b64encode(data).decode()}})
    content.append({"type": "text", "text": prompt + ("\n\nReply with JSON only." if as_json else "")})
    body = {"model": model(), "max_tokens": 16000, "temperature": temperature,
            "messages": [{"role": "user", "content": content}]}
    if system:
        body["system"] = system
    r = None
    for attempt in range(4):
        try:
            r = httpx.post("https://api.anthropic.com/v1/messages", json=body, timeout=600,
                           headers={"x-api-key": key(), "anthropic-version": "2023-06-01"})
        except httpx.HTTPError as e:
            if attempt == 3:
                raise ClaudeError(f"Claude ကို ချိတ်မရပါ: {e}") from e
            time.sleep(4 * 2 ** attempt)
            continue
        if r.status_code in (429, 500, 502, 503, 529) and attempt < 3:
            time.sleep(min(5 * 2 ** attempt, 40))
            continue
        break
    if r.status_code == 401:
        raise ClaudeError("Claude API key မှားနေတယ် — Settings မှာ ပြန်ထည့်ပါ")
    if r.status_code == 402 or "credit balance" in r.text:
        raise ClaudeError("Claude API credit ကုန်နေတယ် — platform.claude.com မှာ ဖြည့်ပါ")
    if r.status_code >= 400:
        raise ClaudeError(f"Claude {r.status_code}: {r.text[:300]}")
    text = "".join(b.get("text", "") for b in r.json()["content"] if b["type"] == "text")
    return parse_json(text) if as_json else text
