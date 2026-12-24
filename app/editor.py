"""Video editor: what can be edited, saving edits, and the AI editing assistant."""
import base64
import binascii
import json
import re
import uuid

from . import prompts, settings
from .providers import llm, tts

STYLES = ["classic", "yellow", "box"]
LOGO_POS = ["tl", "tr", "bl", "br"]


def schema():
    """key → (type, rule, description). Used to validate edits from the page and from the assistant."""
    return {
        "subtitles": ("bool", None, "show subtitles"),
        "font_size": ("int", (36, 120), "subtitle size (default 62)"),
        "sub_style": ("enum", STYLES, "classic = white with outline, yellow = yellow with outline, box = white on dark box"),
        "sub_color": ("color", None, "subtitle text colour '#RRGGBB' ('' = style default)"),
        "sub_animate": ("bool", None, "pop-in animation for subtitles"),
        "sub_template": ("enum", ["", "pop", "karaoke", "words", "bounce", "none"],
                         "caption animation: pop = whole line pops in, karaoke = colour sweeps word by word, words = words appear one by one, bounce = the spoken word is highlighted, none"),
        "sub_margin": ("margin", (60, 1500), "subtitle height from the bottom in px of a 1080x1920 frame, or 'auto'"),
        "hook_title": ("bool", None, "big title at the top in the first seconds"),
        "hook_color": ("color", None, "hook title colour '#RRGGBB'"),
        "hook_seconds": ("float", (1, 10), "how long the hook title shows"),
        "blur_text": ("bool", None, "blur the boxes over the original video's text"),
        "voice": ("enum", [v["id"] for v in tts.VOICES], "narration voice id"),
        "orig_volume": ("float", (0, 1), "original video sound volume (0 = mute)"),
        "music": ("enum", [""] + settings.music_list(), "background music file ('' = none)"),
        "music_volume": ("float", (0, 0.6), "background music volume"),
        "duck": ("bool", None, "lower music/original sound while the narrator speaks"),
        "logo": ("bool", None, "show channel logo"),
        "logo_pos": ("enum", LOGO_POS, "logo corner: tl, tr, bl, br"),
        "logo_width": ("int", (80, 520), "logo width px"),
        "logo_opacity": ("float", (0.2, 1), "logo opacity"),
        "trim_start": ("float", (0, 36000), "cut this many seconds from the start of the export"),
        "trim_end": ("float", (0, 36000), "end the export at this second (0 = full length)"),
    }


def clean_value(key, value):
    sch = schema().get(key)
    if not sch:
        raise ValueError(key)
    kind, rule, _ = sch
    if kind == "bool":
        return bool(value) if not isinstance(value, str) else value.lower() in ("1", "true", "yes", "on")
    if kind == "int":
        return int(max(rule[0], min(rule[1], round(float(value)))))
    if kind == "float":
        return round(max(rule[0], min(rule[1], float(value))), 3)
    if kind == "enum":
        if value not in rule:
            raise ValueError(f"{key}={value}")
        return value
    if kind == "color":
        v = str(value or "").strip()
        if v and not re.fullmatch(r"#?[0-9a-fA-F]{6}", v):
            raise ValueError(f"{key}={value}")
        return ("#" + v.lstrip("#").upper()) if v else ""
    if kind == "margin":
        if value in (None, "", "auto"):
            return "auto"
        return int(max(rule[0], min(rule[1], float(value))))
    raise ValueError(key)


def _num(v, lo=0.0, hi=36000.0):
    return round(max(lo, min(hi, float(v))), 2)


def clean_segments(segs):
    out = []
    for x in segs or []:
        t = str(x.get("text", "")).strip()
        if not t:
            continue
        a = _num(x.get("start", 0))
        b = _num(x.get("end", a + 2))
        out.append({"start": a, "end": max(a + 0.3, b), "text": t[:400]})
    return sorted(out, key=lambda x: x["start"])


def clean_regions(regs):
    out = []
    for g in regs or []:
        try:
            x, y = _num(g["x"], 0, 1), _num(g["y"], 0, 1)
            w, h = _num(g["w"], 0.01, 1 - x if x < 0.99 else 0.01), _num(g["h"], 0.01, 1 - y if y < 0.99 else 0.01)
            a = _num(g.get("start", 0)); b = _num(g.get("end", 36000))
        except (KeyError, TypeError, ValueError):
            continue
        out.append({"x": x, "y": y, "w": w, "h": h, "start": a, "end": max(a + 0.1, b),
                    "kind": str(g.get("kind", "manual"))[:20], "text": str(g.get("text", ""))[:80]})
    return out


def clean_overlays(items):
    from .pipeline.media import OVERLAY_ANIMS, OVERLAY_KINDS
    out = []
    for ov in items or []:
        if not isinstance(ov, dict) or ov.get("kind") not in OVERLAY_KINDS:
            continue
        try:
            a = max(0.0, float(ov.get("start", 0)))
            b = max(a + 0.2, float(ov.get("end", a + 2)))
            c = {"id": str(ov.get("id") or uuid.uuid4().hex[:8])[:12], "kind": ov["kind"], "start": round(a, 2), "end": round(b, 2),
                 "x": round(min(1, max(0, float(ov.get("x", 0.5)))), 4), "y": round(min(1, max(0, float(ov.get("y", 0.5)))), 4),
                 "w": round(min(1, max(0.03, float(ov.get("w", 0.3)))), 4), "h": round(min(1, max(0.02, float(ov.get("h", 0.12)))), 4),
                 "rot": round(float(ov.get("rot", 0)) % 360, 1),
                 "anim": ov.get("anim") if ov.get("anim") in OVERLAY_ANIMS else "pop",
                 "color": clean_value("sub_color", ov.get("color") or "") or ""}
        except (TypeError, ValueError):
            continue
        if c["kind"] == "text":
            c["text"] = str(ov.get("text") or "")[:200]
            c["size"] = int(min(200, max(30, float(ov.get("size", 80)))))
            c["boxed"] = bool(ov.get("boxed"))
        else:
            c["thick"] = int(min(40, max(6, float(ov.get("thick", 12)))))
        out.append(c)
        if len(out) >= 120:
            break
    return out


def save(job, data):
    """data: {segments?, regions?, options?, title?, clips?, overlays?}. Marks the voice as outdated if spoken text/timing changed."""
    durs = {}
    if "clips" in data:
        from .pipeline import edl, media
        st0 = job.load()["result"]
        durs["self"] = (st0.get("probe") or {}).get("duration")
        ms = edl.movie_source(job)
        durs["movie"] = media.probe(ms)["duration"] if ms else None

    def f(s):
        r, o = s["result"], s["options"]
        script = r.setdefault("script", {})
        if "segments" in data:
            new = clean_segments(data["segments"])
            old = [(x["text"], round(x["start"], 2)) for x in script.get("segments", [])]
            if [(x["text"], round(x["start"], 2)) for x in new] != old:
                r["voice_dirty"] = True
            script["segments"] = new
        if "regions" in data:
            r["regions"] = clean_regions(data["regions"])
        if "clips" in data:
            from .pipeline import edl
            r["clips"] = edl.clean(data["clips"], durs.get("self"), durs.get("movie"))
        if "overlays" in data:
            r["overlays"] = clean_overlays(data["overlays"])
        if "title" in data:
            script["title_my"] = str(data["title"] or "")[:200]
        if "caption" in data:
            script["caption"] = str(data["caption"] or "")[:2200]
        if "thumb" in data:
            u = str(data["thumb"] or "")
            if u == "" or (u.startswith("/files/") and ".." not in u):
                r["post_thumb"] = u
        for k, v in (data.get("options") or {}).items():
            try:
                v = clean_value(k, v)
            except (ValueError, TypeError):
                continue
            if k == "voice" and v != o.get("voice"):
                r["voice_dirty"] = True
            o[k] = v
        if r.get("final"):
            r["final_stale"] = True
    job.mutate(f)
    return job.load()


def _state_text(state):
    segs = [{"i": i, "start": round(x["start"], 2), "end": round(x["end"], 2), "text": x["text"]}
            for i, x in enumerate(state.get("segments", []))]
    regs = [{"i": i, **{k: round(g[k], 3) for k in ("x", "y", "w", "h", "start", "end") if k in g}}
            for i, g in enumerate(state.get("regions", []))]
    opts = {k: state.get("options", {}).get(k) for k in schema()}
    clips, t = [], 0.0
    for i, c in enumerate(state.get("clips") or []):
        try:
            d = (float(c["out"]) - float(c["in"])) / float(c.get("speed") or 1)
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            continue
        clips.append({"i": i, "start": round(t, 2), "end": round(t + d, 2), "footage": c.get("src"), "speed": c.get("speed"),
                      "zoom": c.get("zoom"), "trans": c.get("trans")})
        t += d
    ovs = [{"i": i, **{k: o.get(k) for k in ("kind", "start", "end", "x", "y", "w", "h", "rot", "color", "anim", "text") if o.get(k) is not None}}
           for i, o in enumerate(state.get("overlays") or [])]
    return json.dumps({"duration": state.get("duration"), "title": state.get("title", ""),
                       "post_caption": state.get("caption", ""), "settings": opts,
                       "lines": segs, "blur_boxes": regs, "clips": clips, "overlays": ovs}, ensure_ascii=False)


def _keys_text():
    out = []
    for k, (kind, rule, desc) in schema().items():
        r = f" one of {rule}" if kind == "enum" else f" {rule[0]}–{rule[1]}" if isinstance(rule, tuple) else ""
        out.append(f"- {k} ({kind}{r}): {desc}")
    return "\n".join(out)


def validate_ops(ops, n_lines, n_regions, n_ovs=0, n_clips=0):
    good = []
    for op in ops or []:
        if not isinstance(op, dict):
            continue
        t = op.get("op")
        try:
            if t == "set":
                good.append({"op": "set", "key": op["key"], "value": clean_value(op["key"], op.get("value"))})
            elif t == "text" and 0 <= int(op["i"]) < n_lines and str(op.get("text", "")).strip():
                good.append({"op": "text", "i": int(op["i"]), "text": str(op["text"]).strip()[:400]})
            elif t == "time" and 0 <= int(op["i"]) < n_lines:
                a = _num(op["start"]); good.append({"op": "time", "i": int(op["i"]), "start": a, "end": max(a + 0.3, _num(op["end"]))})
            elif t == "delete" and 0 <= int(op["i"]) < n_lines:
                good.append({"op": "delete", "i": int(op["i"])})
            elif t == "insert" and str(op.get("text", "")).strip():
                a = _num(op.get("start", 0))
                good.append({"op": "insert", "after": max(-1, min(n_lines - 1, int(op.get("after", -1)))),
                             "start": a, "end": max(a + 0.3, _num(op.get("end", a + 2))), "text": str(op["text"]).strip()[:400]})
            elif t == "title":
                good.append({"op": "title", "text": str(op.get("text", ""))[:200]})
            elif t == "caption" and str(op.get("text", "")).strip():
                good.append({"op": "caption", "text": str(op["text"]).strip()[:2200]})
            elif t == "blur_add":
                g = clean_regions([op])
                if g:
                    good.append({"op": "blur_add", **{k: g[0][k] for k in ("x", "y", "w", "h", "start", "end")}})
            elif t == "blur_set" and 0 <= int(op["i"]) < n_regions:
                ch = {k: _num(op[k], 0, 1 if k in "xywh" else 36000) for k in ("x", "y", "w", "h", "start", "end") if k in op}
                good.append({"op": "blur_set", "i": int(op["i"]), **ch})
            elif t == "blur_delete" and 0 <= int(op["i"]) < n_regions:
                good.append({"op": "blur_delete", "i": int(op["i"])})
            elif t == "overlay_add":
                g = clean_overlays([{**op, "start": op.get("start", 0), "end": op.get("end", _num(op.get("start", 0)) + 3)}])
                if g:
                    good.append({"op": "overlay_add", **{k: v for k, v in g[0].items() if k != "id"}})
            elif t == "overlay_set" and 0 <= int(op["i"]) < n_ovs:
                ch = {k: op[k] for k in ("kind", "start", "end", "x", "y", "w", "h", "rot", "color", "anim", "text", "size", "boxed", "thick") if k in op}
                good.append({"op": "overlay_set", "i": int(op["i"]), **ch})
            elif t == "overlay_delete" and 0 <= int(op["i"]) < n_ovs:
                good.append({"op": "overlay_delete", "i": int(op["i"])})
            elif t == "clip_set" and 0 <= int(op["i"]) < n_clips:
                from .pipeline import edl
                ch = {}
                if "speed" in op:
                    ch["speed"] = round(max(0.25, min(4.0, float(op["speed"]))), 3)
                if op.get("zoom") in edl.ZOOMS:
                    ch["zoom"] = op["zoom"]
                if op.get("trans") in edl.TRANS:
                    ch["trans"] = op["trans"]
                if "vol" in op:
                    ch["vol"] = round(max(0.0, min(2.0, float(op["vol"]))), 3)
                if ch:
                    good.append({"op": "clip_set", "i": int(op["i"]), **ch})
        except (KeyError, TypeError, ValueError):
            continue
    return good


def _mock_assist(message, state):
    """Offline answer for tests: understands a few simple phrases."""
    m = message.lower()
    fs = int(state.get("options", {}).get("font_size") or 62)
    ops = []
    if any(w in m for w in ("big", "ကြီး")):
        ops.append({"op": "set", "key": "font_size", "value": fs + 14})
    if any(w in m for w in ("yellow", "ဝါ")):
        ops.append({"op": "set", "key": "sub_style", "value": "yellow"})
    if any(w in m for w in ("music", "သီချင်း")):
        ops.append({"op": "set", "key": "music_volume", "value": 0.2})
    if any(w in m for w in ("rewrite", "ပြန်ရေး")) and state.get("segments"):
        ops.append({"op": "text", "i": 0, "text": state["segments"][0]["text"] + " 🔥"})
    if "arrow" in m or "မြှား" in m:
        ops.append({"op": "overlay_add", "kind": "arrow", "start": 0, "end": 3, "x": 0.4, "y": 0.4, "w": 0.28, "rot": -30, "color": "#FFD43B", "anim": "pop"})
    if "slow" in m or "နှေး" in m:
        ops.append({"op": "clip_set", "i": 0, "speed": 0.5})
    if "caption" in m or "hashtag" in m:
        ops.append({"op": "caption", "text": "ဒီဇာတ်ကား အဆုံးကို မြင်ရင် အံ့သြသွားမယ် 😱 #movierecap #ရုပ်ရှင် #fyp #myanmar #viral"})
    if any(w in m for w in ("logo",)):
        ops.append({"op": "set", "key": "logo_pos", "value": "tl"})
    reply = "ပြင်ပေးလိုက်ပြီ ✨" if ops else "ဘာကို ပြင်ချင်လဲ နည်းနည်း ထပ်ပြောပြပေးပါ"
    return {"reply": reply, "ops": ops}


def _point_text(point):
    """Where the user clicked on the preview, in words the AI can use."""
    if not isinstance(point, dict):
        return ""
    try:
        t, x, y = float(point.get("t", 0)), float(point.get("x", 0)), float(point.get("y", 0))
    except (TypeError, ValueError):
        return ""
    out = [f"The user CLICKED ON THE PREVIEW at {t:.1f}s, at x={x:.2f}, y={y:.2f} of the 9:16 output frame"
           " (0,0 = top-left). \"this / here / it / ဒါ / ဒီနေရာ\" means that spot."]
    src = point.get("src")
    if isinstance(src, dict):
        try:
            out.append(f"In SOURCE video coordinates (used by blur boxes) that is x={float(src['x']):.3f}, y={float(src['y']):.3f}.")
        except (KeyError, TypeError, ValueError):
            pass
    target = str(point.get("target") or "")[:200]
    if target:
        out.append(f"Under the click: {target}.")
    out.append("A picture of that frame is attached when available; the red ring marks the click.")
    return "\n".join(out)


def _frame_bytes(frame):
    if not isinstance(frame, str) or not frame.startswith("data:image/jpeg;base64,"):
        return None
    try:
        raw = base64.b64decode(frame.split(",", 1)[1], validate=True)
    except (ValueError, binascii.Error):
        return None
    return raw if len(raw) <= 900_000 else None


def assist(message, state, history=None, point=None, frame=None, brain=None):
    hist = "\n".join(f"{'User' if h.get('role') == 'user' else 'Assistant'}: {h.get('text', '')}" for h in (history or [])[-8:]) or "(none)"
    pt = _point_text(point)
    prompt = prompts.EDIT_ASSIST.format(state=_state_text(state), keys=_keys_text(), history=hist,
                                        message=(pt + "\n\n" + message) if pt else message,
                                        style=prompts.BURMESE_STYLE)
    pic = _frame_bytes(frame) if pt else None
    media = [(pic, "image/jpeg")] if pic else None
    res = llm.ask(prompt, media=media, mock=_mock_assist(message, state), temperature=0.4, prefer=brain) or {}
    ops = validate_ops(res.get("ops"), len(state.get("segments", [])), len(state.get("regions", [])),
                       len(state.get("overlays") or []), len(state.get("clips") or []))
    return {"reply": str(res.get("reply") or "")[:600], "ops": ops, "by": llm.LAST.get("who")}
