"""Gemini through Google's Antigravity CLI on this computer (`agy -p`).

Antigravity CLI replaced Gemini CLI for Google AI Pro / Ultra accounts in June 2026.
It uses the Google account the user signed in with (run `agy` once in Terminal) — no API key
and no per-use bill, within the subscription's limits.
Pictures are written to a temp folder that is also the working folder, and the prompt asks
the agent to look at them there.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .. import settings
from .gemini import parse_json


class AgyError(RuntimeError):
    pass


EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}


def binary():
    found = shutil.which("agy")
    if found:
        return found
    for p in ("~/.local/bin/agy", "/opt/homebrew/bin/agy", "/usr/local/bin/agy"):
        p = os.path.expanduser(p)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def available():
    return bool(binary())


def model():
    return (settings.load().get("agy_model") or "").strip()


def generate_text(prompt, media=None, as_json=True, system=None, temperature=0.9, timeout=900):
    exe = binary()
    if not exe:
        raise AgyError("Antigravity CLI (agy) မတွေ့ပါ — Settings မှာ ထည့်နည်း ကြည့်ပါ")
    with tempfile.TemporaryDirectory(prefix="zatlann-agy-") as tmp:
        texts, pics = [], []
        for i, m in enumerate(media or []):
            if isinstance(m, str):
                texts.append(m)
            elif m[1] in EXT:
                p = Path(tmp) / f"picture_{i + 1:02d}{EXT[m[1]]}"
                p.write_bytes(m[0])
                pics.append(p.name)
        parts = []
        if system:
            parts.append(system)
        parts += texts
        if pics:
            parts.append("Look at these pictures in the current folder, in order: " + ", ".join(pics))
        parts.append(prompt)
        parts.append("Do not create, change or run anything. Just answer.")
        if as_json:
            parts.append("Reply with the JSON only — no explanation, no code fences.")
        cmd = [exe, "-p", "\n\n".join(parts), "--output-format", "json", "--sandbox",
               "--print-timeout", f"{int(timeout)}s"]
        if model():
            cmd += ["--model", model()]
        env = dict(os.environ)
        # an API key in the environment would bypass the signed-in Google AI Pro account
        for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEYS"):
            env.pop(k, None)
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, cwd=tmp, timeout=timeout + 30,
                               env=env, stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired as e:
            raise AgyError("Gemini (agy) က အချိန်ကြာလွန်းလို့ ရပ်လိုက်တယ် — ပြန်စမ်းပါ") from e
    out = (r.stdout or "").strip()
    data = {}
    for line in reversed(out.splitlines()):
        try:
            data = json.loads(line)
            break
        except ValueError:
            continue
    if r.returncode != 0 or data.get("status") not in (None, "SUCCESS") or not data.get("response"):
        msg = (data.get("error") or r.stderr or out or "").strip()[:300]
        low = msg.lower()
        if "auth" in low or "sign in" in low or "login" in low:
            raise AgyError("Gemini (agy) က sign in မလုပ်ရသေးပါ — Terminal မှာ `agy` ဖွင့်ပြီး Google account နဲ့ login ဝင်ပါ")
        if "quota" in low or "limit" in low or "429" in low or "exhausted" in low:
            raise AgyError("Google AI Pro ရဲ့ limit ပြည့်နေတယ် — ခဏနေ ပြန်စမ်းပါ")
        if "model" in low and ("unknown" in low or "not found" in low):
            raise AgyError(f"Gemini model နာမည် မှားနေတယ် — Settings မှာ ပြင်ပါ ({msg})")
        raise AgyError(f"Gemini (agy): {msg or 'unknown error'}")
    text = data["response"]
    return parse_json(text) if as_json else text
