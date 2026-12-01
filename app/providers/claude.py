"""Optional: Claude for writing scripts / translation (text only)."""
import base64

import httpx

from .. import config
from .gemini import parse_json


def available():
    return bool(config.ANTHROPIC_API_KEY)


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
    body = {"model": config.CLAUDE_MODEL, "max_tokens": 16000, "temperature": temperature,
            "messages": [{"role": "user", "content": content}]}
    if system:
        body["system"] = system
    r = httpx.post("https://api.anthropic.com/v1/messages", json=body, timeout=600,
                   headers={"x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"})
    if r.status_code >= 400:
        raise RuntimeError(f"Claude {r.status_code}: {r.text[:400]}")
    text = "".join(b.get("text", "") for b in r.json()["content"] if b["type"] == "text")
    return parse_json(text) if as_json else text
