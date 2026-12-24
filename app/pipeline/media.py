"""ffmpeg helpers: probe, audio, frames, blur, Burmese subtitles, logo, mixing, concat."""
import json
import re
import subprocess
import threading
from pathlib import Path

from .. import config

W, H = config.OUT_W, config.OUT_H
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
       "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart"]


def _ffmpeg_msg(err):
    if "No such filter: 'ass'" in err or "No such filter: 'subtitles'" in err:
        return ("ffmpeg မှာ မြန်မာစာတန်း ထည့်တဲ့ အပိုင်း (libass) မပါဘူး — ffmpeg-full ကို နောက်ကွယ်မှာ ထည့်နေတယ်။ "
                "ခဏနေ ZatLann ကို ပိတ်ပြီး ပြန်ဖွင့်ပြီး 🔄 ပြန်စမ်း နှိပ်ပါ")
    return "ffmpeg: " + err


def run(cmd, progress=None, total=None):
    """Run ffmpeg. If progress(pct) and total seconds are given, report 0-100 while it works."""
    base = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
    if not (progress and total):
        p = subprocess.run(base + [str(c) for c in cmd], capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError(_ffmpeg_msg( p.stderr[-1500:]))
        return
    p = subprocess.Popen(base + ["-progress", "pipe:1", "-nostats"] + [str(c) for c in cmd],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    err_lines = []
    reader = threading.Thread(target=lambda: err_lines.extend(p.stderr), daemon=True)  # never let stderr fill up
    reader.start()
    last = -5
    for line in p.stdout:
        if line.startswith("out_time_us=") or line.startswith("out_time_ms="):
            try:
                pct = min(99, int(int(line.split("=")[1]) / 1e6 / total * 100))
            except ValueError:
                continue
            if pct >= last + 3:
                last = pct
                progress(pct)
    code = p.wait()
    reader.join(5)
    err = "".join(err_lines)
    if code != 0:
        raise RuntimeError(_ffmpeg_msg( err[-1500:]))
    progress(100)


def probe(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True)
    info = json.loads(p.stdout or "{}")
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
    a = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), None)
    return {
        "duration": float(info.get("format", {}).get("duration", 0) or 0),
        "width": int(v["width"]) if v else 0,
        "height": int(v["height"]) if v else 0,
        "has_audio": a is not None,
    }


def duration(path):
    return probe(path)["duration"]


def extract_audio(src, out):
    run(["-i", src, "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", out])
    return out


def extract_frames(src, n, out_dir: Path, width=640):
    out_dir.mkdir(parents=True, exist_ok=True)
    d = duration(src)
    frames = []
    n = max(1, min(n, int(d) or 1))
    for i in range(n):
        t = round((i + 0.5) * d / n, 2)
        f = out_dir / f"f_{i:03d}.jpg"
        run(["-ss", t, "-i", src, "-frames:v", 1, "-vf", f"scale={width}:-2", "-q:v", 4, f])
        if f.exists():
            frames.append((t, f))
    return frames


def fit_audio(src: Path, max_dur, out: Path):
    """Speed audio up (max 1.6x) so it fits in max_dur seconds."""
    d = duration(src)
    if max_dur <= 0 or d <= max_dur * 1.03:
        return src, d
    f = min(d / max_dur, 1.6)
    run(["-i", src, "-filter:a", f"atempo={f:.3f}", out])
    return out, duration(out)


def build_track(clips, total, out: Path):
    """clips: [(start_sec, path)] → one mixed audio track of `total` seconds."""
    if not clips:
        run(["-f", "lavfi", "-i", f"anullsrc=r=44100:cl=stereo", "-t", f"{total:.2f}", out])
        return out
    args, filt = [], []
    for i, (start, path) in enumerate(clips):
        args += ["-i", path]
        ms = int(max(0, start) * 1000)
        filt.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(clips)))
    filt.append(f"{mix}amix=inputs={len(clips)}:normalize=0:dropout_transition=0,apad,atrim=0:{total:.2f}[out]")
    run(args + ["-filter_complex", ";".join(filt), "-map", "[out]", "-c:a", "pcm_s16le", out.with_suffix(".wav")])
    return out.with_suffix(".wav")


# ---------------- subtitles ----------------

EMOJI_RE = re.compile("[\U00010000-\U0010FFFF☀-➿️‍]")


def _wrap(text, max_chars=34):
    text = re.sub(r"\s+", " ", EMOJI_RE.sub("", text).strip())
    if len(text) <= max_chars:
        return text
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    # Burmese often has no spaces: hard-split very long lines
    final = []
    for ln in lines:
        while len(ln) > max_chars * 1.6:
            cut = max_chars
            # don't split inside a Burmese syllable cluster: move until next char is a base consonant/space
            while cut < len(ln) - 1 and (0x102B <= ord(ln[cut]) <= 0x103E or ln[cut] in "့်း"):
                cut += 1
            final.append(ln[:cut])
            ln = ln[cut:]
        final.append(ln)
    return r"\N".join(final[:3])


def _ts(t):
    t = max(0, t)
    h, m = int(t // 3600), int(t % 3600 // 60)
    s = t - h * 3600 - m * 60
    return f"{h}:{m:02d}:{s:05.2f}"


# Subtitle looks. Colours are ASS &HAABBGGRR.
SUB_STYLES = {
    #          text        outline     back(box)   border outline shadow
    "classic": ("&H00FFFFFF", "&H00000000", "&H96000000", 1, 5, 2),
    "yellow":  ("&H0000E6FF", "&H00000000", "&H96000000", 1, 6, 2),
    "box":     ("&H00FFFFFF", "&HFF000000", "&H70000000", 4, 14, 0),   # TikTok-style dark box (one per line)
}
# per-speaker text colours for AI stories (&HBBGGRR): white, yellow, sky blue, mint, pink, orange
SPEAKER_COLORS = ["&HFFFFFF", "&H66E6FF", "&HFFD27A", "&HA6FFA0", "&HC8A0FF", "&H5AA0FF"]
POP = r"{\fad(90,70)\fscx88\fscy88\t(0,140,\fscx104\fscy104)\t(140,220,\fscx100\fscy100)}"
POP_BIG = r"{\fad(120,120)\fscx70\fscy70\t(0,220,\fscx112\fscy112)\t(220,340,\fscx100\fscy100)}"


def hex_to_ass(hx, alpha="00"):
    """'#RRGGBB' → '&HAABBGGRR' (ASS colour)."""
    hx = str(hx or "").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", hx):
        return None
    return f"&H{alpha}{hx[4:6]}{hx[2:4]}{hx[0:2]}".upper()


def write_ass(lines, path: Path, font_size=62, margin_v=300, top_texts=None, style="classic", animate=True,
              color=None, top_color=None, template=None, overlays=None):
    """lines: [{start, end, text, color?}] bottom subtitles. top_texts: [{start,end,text}] big screen text (hook).
    Margins keep text out of TikTok's buttons (right side) and caption area (bottom)."""
    fg, ol, back, border, outline, shadow = SUB_STYLES.get(style, SUB_STYLES["classic"])
    fg = hex_to_ass(color) or fg
    top_fg = hex_to_ass(top_color) or "&H0000E5FF"
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{config.FONT_NAME},{font_size},{fg},&H000000FF,{ol},{back},1,0,0,0,100,100,0,0,{border},{outline},{shadow},2,80,150,{margin_v},1
Style: Top,{config.FONT_NAME},{int(font_size * 1.15)},{top_fg},&H000000FF,&H00101060,&H96000000,1,0,0,0,100,100,0,0,1,7,3,8,70,150,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = []
    tpl = template or ("pop" if animate else "none")
    base_hex = color or {"yellow": "#FFE600"}.get(style, "#FFFFFF")
    hl = _inline_col("#FFFFFF" if base_hex.upper() in ("#FFE600", "#FFD43B", "#FFE500") else "#FFD43B")
    for ln in lines:
        txt = _wrap(str(ln["text"]).replace("{", "(").replace("}", ")"))
        if not txt:
            continue
        own = r"{\1c%s&}" % ln["color"] if ln.get("color") else ""
        if tpl in ("karaoke", "words", "bounce"):
            rows += _template_rows(tpl, txt, ln["start"], ln["end"], font_size, own, hl, _inline_col(base_hex))
            continue
        pre = (POP if tpl == "pop" else "") + own
        rows.append(f"Dialogue: 0,{_ts(ln['start'])},{_ts(ln['end'])},Sub,,0,0,0,,{pre}{_latin_small(txt, font_size)}")
    for ln in top_texts or []:
        txt = _wrap(str(ln["text"]).replace("{", "(").replace("}", ")"), 26)
        if txt:
            pre = POP_BIG if animate else ""
            rows.append(f"Dialogue: 1,{_ts(ln['start'])},{_ts(ln['end'])},Top,,0,0,0,,{pre}{_latin_small(txt, int(font_size * 1.15))}")
    for ov in overlays or []:
        row = _overlay_row(ov)
        if row:
            rows.append(row)
    path.write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    return path


# ---------------- caption templates ----------------
# Burmese has few spaces: break before a consonant that starts a new syllable (not stacked, not killed by asat).
_SYL = re.compile(r"(?<!\u1039)(?=[\u1000-\u1021\u1023-\u102A\u103F\u104C-\u104F](?![\u102B-\u1038\u103B-\u103E]*[\u103A\u1039]))|(?<=\s)")


def _inline_col(hx):
    hx = str(hx or "#FFFFFF").lstrip("#")
    return f"&H{hx[4:6]}{hx[2:4]}{hx[0:2]}&".upper() if re.fullmatch(r"[0-9a-fA-F]{6}", hx) else "&HFFFFFF&"


def _chunks(txt, target=4):
    """Split a (wrapped) caption into small pieces for word-by-word effects. Keeps \\N line breaks."""
    out = []
    for li, line in enumerate(txt.split("\\N")):
        words = [w for w in line.split(" ") if w]
        pieces = []
        for w in words:
            syl = [x for x in _SYL.split(w) if x]
            if len(syl) <= target + 1:
                pieces.append(w)
            else:
                pieces += ["".join(syl[i:i + target]) for i in range(0, len(syl), target)]
        for pi, pc in enumerate(pieces):
            sep = "" if pi == 0 else (" " if pc in words else "")
            out.append(("\\N" if li and pi == 0 else "") + sep + pc)
    return out or [txt]


def _template_rows(tpl, txt, start, end, size, own, hl, base):
    pcs = _chunks(txt)
    weights = [max(1, len(p.replace("\\N", "").strip())) for p in pcs]
    tot, dur = sum(weights), max(0.2, end - start)
    if tpl == "karaoke":   # one event, the colour sweeps word by word
        body = "".join(r"{\kf%d}%s" % (max(1, round(w / tot * dur * 100)), _latin_small(p, size)) for p, w in zip(pcs, weights))
        return [f"Dialogue: 0,{_ts(start)},{_ts(end)},Sub,,0,0,0,,{{\\fad(80,60)\\1c{hl}\\2c{base}}}{own}{body}"]
    rows, t = [], start
    for k, w in enumerate(weights):
        t1 = end if k == len(weights) - 1 else t + w / tot * dur
        parts = []
        for j, p in enumerate(pcs):
            piece = _latin_small(p, size)
            if tpl == "words":    # words appear one by one; later ones keep their place but are invisible
                parts.append(piece if j <= k else r"{\alpha&HFF&}" + piece + r"{\alpha&H00&}")
            else:                 # bounce: the word being said is highlighted and pops
                parts.append(r"{\1c%s\fscx112\fscy112}%s{\1c%s\fscx100\fscy100}" % (hl, piece, base) if j == k else piece)
        pre = (r"{\fad(70,0)}" if k == 0 else "") + own
        rows.append(f"Dialogue: 0,{_ts(t)},{_ts(t1)},Sub,,0,0,0,,{pre}{''.join(parts)}")
        t = t1
    return rows


# ---------------- overlays: text and shapes drawn on top ----------------
OVERLAY_KINDS = ["text", "circle", "arrow", "box", "highlight"]
OVERLAY_ANIMS = ["pop", "fade", "slide", "pulse", "none"]


def _ellipse(rx, ry):
    k = 0.5523
    pts = [(0, -ry), (k * rx, -ry, rx, -k * ry, rx, 0), (rx, k * ry, k * rx, ry, 0, ry),
           (-k * rx, ry, -rx, k * ry, -rx, 0), (-rx, -k * ry, -k * rx, -ry, 0, -ry)]
    f = lambda v: str(round(v))
    d = f"m {f(pts[0][0] + rx)} {f(pts[0][1] + ry)}"
    for c in pts[1:]:
        d += " b " + " ".join(f(c[i] + (rx if i % 2 == 0 else ry)) for i in range(6))
    return d


def _overlay_row(ov):
    try:
        kind = ov["kind"]
        x, y = float(ov["x"]) * W, float(ov["y"]) * H
        a, b = float(ov["start"]), float(ov["end"])
    except (KeyError, TypeError, ValueError):
        return None
    if kind not in OVERLAY_KINDS or b <= a:
        return None
    col = _inline_col(ov.get("color") or ("#FFD43B" if kind != "text" else "#FFFFFF"))
    anim = ov.get("anim") if ov.get("anim") in OVERLAY_ANIMS else "pop"
    rot = float(ov.get("rot") or 0)
    w = max(0.03, min(1.0, float(ov.get("w") or 0.3))) * W
    h = max(0.02, min(1.0, float(ov.get("h") or 0.12))) * H
    pos = r"\move(%d,%d,%d,%d,0,260)" % (x, y + 120, x, y) if anim == "slide" else r"\pos(%d,%d)" % (x, y)
    fx = {"pop": r"\fscx55\fscy55\t(0,150,\fscx112\fscy112)\t(150,260,\fscx100\fscy100)",
          "fade": r"\fad(220,160)", "slide": r"\fad(160,140)", "none": ""}.get(anim, "")
    if anim == "pulse":
        beats = []
        for i in range(min(12, int((b - a) / 0.8))):
            t0 = i * 800
            beats.append(r"\t(%d,%d,\fscx110\fscy110)\t(%d,%d,\fscx100\fscy100)" % (t0, t0 + 400, t0 + 400, t0 + 800))
        fx = "".join(beats)
    head = r"{\an5%s%s\frz%.1f" % (pos, fx, -rot)
    if kind == "text":
        txt = str(ov.get("text") or "").replace("{", "(").replace("}", ")").replace("\n", "\\N")[:200]
        if not txt.strip():
            return None
        size = int(max(30, min(200, float(ov.get("size") or 80))))
        box = r"\3c&H000000&\bord7\shad3\4c&H000000&" if not ov.get("boxed") else r"\3c&H000000&\4c&H000000&\bord14\shad0\xbord16\ybord10"
        return f"Dialogue: 3,{_ts(a)},{_ts(b)},Sub,,0,0,0,,{head}\\fs{size}\\1c{col}{box}}}{_latin_small(txt, size)}"
    th = max(6, int(float(ov.get("thick") or 12)))
    if kind == "circle":
        draw = _ellipse(w / 2, h / 2)
        style = r"\1a&HFF&\3c%s\bord%d\shad0" % (col, th)
    elif kind == "box":
        draw = f"m 0 0 l {round(w)} 0 {round(w)} {round(h)} 0 {round(h)}"
        style = r"\1a&HFF&\3c%s\bord%d\shad0" % (col, th)
    elif kind == "highlight":
        draw = f"m 0 0 l {round(w)} 0 {round(w)} {round(h)} 0 {round(h)}"
        style = r"\1c%s\1a&H90&\bord0\shad0" % col
    else:  # arrow pointing right, rotate with rot
        L, sh, hw = round(w), max(8, th), max(22, th * 3)
        hd = min(L * 0.45, hw * 1.4)
        pts = [(0, -sh / 2), (L - hd, -sh / 2), (L - hd, -hw), (L, 0), (L - hd, hw), (L - hd, sh / 2), (0, sh / 2)]
        draw = "m " + " l ".join(f"{round(px)} {round(py + hw)}" for px, py in pts)
        style = r"\1c%s\3c&H000000&\bord4\shad2" % col
    return f"Dialogue: 2,{_ts(a)},{_ts(b)},Sub,,0,0,0,,{head}{style}\\p1}}{draw}{{\\p0}}"


def _latin_small(txt, size):
    """Noto Sans Myanmar has no Latin letters; the fallback font looks too big, so shrink Latin runs."""
    small = int(size * 0.78)
    return re.sub(r"(?<!\\)([A-Za-z0-9][A-Za-z0-9#@'’.,!?%-]*)", lambda m: "{\\fs%d}%s{\\fs%d}" % (small, m.group(1), size), txt)


def _esc(p):
    return str(p).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")


# ---------------- video graph pieces ----------------

def normalize_filter(inp, out, w, h):
    """Fit any video into 1080x1920. Wide videos get a blurred background."""
    if w and h and abs(w / h - W / H) < 0.08:
        return f"[{inp}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[{out}]"
    return (f"[{inp}]split[nbg{out}][nfg{out}];"
            f"[nbg{out}]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=28:3,eq=brightness=-0.08[nbgb{out}];"
            f"[nfg{out}]scale={W}:{H}:force_original_aspect_ratio=decrease[nfgs{out}];"
            f"[nbgb{out}][nfgs{out}]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}]")


def blur_filter(inp, out, regions, w, h):
    """regions: [{x,y,w,h (0-1), start, end}] in source coordinates."""
    if not regions:
        return f"[{inp}]null[{out}]"
    parts = [f"[{inp}]split={len(regions) + 1}[bb0]" + "".join(f"[bc{i}]" for i in range(len(regions)))]
    cur = "bb0"
    for i, r in enumerate(regions):
        x, y = int(r["x"] * w) // 2 * 2, int(r["y"] * h) // 2 * 2
        rw, rh = max(8, int(r["w"] * w) // 2 * 2), max(8, int(r["h"] * h) // 2 * 2)
        rw, rh = min(rw, w - x), min(rh, h - y)
        # luma radius must be ≤ half the short side; chroma (half-size planes in yuv420) must be < a quarter of it
        lr = max(1, min(40, min(rw, rh) // 4, min(rw, rh) // 2))
        cr = max(0, min(lr, min(rw, rh) // 4 - 1))
        en = f":enable='between(t,{r.get('start', 0):.2f},{r.get('end', 99999):.2f})'"
        parts.append(f"[bc{i}]crop={rw}:{rh}:{x}:{y},"
                     f"boxblur=luma_radius={lr}:luma_power=4:chroma_radius={cr}:chroma_power=4[bl{i}]")
        nxt = out if i == len(regions) - 1 else f"bb{i + 1}"
        parts.append(f"[{cur}][bl{i}]overlay={x}:{y}{en}[{nxt}]")
        cur = nxt
    return ";".join(parts)


def logo_filter(base, logo_idx, out, opts):
    width = int(opts.get("logo_width", 220))
    m = 40
    pos = {"tl": f"{m}:{m + 60}", "tr": f"W-w-{m}:{m + 60}", "bl": f"{m}:H-h-{m + 260}",
           "br": f"W-w-{m}:H-h-{m + 260}"}.get(opts.get("logo_pos", "tr"), f"W-w-{m}:{m + 60}")
    alpha = float(opts.get("logo_opacity", 0.92))
    return (f"[{logo_idx}:v]scale={width}:-1,format=rgba,colorchannelmixer=aa={alpha}[lg];"
            f"[{base}][lg]overlay={pos}[{out}]")


def render(src, out, *, regions=None, ass=None, narration=None, orig_volume=0.15, logo=None,
           logo_opts=None, music=None, music_volume=0.1, total=None, duck=True, voice_in_src=False,
           progress=None):
    """One encode: blur → 9:16 → subtitles → logo.
    Audio: original + narration + music. With duck=True the original sound and music dip automatically
    while someone speaks (narration, or the dialogue already inside src when voice_in_src=True),
    then everything is levelled to TikTok loudness (-14 LUFS)."""
    info = probe(src)
    total = total or info["duration"]
    args = ["-i", src]
    idx = 1
    nar_i = mus_i = logo_i = None
    if narration:
        args += ["-i", narration]; nar_i = idx; idx += 1
    if music:
        args += ["-stream_loop", "-1", "-i", music]; mus_i = idx; idx += 1
    if logo:
        args += ["-i", logo]; logo_i = idx; idx += 1

    f = [blur_filter("0:v", "vb", regions or [], info["width"], info["height"]),
         normalize_filter("vb", "vn", info["width"], info["height"])]
    last = "vn"
    if ass:
        f.append(f"[{last}]ass=filename='{_esc(ass)}':fontsdir='{_esc(config.FONTS_DIR)}'[vs]")
        last = "vs"
    if logo_i is not None:
        f.append(logo_filter(last, logo_i, "vl", logo_opts or {}))
        last = "vl"

    fmt = "aresample=44100,aformat=channel_layouts=stereo"
    voice, bed = [], []
    has_src = info["has_audio"] and orig_volume > 0
    if has_src:
        f.append(f"[0:a]{fmt},volume={orig_volume}[ao]")
        (voice if voice_in_src else bed).append("[ao]")
    if nar_i is not None:
        f.append(f"[{nar_i}:a]{fmt}[an]"); voice.append("[an]")
    if mus_i is not None:
        f.append(f"[{mus_i}:a]{fmt},volume={music_volume}[am]"); bed.append("[am]")

    def mix(labels, name):
        if len(labels) == 1:
            f.append(f"{labels[0]}anull[{name}]")
        else:
            f.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0:dropout_transition=0[{name}]")
        return f"[{name}]"

    if voice and bed and duck:
        v = mix(voice, "vmix")
        b = mix(bed, "bmix")
        f.append(f"{v}asplit[vkey][vout]")
        f.append(f"{b}[vkey]sidechaincompress=threshold=0.03:ratio=6:attack=15:release=400:makeup=1[bduck]")
        final = mix(["[bduck]", "[vout]"], "mixed")
    elif voice or bed:
        final = mix(voice + bed, "mixed")
    else:
        final = None
    if final:
        f.append(f"{final}loudnorm=I=-14:TP=-1.5:LRA=11,{fmt},apad,atrim=0:{total:.2f}[aout]")
    else:
        f.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[aout]")

    # if narration is longer than the video, hold the last frame
    extra = 0
    if narration:
        extra = max(0, duration(narration) - info["duration"])
    if extra > 0.05:
        f.append(f"[{last}]tpad=stop_mode=clone:stop_duration={extra:.2f}[vt]")
        last = "vt"
    length = max(total, info["duration"] + extra)
    run(args + ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-map", "[aout]", "-t", f"{length:.2f}"] + ENC + [out],
        progress=progress, total=length)
    return out


def make_scene(clip, dialogue, out, ambient_volume=0.35, pad_end=0.4, min_dur=None):
    """AI story scene: clip + dialogue clips [(offset, path)] → normalized mp4 (holds last frame if needed)."""
    info = probe(clip)
    end = max([o + duration(p) for o, p in dialogue] + [0]) + pad_end
    total = max(info["duration"], end, min_dur or 0)
    extra = max(0, total - info["duration"])
    args = ["-i", clip]
    for _, p in dialogue:
        args += ["-i", p]
    f = [normalize_filter("0:v", "vn", info["width"], info["height"]),
         f"[vn]fps=30,tpad=stop_mode=clone:stop_duration={extra:.2f}[v]"]
    mix = []
    if info["has_audio"] and ambient_volume > 0:
        f.append(f"[0:a]aresample=44100,aformat=channel_layouts=stereo,volume={ambient_volume}[amb]"); mix.append("[amb]")
    for i, (o, _) in enumerate(dialogue, start=1):
        ms = int(o * 1000)
        f.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo,adelay={ms}|{ms}[d{i}]"); mix.append(f"[d{i}]")
    if mix:
        f.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:dropout_transition=0,apad,atrim=0:{total:.2f}[a]")
    else:
        f.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[a]")
    run(args + ["-filter_complex", ";".join(f), "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}"] + ENC + [out])
    return out, total


def concat(parts, out):
    lst = Path(out).with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(p).resolve()}'\n" for p in parts))
    run(["-f", "concat", "-safe", 0, "-i", lst, "-c", "copy", out])
    return out


def concat_xfade(parts, durations, out, fade=0.3, progress=None):
    """Join scene clips with a short cross-fade (video + audio). Returns (out, start times of each part)."""
    if len(parts) == 1 or fade <= 0:
        concat(parts, out)
        starts, t = [], 0.0
        for d in durations:
            starts.append(t); t += d
        return out, starts
    args, f = [], []
    for p in parts:
        args += ["-i", p]
    starts, t = [0.0], durations[0]
    v, a = "[0:v]", "[0:a]"
    for i in range(1, len(parts)):
        off = t - fade
        nv, na = f"[v{i}]", f"[a{i}]"
        f.append(f"{v}[{i}:v]xfade=transition=fade:duration={fade}:offset={off:.3f}{nv}")
        f.append(f"{a}[{i}:a]acrossfade=d={fade}{na}")
        starts.append(off)
        t = off + durations[i]
        v, a = nv, na
    run(args + ["-filter_complex", ";".join(f), "-map", v, "-map", a] + ENC + [out], progress=progress, total=t)
    return out, starts


def make_cover(src, title, out, t=None, logo=None, logo_opts=None, subtitle="", regions=None):
    """TikTok cover (1080x1920 JPG): a frame from the video + big Burmese title (+ logo)."""
    info = probe(src)
    t = info["duration"] * 0.3 if t is None else min(max(0, t), max(0, info["duration"] - 0.1))
    ass = Path(out).with_suffix(".ass")
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: T,{config.FONT_NAME},104,&H0000E6FF,&H000000FF,&H00141414,&HA0000000,1,0,0,0,100,100,0,0,1,10,6,8,70,70,520,1
Style: S,{config.FONT_NAME},64,&H00FFFFFF,&H000000FF,&H00141414,&HA0000000,1,0,0,0,100,100,0,0,1,7,4,8,70,70,880,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    clean = lambda x: str(x or "").replace("{", "(").replace("}", ")")
    rows = [f"Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{_latin_small(_wrap(clean(title), 18), 104)}"]
    if subtitle:
        rows.append(f"Dialogue: 0,0:00:00.00,0:00:05.00,S,,0,0,0,,{_latin_small(_wrap(clean(subtitle), 26), 64)}")
    ass.write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    args = ["-ss", f"{t:.2f}", "-i", src]
    f = [blur_filter("0:v", "vb", [dict(r, start=0, end=99999) for r in regions or []], info["width"], info["height"]),
         normalize_filter("vb", "vn", info["width"], info["height"]),
         "[vn]eq=contrast=1.08:saturation=1.15,vignette=PI/4.5[vv]",
         f"[vv]ass=filename='{_esc(ass)}':fontsdir='{_esc(config.FONTS_DIR)}'[vs]"]
    last = "vs"
    if logo:
        args += ["-i", logo]
        f.append(logo_filter(last, 1, "vl", logo_opts or {}))
        last = "vl"
    run(args + ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-frames:v", 1, "-q:v", 2, out])
    if not Path(out).exists() or Path(out).stat().st_size == 0:
        raise RuntimeError("cover frame was empty")
    return out


def image_to_clip(img, dur, out):
    """Only used in MOCK_MODE / previews: slow zoom on a still image."""
    frames = int(dur * 30)
    run(["-loop", 1, "-i", img, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex",
         f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
         f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:s=1080x1920:fps=30[v]",
         "-map", "[v]", "-map", "1:a", "-t", f"{dur:.2f}"] + ENC + [out])
    return out


def trim(src, out, start=0.0, end=None):
    """Cut [start, end] out of a finished video (re-encode for exact cuts)."""
    args = ["-ss", f"{max(0, start):.2f}", "-i", src]
    if end:
        args += ["-t", f"{max(0.5, end - start):.2f}"]
    run(args + ENC + [out])
    return out


def thumbnail(src, out, t=1.0):
    run(["-ss", t, "-i", src, "-frames:v", 1, "-vf", "scale=360:-2", "-q:v", 4, out])
    return out
