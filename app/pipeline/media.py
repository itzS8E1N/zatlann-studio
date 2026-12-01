"""ffmpeg helpers: probe, audio, frames, blur, Burmese subtitles, logo, mixing, concat."""
import json
import re
import subprocess
from pathlib import Path

from .. import config

W, H = config.OUT_W, config.OUT_H
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
       "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", "-movflags", "+faststart"]


def run(cmd):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + [str(c) for c in cmd],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError("ffmpeg: " + p.stderr[-1500:])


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


def write_ass(lines, path: Path, font_size=62, margin_v=300, top_texts=None):
    """lines: [{start, end, text}] bottom subtitles. top_texts: [{start,end,text}] big screen text (hook)."""
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{config.FONT_NAME},{font_size},&H00FFFFFF,&H000000FF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,5,2,2,70,70,{margin_v},1
Style: Top,{config.FONT_NAME},{int(font_size * 1.15)},&H0000E5FF,&H000000FF,&H00101060,&H96000000,1,0,0,0,100,100,0,0,1,7,3,8,60,60,330,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = []
    for ln in lines:
        txt = _wrap(str(ln["text"]).replace("{", "(").replace("}", ")"))
        if txt:
            rows.append(f"Dialogue: 0,{_ts(ln['start'])},{_ts(ln['end'])},Sub,,0,0,0,,{_latin_small(txt, font_size)}")
    for ln in top_texts or []:
        txt = _wrap(str(ln["text"]).replace("{", "(").replace("}", ")"), 26)
        if txt:
            rows.append(f"Dialogue: 1,{_ts(ln['start'])},{_ts(ln['end'])},Top,,0,0,0,,{_latin_small(txt, int(font_size * 1.15))}")
    path.write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")
    return path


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
        rad = max(4, min(rw, rh) // 4)
        en = f":enable='between(t,{r.get('start', 0):.2f},{r.get('end', 99999):.2f})'"
        parts.append(f"[bc{i}]crop={rw}:{rh}:{x}:{y},boxblur={min(rad, 40)}:4[bl{i}]")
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
           logo_opts=None, music=None, music_volume=0.1, total=None):
    """One encode: blur → 9:16 → subtitles → logo; audio = original*vol + narration + music."""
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

    amix = []
    if info["has_audio"] and orig_volume > 0:
        f.append(f"[0:a]aresample=44100,aformat=channel_layouts=stereo,volume={orig_volume}[ao]"); amix.append("[ao]")
    if nar_i is not None:
        f.append(f"[{nar_i}:a]aresample=44100,aformat=channel_layouts=stereo,volume=1.0[an]"); amix.append("[an]")
    if mus_i is not None:
        f.append(f"[{mus_i}:a]aresample=44100,aformat=channel_layouts=stereo,volume={music_volume}[am]"); amix.append("[am]")
    if amix:
        f.append(f"{''.join(amix)}amix=inputs={len(amix)}:normalize=0:dropout_transition=0,apad,atrim=0:{total:.2f}[aout]")
    else:
        f.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[aout]")

    # if narration is longer than the video, hold the last frame
    extra = 0
    if narration:
        nd = duration(narration)
        extra = max(0, nd - info["duration"])
    if extra > 0.05:
        f.append(f"[{last}]tpad=stop_mode=clone:stop_duration={extra:.2f}[vt]")
        last = "vt"
    run(args + ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-map", "[aout]",
                "-t", f"{max(total, info['duration'] + extra):.2f}"] + ENC + [out])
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


def image_to_clip(img, dur, out):
    """Only used in MOCK_MODE / previews: slow zoom on a still image."""
    frames = int(dur * 30)
    run(["-loop", 1, "-i", img, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex",
         f"[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
         f"zoompan=z='min(zoom+0.0008,1.12)':d={frames}:s=1080x1920:fps=30[v]",
         "-map", "[v]", "-map", "1:a", "-t", f"{dur:.2f}"] + ENC + [out])
    return out


def thumbnail(src, out, t=1.0):
    run(["-ss", t, "-i", src, "-frames:v", 1, "-vf", "scale=360:-2", "-q:v", 4, out])
    return out
