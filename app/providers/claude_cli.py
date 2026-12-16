"""Claude through the Claude Code app on this computer (`claude -p`).

Uses the Claude subscription the user is signed in with — no API key and no per-use bill.
Only works where Claude Code is installed and signed in (the user's Mac in local mode).
Pictures are written to a temp folder and Claude Code is allowed to read only that folder.
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .. import settings
from .gemini import parse_json


class ClaudeCodeError(RuntimeError):
    pass


EXT = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif"}
# Settings model ids → Claude Code model aliases
ALIAS = {"claude-haiku-5-5": "haiku", "claude-sonnet-5-5": "sonnet", "claude-opus-5-5": "opus"}


def binary():
    found = shutil.which("claude")
    if found:
        return found
    for p in ("~/.claude/local/claude", "~/.local/bin/claude", "/opt/homebrew/bin/claude", "/usr/local/bin/claude"):
        p = os.path.expanduser(p)
        if os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def available():
    return bool(binary())


def model():
    m = settings.load().get("claude_model") or "claude-sonnet-5-5"
    return ALIAS.get(m, m)


def generate_text(prompt, media=None, as_json=True, system=None, temperature=0.9, timeout=900):
    exe = binary()
    if not exe:
        raise ClaudeCodeError("Claude Code မတွေ့ပါ — Mac မှာ Claude Code ထည့်ပြီး sign in လုပ်ပါ")
    with tempfile.TemporaryDirectory(prefix="zatlann-cc-") as tmp:
        texts, pics = [], []
        for i, m in enumerate(media or []):
            if isinstance(m, str):
                texts.append(m)
            elif m[1] in EXT:
                p = Path(tmp) / f"picture_{i + 1:02d}{EXT[m[1]]}"
                p.write_bytes(m[0])
                pics.append(p.name)
        parts = list(texts)
        if pics:
            parts.append("Look at these pictures in the current folder (open each with the Read tool), in order: "
                         + ", ".join(pics))
        parts.append(prompt)
        if as_json:
            parts.append("Reply with the JSON only — no explanation, no code fences.")
        cmd = [exe, "-p", "--output-format", "json", "--model", model(),
               "--allowedTools", "Read", "--disallowedTools", "Bash,Edit,Write,WebFetch,WebSearch"]
        if system:
            cmd += ["--append-system-prompt", system]
        env = dict(os.environ)
        # an API key in the environment would bill the API instead of using the subscription
        env.pop("ANTHROPIC_API_KEY", None)
        try:
            r = subprocess.run(cmd, input="\n\n".join(parts), capture_output=True, text=True,
                               cwd=tmp, timeout=timeout, env=env)
        except subprocess.TimeoutExpired as e:
            raise ClaudeCodeError("Claude Code က အချိန်ကြာလွန်းလို့ ရပ်လိုက်တယ် — ပြန်စမ်းပါ") from e
    out = (r.stdout or "").strip()
    try:
        data = json.loads(out.splitlines()[-1]) if out else {}
    except ValueError:
        data = {}
    if r.returncode != 0 or data.get("is_error") or "result" not in data:
        msg = (data.get("result") or r.stderr or out or "").strip()[:300]
        low = msg.lower()
        if "login" in low or "log in" in low or "authenticat" in low:
            raise ClaudeCodeError("Claude Code က sign in မလုပ်ရသေးပါ — Terminal မှာ `claude` ဖွင့်ပြီး login ဝင်ပါ")
        if "limit" in low or "usage" in low:
            raise ClaudeCodeError("Claude subscription ရဲ့ usage limit ပြည့်နေတယ် — ခဏနေ ပြန်စမ်းပါ")
        raise ClaudeCodeError(f"Claude Code: {msg or 'unknown error'}")
    text = data["result"]
    return parse_json(text) if as_json else text
