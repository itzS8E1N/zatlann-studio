"""Voice list + text-to-speech. Edge voices are free (no key). Gemini voices need a Gemini key."""
import asyncio
import time
import subprocess
from pathlib import Path

from .. import config
from . import gemini

VOICES = [
    # free Microsoft Edge Burmese voices (+ tuned variants)
    {"id": "nilar", "name_en": "Nilar — girl", "name": "နီလာ — မိန်းကလေးသံ", "engine": "edge", "voice": "my-MM-NilarNeural", "rate": "+0%", "pitch": "+0Hz"},
    {"id": "thiha", "name_en": "Thiha — boy", "name": "သီဟ — ယောက်ျားလေးသံ", "engine": "edge", "voice": "my-MM-ThihaNeural", "rate": "+0%", "pitch": "+0Hz"},
    {"id": "nilar_recap", "name_en": "Nilar — fast recap", "name": "နီလာ — Recap မြန်မြန်", "engine": "edge", "voice": "my-MM-NilarNeural", "rate": "+15%", "pitch": "+0Hz"},
    {"id": "thiha_recap", "name_en": "Thiha — fast recap", "name": "သီဟ — Recap မြန်မြန်", "engine": "edge", "voice": "my-MM-ThihaNeural", "rate": "+15%", "pitch": "+0Hz"},
    {"id": "nilar_kid", "name_en": "Nilar — child / cute", "name": "နီလာ — ကလေးသံ/ချစ်စရာ", "engine": "edge", "voice": "my-MM-NilarNeural", "rate": "+5%", "pitch": "+45Hz"},
    {"id": "nilar_old", "name_en": "Nilar — aunt / grandma", "name": "နီလာ — အဒေါ်/အဘွားသံ", "engine": "edge", "voice": "my-MM-NilarNeural", "rate": "-8%", "pitch": "-25Hz"},
    {"id": "thiha_deep", "name_en": "Thiha — deep (uncle / villain)", "name": "သီဟ — အသံနက် (ဦးလေး/လူဆိုး)", "engine": "edge", "voice": "my-MM-ThihaNeural", "rate": "-6%", "pitch": "-30Hz"},
    {"id": "thiha_young", "name_en": "Thiha — young boy", "name": "သီဟ — ကောင်လေးသံ", "engine": "edge", "voice": "my-MM-ThihaNeural", "rate": "+6%", "pitch": "+25Hz"},
    {"id": "thiha_story", "name_en": "Thiha — storyteller (slow)", "name": "သီဟ — ဇာတ်ကြောင်းပြော (နှေး)", "engine": "edge", "voice": "my-MM-ThihaNeural", "rate": "-10%", "pitch": "-10Hz"},
    # Gemini voices (more natural/emotional, need GEMINI_API_KEYS)
    {"id": "g_kore", "name_en": "Gemini Kore — firm woman", "name": "Gemini Kore — မိန်းမ ပြတ်သား", "engine": "gemini", "voice": "Kore"},
    {"id": "g_aoede", "name_en": "Gemini Aoede — soft woman", "name": "Gemini Aoede — မိန်းမ နူးညံ့", "engine": "gemini", "voice": "Aoede"},
    {"id": "g_leda", "name_en": "Gemini Leda — young girl", "name": "Gemini Leda — မိန်းကလေး ငယ်", "engine": "gemini", "voice": "Leda"},
    {"id": "g_zephyr", "name_en": "Gemini Zephyr — bright woman", "name": "Gemini Zephyr — မိန်းမ တက်ကြွ", "engine": "gemini", "voice": "Zephyr"},
    {"id": "g_puck", "name_en": "Gemini Puck — light man", "name": "Gemini Puck — ယောက်ျား ပေါ့ပေါ့ပါးပါး", "engine": "gemini", "voice": "Puck"},
    {"id": "g_charon", "name_en": "Gemini Charon — newsreader man", "name": "Gemini Charon — ယောက်ျား သတင်းကြေညာသံ", "engine": "gemini", "voice": "Charon"},
    {"id": "g_fenrir", "name_en": "Gemini Fenrir — excited man", "name": "Gemini Fenrir — ယောက်ျား စိတ်လှုပ်ရှား", "engine": "gemini", "voice": "Fenrir"},
    {"id": "g_orus", "name_en": "Gemini Orus — strong man", "name": "Gemini Orus — ယောက်ျား ခိုင်မာ", "engine": "gemini", "voice": "Orus"},
]
VOICE_BY_ID = {v["id"]: v for v in VOICES}


def public_list():
    return [dict(v, ready=(v["engine"] == "edge" or gemini.available() or config.MOCK_MODE)) for v in VOICES]


async def _edge(text, v, out):
    import edge_tts
    comm = edge_tts.Communicate(text, v["voice"], rate=v.get("rate", "+0%"), pitch=v.get("pitch", "+0Hz"))
    await comm.save(str(out))


def _mock(text, out):
    dur = max(1.0, len(text) * 0.09)
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    f"sine=frequency=330:duration={dur:.2f}", "-ac", "1", "-ar", "24000", str(out)], check=True)


def speak(text, voice_id, out: Path, style=None):
    """Write speech to `out` (.mp3 for edge, .wav for gemini). Returns the actual path."""
    v = VOICE_BY_ID.get(voice_id) or VOICES[0]
    if config.MOCK_MODE:
        out = out.with_suffix(".wav")
        _mock(text, out)
        return out
    if v["engine"] == "edge":
        out = out.with_suffix(".mp3")
        for attempt in range(3):
            try:
                asyncio.run(_edge(text, v, out))
                return out
            except Exception:
                if attempt == 2:
                    raise
    out = out.with_suffix(".wav")
    try:
        for attempt in range(3):           # free keys allow a few requests a minute — wait instead of switching voice
            try:
                out.write_bytes(gemini.tts(text, v["voice"], style))
                return out
            except gemini.QuotaError as e:
                if attempt == 2 or "day" in str(e).lower():
                    raise
                time.sleep(25 * (attempt + 1))
    except gemini.GeminiError as e:
        # Gemini voices need quota (often none on a free key) — fall back to the free Burmese Edge voice
        sub = "thiha" if v["voice"] in MALE_GEMINI else "nilar"
        _fallbacks.append((voice_id, sub, str(e)[:160]))
        return speak(text, sub, out, style)


MALE_GEMINI = {"Puck", "Charon", "Fenrir", "Orus"}
_fallbacks = []


def pop_fallbacks():
    """Voices that were replaced by a free Edge voice since the last call."""
    out = list(_fallbacks)
    _fallbacks.clear()
    return out


def speak_all(texts, voice_id, path_for, style=None, scratch=None):
    """Speak every line with ONE voice. If the chosen (Gemini) voice fails part-way, all lines are spoken with the
    same stand-in voice, so the voice never changes between lines. path_for(i, voice_id) → cache path (suffix replaced).
    Cached lines are reused. Returns (paths, stand_in_voice_or_None)."""
    def one(i, vid):
        base = Path(path_for(i, vid))
        hits = [h for h in base.parent.glob(base.stem + ".*") if h.stat().st_size > 200]
        if hits:
            return hits[0], None
        pop_fallbacks()
        p = Path(speak(texts[i], vid, base, style=style))
        fb = pop_fallbacks()
        if fb and scratch:                  # don't keep a stand-in voice in the cache of the real one
            tmp = Path(scratch) / f"fb{i:03d}{p.suffix}"
            p.replace(tmp)
            p = tmp
        return p, (fb[0][1] if fb else None)

    paths, used, sub = [], [], None
    for i in range(len(texts)):
        vid = sub or voice_id
        p, fb = one(i, vid)
        if fb and not sub:
            sub = fb
        paths.append(p)
        used.append(fb or vid)
    if sub:                                  # redo the lines that got the real voice before it failed
        for i in range(len(texts)):
            if used[i] != sub:
                paths[i], _ = one(i, sub)
    return paths, sub
