"""Clips ("edit decision list") for the editor: which footage plays, in what order, how fast, with which effect.

A clip = {id, src: "self" | "movie", in, out, speed, zoom, trans, vol}
  src    "self"  = this project's own video (source.mp4)
         "movie" = the whole movie a movie-recap part was cut from (lets you pick another scene)
  in/out seconds inside that source
  speed  0.25 – 4
  zoom   none | in | out | left | right          slow Ken-Burns move across the clip
  trans  cut | fade | flash | punch | blur       how the clip starts (no overlap, so timings never shift)
  vol    0 – 2   loudness of this clip's original sound

Clips play back to back. Blur boxes (regions) stay in "self" source time: each self clip gets the boxes that
overlap it; movie clips get the boxes that cover most of the video (burned-in subtitles usually sit still).
The result ("base") is a normal video the old render path then decorates (subtitles, logo, voice, music).
"""
import shutil
import uuid

from .. import jobs
from . import media

ZOOMS = ["none", "in", "out", "left", "right"]
TRANS = ["cut", "fade", "flash", "punch", "blur"]
TRANS_SEC = 0.35


def new_id():
    return uuid.uuid4().hex[:8]


def self_source(job):
    return job.dir / "source.mp4"


def movie_job(job):
    pid = (job.load().get("options") or {}).get("parent")
    if not pid:
        return None
    try:
        return jobs.get(pid)
    except KeyError:
        return None


def movie_source(job):
    mj = movie_job(job)
    if mj and (mj.dir / "source.mp4").exists():
        return mj.dir / "source.mp4"
    return None


def source_path(job, src):
    return movie_source(job) if src == "movie" else self_source(job)


def default_clips(dur):
    return [{"id": new_id(), "src": "self", "in": 0.0, "out": round(float(dur), 3), "speed": 1.0, "zoom": "none", "trans": "cut", "vol": 1.0}]


def clip_len(c):
    return max(0.0, (c["out"] - c["in"]) / c["speed"])


def total(clips):
    return round(sum(clip_len(c) for c in clips), 3)


def clean(clips, self_dur, movie_dur=None):
    """Validate clips from the page / assistant. Bad entries are dropped, numbers are clamped."""
    out = []
    for c in clips or []:
        if not isinstance(c, dict):
            continue
        src = c.get("src") if c.get("src") in ("self", "movie") else "self"
        limit = movie_dur if src == "movie" else self_dur
        if not limit:
            continue
        try:
            a = max(0.0, min(float(c.get("in", 0)), limit - 0.1))
            b = max(a + 0.1, min(float(c.get("out", limit)), limit))
            speed = max(0.25, min(4.0, float(c.get("speed", 1) or 1)))
            vol = max(0.0, min(2.0, float(c.get("vol", 1) if c.get("vol") is not None else 1)))
        except (TypeError, ValueError):
            continue
        out.append({"id": str(c.get("id") or new_id())[:12], "src": src, "in": round(a, 3), "out": round(b, 3), "speed": round(speed, 3),
                    "zoom": c.get("zoom") if c.get("zoom") in ZOOMS else "none",
                    "trans": c.get("trans") if c.get("trans") in TRANS else "cut", "vol": round(vol, 3)})
        if len(out) >= 400:
            break
    return out


def is_plain(clips, self_dur):
    """True when the clips are just the original video untouched — then no extra encode is needed."""
    if not clips:
        return True
    if len(clips) != 1:
        return False
    c = clips[0]
    return (c["src"] == "self" and c["in"] < 0.05 and abs(c["out"] - self_dur) < 0.1 and abs(c["speed"] - 1) < 1e-3
            and c["zoom"] == "none" and c["trans"] == "cut" and abs(c.get("vol", 1) - 1) < 1e-3)


def _atempo(speed):
    """atempo only takes 0.5–2 per step; chain steps for other speeds."""
    steps, s = [], speed
    while s > 2.0:
        steps.append(2.0); s /= 2.0
    while s < 0.5:
        steps.append(0.5); s /= 0.5
    steps.append(s)
    return ",".join(f"atempo={x:.4f}" for x in steps)


def _regions_for(c, regions, self_dur):
    if not regions:
        return []
    if c["src"] == "self":
        out = []
        for r in regions:
            a, b = max(r.get("start", 0), c["in"]), min(r.get("end", 1e9), c["out"])
            if b > a:
                out.append({**r, "start": a - c["in"], "end": b - c["in"]})
        return out
    # another source: only boxes that sit over most of the video (burned-in subtitles, watermarks)
    return [{**r, "start": 0, "end": 1e6} for r in regions
            if min(r.get("end", 1e9), self_dur) - max(r.get("start", 0), 0) >= 0.6 * self_dur]


def _zoom_filter(z, d, W, H):
    """Ken-Burns over d seconds on a W×H frame: scale up a little and move the crop window."""
    if z == "none":
        return None
    k = 0.12
    if z == "in":
        s = f"(1+{k}*t/{d:.3f})"
    elif z == "out":
        s = f"(1+{k}-{k}*t/{d:.3f})"
    else:
        s = f"(1+{k})"
    scale = f"scale=w='trunc({W}*{s}/2)*2':h='trunc({H}*{s}/2)*2':eval=frame"
    if z == "left":
        x = f"(iw-{W})*(1-t/{d:.3f})"
    elif z == "right":
        x = f"(iw-{W})*t/{d:.3f}"
    else:
        x = f"(iw-{W})/2"
    return f"{scale},crop={W}:{H}:'{x}':'(ih-{H})/2'"


def _intro_filter(trans, W, H):
    t = TRANS_SEC
    if trans == "fade":
        return f"fade=t=in:st=0:d={t}"
    if trans == "flash":
        return f"fade=t=in:st=0:d={t}:color=white"
    if trans == "punch":   # starts 15% zoomed and snaps back
        s = f"(1+0.15*max(0,1-t/{t}))"
        return f"scale=w='trunc({W}*{s}/2)*2':h='trunc({H}*{s}/2)*2':eval=frame,crop={W}:{H}"
    if trans == "blur":
        return f"split[bz0][bz1];[bz1]boxblur=18:2[bz2];[bz0][bz2]blend=all_expr='A*min(1,T/{t})+B*max(0,1-T/{t})'"
    return None


def build_base(job, clips, out, regions=None, progress=None):
    """Cut every clip (blurred, sped up, zoomed, with its intro effect) and join them into one video."""
    me = self_source(job)
    info = media.probe(me)
    W, H = info["width"] // 2 * 2, info["height"] // 2 * 2
    self_dur = info["duration"]
    work = job.dir / "clips_work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    probes = {"self": info}
    parts = []
    tot = total(clips) or 1
    done = 0.0
    for i, c in enumerate(clips):
        src = source_path(job, c["src"])
        if not src or not src.exists():
            raise RuntimeError("clip source missing: " + c["src"])
        if c["src"] not in probes:
            probes[c["src"]] = media.probe(src)
        pi = probes[c["src"]]
        d_src = c["out"] - c["in"]
        d = d_src / c["speed"]
        f = [media.blur_filter("0:v", "b0", _regions_for(c, regions or [], self_dur), pi["width"], pi["height"])]
        chain = [f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1",
                 f"setpts=(PTS-STARTPTS)/{c['speed']:.4f}", "fps=30"]
        z = _zoom_filter(c["zoom"], d, W, H)
        if z:
            chain.append(z)
        intro = _intro_filter(c["trans"], W, H)
        if intro and c["trans"] != "blur":
            chain.append(intro)
        f.append(f"[b0]{','.join(chain)},format=yuv420p[v1]")
        vout = "v1"
        if c["trans"] == "blur":
            f.append(f"[v1]{intro}[v2]")
            vout = "v2"
        args = ["-ss", f"{c['in']:.3f}", "-t", f"{d_src:.3f}", "-i", src]
        if pi["has_audio"]:
            f.append(f"[0:a]aresample=44100,aformat=channel_layouts=stereo,asetpts=PTS-STARTPTS,{_atempo(c['speed'])},volume={c.get('vol', 1):.3f}[a1]")
            amap = "[a1]"
        else:
            args += ["-f", "lavfi", "-t", f"{d:.3f}", "-i", "anullsrc=r=44100:cl=stereo"]
            amap = "1:a"
        p = work / f"c{i:03d}.mp4"
        media.run(args + ["-filter_complex", ";".join(f), "-map", f"[{vout}]", "-map", amap, "-t", f"{d:.3f}",
                          "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "30",
                          "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2", p])
        parts.append(p)
        done += d
        if progress:
            progress(min(99, done / tot * 100))
    media.concat(parts, out)
    shutil.rmtree(work, ignore_errors=True)
    return out


def sources_info(job):
    """What the editor needs to preview clips: urls, lengths and (for movie parts) the movie's dialogue."""
    s = job.load()
    r = s["result"]
    info = {"self": {"url": r.get("source_video"), "duration": (r.get("probe") or {}).get("duration"),
                     "width": (r.get("probe") or {}).get("width"), "height": (r.get("probe") or {}).get("height")}}
    mj = movie_job(job)
    if mj and (mj.dir / "source.mp4").exists():
        mr = mj.load()["result"]
        mp = mr.get("probe") or {}
        segs = [{"start": round(x["start"], 2), "end": round(x["end"], 2), "text": x.get("text", "")[:200]}
                for x in (mr.get("transcript") or {}).get("segments", [])][:6000]
        info["movie"] = {"url": mr.get("source_video") or mj.url(mj.dir / "source.mp4"), "duration": mp.get("duration"),
                         "width": mp.get("width"), "height": mp.get("height"),
                         "title": (mr.get("source") or {}).get("title") or mj.load().get("title"), "lines": segs}
    return info



STRIP_N = 100          # frames per strip image
STRIP_W, STRIP_H = 96, 54


def strip_interval(dur):
    """Seconds between thumbnail frames: dense for short videos, sparse for whole movies."""
    return 0.5 if dur <= 120 else 1.0 if dur <= 600 else 4.0 if dur <= 3600 else 8.0


def strip(job, src, tile):
    """One horizontal strip of STRIP_N small frames (cached). Frame k shows time (tile*STRIP_N + k) * interval."""
    path = source_path(job, src)
    if not path or not path.exists():
        raise FileNotFoundError(src)
    dur = media.probe(path)["duration"]
    iv = strip_interval(dur)
    start = tile * STRIP_N * iv
    if start >= dur:
        raise FileNotFoundError("past the end")
    out_dir = job.dir / "strips"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"{src}_{iv}_{tile}.jpg"
    if not out.exists():
        tmp = out.with_suffix(".tmp.jpg")
        media.run(["-ss", f"{start:.2f}", "-t", f"{STRIP_N * iv:.2f}", "-i", path,
                   "-vf", f"fps=1/{iv},scale={STRIP_W}:{STRIP_H}:force_original_aspect_ratio=increase,crop={STRIP_W}:{STRIP_H},"
                          f"tile={STRIP_N}x1:padding=0:margin=0",
                   "-frames:v", 1, "-q:v", 6, tmp])
        tmp.replace(out)
    return out
