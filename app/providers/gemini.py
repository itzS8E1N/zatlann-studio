"""Gemini REST client (text, vision, audio understanding, image, TTS, video).

Talks to the REST API directly so model/format changes only need config edits.
Rotates through several API keys: when one key hits its limit (HTTP 429 / quota),
the next key is tried automatically.
"""
import base64
import json
import re
import threading
import time

import httpx

from .. import config

BASE = "https://generativelanguage.googleapis.com/v1beta"
_lock = threading.Lock()
_key_idx = 0
_tts_variant = {"i": 0}


class GeminiError(RuntimeError):
    pass


class BusyError(GeminiError):
    """Model overloaded (5xx) after all retries."""


class QuotaError(GeminiError):
    pass


def available():
    return bool(config.GEMINI_API_KEYS)


def _keys_in_order():
    keys = config.GEMINI_API_KEYS
    if not keys:
        raise GeminiError("Gemini API key မထည့်ရသေးပါ (.env ထဲ GEMINI_API_KEYS)")
    with _lock:
        start = _key_idx
    return [(start + i) % len(keys) for i in range(len(keys))]


def _request(method, path, body=None, timeout=300, raw_url=None, tries=5):
    """Send a request, rotating keys on quota errors. Returns parsed JSON (or bytes for raw_url)."""
    global _key_idx
    last = None
    for idx in _keys_in_order():
        key = config.GEMINI_API_KEYS[idx]
        url = raw_url or f"{BASE}/{path}"
        for attempt in range(tries):
            try:
                r = httpx.request(method, url, json=body, timeout=timeout,
                                  headers={"x-goog-api-key": key}, follow_redirects=True)
            except httpx.HTTPError as e:
                last = GeminiError(f"network: {e}")
                time.sleep(2 * (attempt + 1))
                continue
            if r.status_code == 429 or (r.status_code == 403 and "quota" in r.text.lower()):
                last = QuotaError(f"Gemini key #{idx + 1} ရဲ့ quota ပြည့်နေတယ် — ခဏနေ ပြန်စမ်းပါ (သို့) Google AI Studio မှာ billing ဖွင့်ပါ")
                break  # next key
            if r.status_code >= 500:
                last = BusyError(f"Gemini server အလုပ်များနေတယ် ({r.status_code})")
                if attempt < tries - 1:
                    time.sleep(min(4 * 2 ** attempt, 40))  # 4, 8, 16, 32 s
                continue
            if r.status_code >= 400:
                raise GeminiError(f"{r.status_code}: {r.text[:500]}")
            with _lock:
                _key_idx = idx
            return r.content if raw_url else r.json()
    raise last or GeminiError("unknown error")


def _parts_from_media(media):
    parts = []
    for m in media or []:
        if isinstance(m, str):
            parts.append({"text": m})
        else:
            data, mime = m
            parts.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode()}})
    return parts


def _first_text(resp):
    out = []
    for c in resp.get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            if "text" in p and not p.get("thought"):
                out.append(p["text"])
    if not out:
        fb = resp.get("promptFeedback") or resp.get("candidates", [{}])[0].get("finishReason")
        raise GeminiError(f"Gemini မှ စာမပြန်ပါ ({fb})")
    return "".join(out)


def parse_json(text):
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", t, re.S)
        if m:
            return json.loads(m.group(1))
        raise


def generate_text(prompt, media=None, as_json=True, system=None, temperature=0.9):
    parts = _parts_from_media(media) + [{"text": prompt}]
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"temperature": temperature}}
    if as_json:
        body["generationConfig"]["responseMimeType"] = "application/json"
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    models = [config.GEMINI_TEXT_MODEL] + [m for m in config.GEMINI_TEXT_FALLBACKS if m != config.GEMINI_TEXT_MODEL]
    resp, err = None, None
    for i, model in enumerate(models):
        try:
            resp = _request("POST", f"models/{model}:generateContent", body, tries=5 if i == 0 else 3)
            break
        except BusyError as e:          # overloaded → try the next model
            err = e
        except GeminiError as e:
            if "404" in str(e)[:5] and i:  # fallback name not available → skip it
                err = err or e
                continue
            raise
    if resp is None:
        raise BusyError("Gemini model တွေ အကုန် အလုပ်များနေတယ် — ခဏနေ 'ပြန်စမ်း' နှိပ်ပါ") from err
    text = _first_text(resp)
    return parse_json(text) if as_json else text


def generate_image(prompt, refs=None, aspect="9:16"):
    """refs: list of (bytes, mime). Returns (bytes, mime)."""
    parts = _parts_from_media(refs) + [{"text": prompt}]
    body = {"contents": [{"role": "user", "parts": parts}],
            "generationConfig": {"responseModalities": ["IMAGE", "TEXT"],
                                 "imageConfig": {"aspectRatio": aspect}}}
    try:
        resp = _request("POST", f"models/{config.GEMINI_IMAGE_MODEL}:generateContent", body)
    except GeminiError as e:
        if "imageConfig" in str(e) or "aspect" in str(e).lower():
            body["generationConfig"].pop("imageConfig")
            resp = _request("POST", f"models/{config.GEMINI_IMAGE_MODEL}:generateContent", body)
        else:
            raise
    for c in resp.get("candidates", []):
        for p in c.get("content", {}).get("parts", []):
            d = p.get("inlineData") or p.get("inline_data")
            if d and d.get("mimeType", d.get("mime_type", "")).startswith("image/"):
                return base64.b64decode(d["data"]), d.get("mimeType", d.get("mime_type"))
    raise GeminiError("ပုံ မထွက်ပါ — prompt ကို policy လွတ်အောင် ပြင်ကြည့်ပါ")


def _pcm_to_wav(pcm, rate=24000):
    import struct
    hdr = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " + struct.pack(
        "<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(pcm))
    return hdr + pcm


def tts(text, voice="Kore", style=None):
    """Returns WAV bytes. Tries the newer and older request formats."""
    variants = []
    # newer (3.8) format
    variants.append({"contents": [{"role": "user", "parts": [dict({"text": text}, **({"speechMetadata": {"style": style}} if style else {}))]}],
                     "generationConfig": {"responseModalities": ["AUDIO"],
                                          "speechConfig": {"voiceConfig": {"voice": voice}}}})
    # older format
    # (no "style: text" prefix here — the model read the style words out loud)
    variants.append({"contents": [{"role": "user", "parts": [{"text": text}]}],
                     "generationConfig": {"responseModalities": ["AUDIO"],
                                          "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}})
    order = [_tts_variant["i"]] + [i for i in range(len(variants)) if i != _tts_variant["i"]]
    err = None
    for i in order:
        try:
            resp = _request("POST", f"models/{config.GEMINI_TTS_MODEL}:generateContent", variants[i])
        except QuotaError:
            raise
        except GeminiError as e:
            err = e
            continue
        _tts_variant["i"] = i
        for c in resp.get("candidates", []):
            for p in c.get("content", {}).get("parts", []):
                d = p.get("inlineData") or p.get("inline_data")
                if d:
                    data = base64.b64decode(d["data"])
                    if data[:4] == b"RIFF":
                        return data
                    m = re.search(r"rate=(\d+)", d.get("mimeType", ""))
                    return _pcm_to_wav(data, int(m.group(1)) if m else 24000)
        err = GeminiError("TTS အသံ မထွက်ပါ")
    raise err


def _find_video(obj):
    """Search an API response for video data (base64) or a downloadable uri."""
    if isinstance(obj, dict):
        mime = obj.get("mime_type") or obj.get("mimeType") or ""
        if (mime.startswith("video/") or obj.get("type") == "video") and (obj.get("data") or obj.get("uri")):
            return obj
        for v in obj.values():
            f = _find_video(v)
            if f:
                return f
    elif isinstance(obj, list):
        for v in obj:
            f = _find_video(v)
            if f:
                return f
    return None


def generate_video(image_bytes, prompt, mime="image/png", aspect="9:16", progress=None):
    """Image → animated clip with Gemini Omni Flash (Interactions API). Returns mp4 bytes."""
    body = {
        "model": config.GEMINI_VIDEO_MODEL,
        "input": [
            {"type": "image", "data": base64.b64encode(image_bytes).decode(), "mime_type": mime},
            {"type": "text", "text": prompt},
        ],
        "response_format": {"type": "video", "aspect_ratio": aspect},
    }
    resp = _request("POST", "interactions", body, timeout=900)
    t0 = time.time()
    while True:
        v = _find_video(resp)
        if v:
            if v.get("data"):
                return base64.b64decode(v["data"])
            return _request("GET", "", raw_url=v["uri"])
        status = resp.get("status", "")
        if status in ("failed", "cancelled", "incomplete") or resp.get("error"):
            raise GeminiError(f"video မထွက်ပါ: {json.dumps(resp.get('error') or status)[:300]} — prompt ကို policy လွတ်အောင် ပြင်ပါ")
        if time.time() - t0 > 900:
            raise GeminiError("video ထုတ်တာ ၁၅ မိနစ်ကျော်သွားလို့ ရပ်လိုက်တယ်")
        if not resp.get("id"):
            raise GeminiError(f"မမျှော်လင့်တဲ့ response: {json.dumps(resp)[:300]}")
        if progress:
            progress(f"video ထုတ်နေဆဲ... {int(time.time() - t0)}s")
        time.sleep(10)
        resp = _request("GET", f"interactions/{resp['id']}")
