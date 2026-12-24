"""Function 1: link → download → duplicate check → transcript → Burmese → voice recap → blur text → subtitles → logo → export."""
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

from .. import config, prompts, settings
from ..providers import llm, tts, whisper
from . import edl, fetch, media

STAGES = ["download", "transcribe", "check", "script", "voice", "detect_text", "render"]


def _frames_media(frames):
    out = []
    for t, p in frames:
        out.append(f"[t={t:.1f}s]")
        out.append((p.read_bytes(), "image/jpeg"))
    return out


def _src(job):
    return job.dir / "source.mp4"


# ---------------- stages ----------------

def st_download(job):
    s = job.load()
    url = s["options"].get("url")
    if url:
        job.log("⬇️ video ဒေါင်းနေတယ်...")
        path, info = fetch.download(url, job.dir, max_height=s["options"].get("max_height", 1920))
        if path.name != "source.mp4":
            path.replace(_src(job))
    else:
        info = {"title": s["options"].get("filename", "uploaded video")}
    p = media.probe(_src(job))
    media.thumbnail(_src(job), job.dir / "thumb.jpg", min(1.0, p["duration"] / 2))
    job.mutate(lambda st: st["result"].update(source=info, probe=p, thumb=job.url(job.dir / "thumb.jpg"),
                                              source_video=job.url(_src(job))))
    job.update(title=(info.get("title") or "video")[:80])
    job.log(f"✅ ဒေါင်းပြီး ({p['duration']:.0f} စက္ကန့်)")


def st_transcribe(job):
    s = job.load()
    p = s["result"]["probe"]
    if not p["has_audio"]:
        job.mutate(lambda st: st["result"].update(transcript={"has_speech": False, "segments": []}))
        return
    audio = media.extract_audio(_src(job), job.dir / "audio.mp3")
    if not config.MOCK_MODE and whisper.wanted():
        job.log("📝 Whisper နဲ့ နားထောင်နေတယ် (အခမဲ့)...")
        try:
            tr = whisper.transcribe(audio, p["duration"], lambda pct: job.progress(pct, ""))
            job.mutate(lambda st: st["result"].update(transcript=tr))
            job.log(f"✅ စကားပြော {len(tr['segments'])} ကြောင်း ရပြီ ({tr.get('language', '')})")
            return
        except Exception as e:  # model missing / out of memory → let Gemini listen instead
            job.log(f"⚠️ Whisper မရပါ ({str(e)[:120]}) — Gemini နဲ့ နားထောင်မယ်")
    job.log("📝 Transcript လုပ်ပြီး မြန်မာလို ပြန်နေတယ်...")
    mock = {"language": "en", "has_speech": True, "segments": [
        {"start": 0.2, "end": min(3.0, p["duration"]), "text": "Look at this!", "my": "ဒါကို ကြည့်လိုက်ဦး!"},
        {"start": min(3.2, p["duration"]), "end": min(6.0, p["duration"]), "text": "It's amazing.", "my": "တကယ် အံ့သြစရာပဲ။"}]}
    tr = llm.ask(prompts.TRANSCRIBE.format(title=s["result"]["source"].get("title", ""), duration=p["duration"],
                                           style=prompts.BURMESE_STYLE),
                 media=[(audio.read_bytes(), "audio/mp3")], mock=mock, temperature=0.2)
    job.mutate(lambda st: st["result"].update(transcript=tr))
    job.log(f"✅ စကားပြော {len(tr.get('segments', []))} ကြောင်း ရပြီ")


def st_check(job):
    """Returns 'need_choice' if the user must decide."""
    s = job.load()
    if not s["options"].get("check_duplicates", True):
        return None
    job.log("🔎 TikTok မှာ မြန်မာလို တင်ပြီးသားလား ရှာနေတယ်...")
    frames = media.extract_frames(_src(job), 6, job.dir / "frames_kw", 480)
    tr = s["result"].get("transcript", {})
    src = s["result"]["source"]
    mock = {"summary_my": "စမ်းသပ် video", "my": ["အံ့သြစရာ video"], "en": ["amazing video"], "zh": ["惊人视频"],
            "source_guess": ""}
    kw = llm.ask(prompts.KEYWORDS.format(title=src.get("title", ""), uploader=src.get("uploader", ""),
                                         description=(src.get("description") or "")[:600],
                                         transcript=" ".join(x.get("text", "") for x in tr.get("segments", []))[:800]),
                 media=_frames_media(frames), mock=mock, temperature=0.4, quick=True)
    if config.MOCK_MODE:
        tt, tt_err, sources = [], "MOCK_MODE — မရှာပါ", []
    else:
        job.log("🔎 TikTok မှာ ရှာနေတယ် (၁ မိနစ်လောက်)...")
        tt, tt_err = fetch.tiktok_search(((kw.get("my") or [])[:1] + (kw.get("en") or [])[:1]))
        job.log("🔎 မူရင်း source (YouTube/Bilibili) ရှာနေတယ်...")
        sources = fetch.search_sources(kw)
    burmese_hits = [x for x in tt if x.get("burmese")]
    check = {"keywords": kw, "tiktok": tt, "tiktok_error": tt_err, "burmese_hits": len(burmese_hits),
             "sources": sources, "links": fetch.search_links(kw)}
    job.mutate(lambda st: st["result"].update(check=check))
    if burmese_hits:
        job.log(f"⚠️ မြန်မာလို တင်ပြီးသား ဖြစ်နိုင်တဲ့ video {len(burmese_hits)} ခု တွေ့တယ် — ရွေးပေးပါ")
        return "need_choice"
    if tt_err and not s["options"].get("auto_continue_unverified"):
        job.log("⚠️ TikTok ကို အလိုအလျောက် မစစ်နိုင်ပါ — link တွေနဲ့ စစ်ပြီး ရွေးပေးပါ")
        return "need_choice"
    job.log("✅ မြန်မာလို တင်ထားတာ မတွေ့ဘူး — ဆက်လုပ်မယ်")
    return None


def st_script(job):
    s = job.load()
    o, p = s["options"], s["result"]["probe"]
    tr = s["result"].get("transcript", {})
    segs = tr.get("segments", [])
    mode = o.get("mode", "recap")
    job.log("✍️ မြန်မာ script ရေးနေတယ်...")
    frames = media.extract_frames(_src(job), min(24, max(6, int(p["duration"] / 3))), job.dir / "frames", 512)
    ttxt = "\n".join(f"[{x['start']:.1f}-{x['end']:.1f}] {x.get('text', '')} => {x.get('my', '')}" for x in segs) or "(no speech)"
    mock = {"segments": [{"start": 0.0, "end": min(3.0, p["duration"]), "text": "ဒီ video ကို အဆုံးထိကြည့်ပါ!"},
                         {"start": min(3.2, p["duration"]), "end": p["duration"], "text": "ဘာဖြစ်သွားလဲ ဆိုတာ ကြည့်ကြရအောင်။"}],
            "title_my": "အံ့သြစရာ", "caption": "အံ့သြစရာ 😮 #fyp #recap #myanmar #viral #foryou",
            "thumbnail_prompt": "test"}
    if mode == "translate" and segs and not o.get("rewrite_translation"):
        if any(not x.get("my") for x in segs):   # Whisper gives the original words only → translate them
            res = llm.ask(prompts.TRANSLATE_LINES.format(style=prompts.BURMESE_STYLE, n=len(segs),
                                                         lines=json.dumps([x["text"] for x in segs], ensure_ascii=False)),
                          mock={"my": [x["text"] for x in segs]}, temperature=0.3)
            mys = list(res.get("my") or [])
            for i, x in enumerate(segs):
                x["my"] = x.get("my") or (str(mys[i]) if i < len(mys) else x["text"])
        out = {"segments": [{"start": x["start"], "end": x["end"], "text": x.get("my", "")} for x in segs]}
        meta = llm.ask(prompts.RECAP.format(duration=p["duration"], title=s["result"]["source"].get("title", ""),
                                            transcript=ttxt, mode_text=prompts.MODE_TEXT["translate"],
                                            style=prompts.BURMESE_STYLE, tone=o.get("tone", "exciting")),
                       media=_frames_media(frames[:6]), mock=mock)
        out.update({k: meta.get(k) for k in ("title_my", "caption", "thumbnail_prompt")})
    else:
        out = llm.ask(prompts.RECAP.format(duration=p["duration"], title=s["result"]["source"].get("title", ""),
                                           transcript=ttxt, mode_text=prompts.MODE_TEXT.get(mode, prompts.MODE_TEXT["recap"]),
                                           style=prompts.BURMESE_STYLE, tone=o.get("tone", "exciting, friendly")),
                      media=_frames_media(frames), mock=mock)
    segs = sorted([x for x in out.get("segments", []) if str(x.get("text", "")).strip()], key=lambda x: x["start"])
    out["segments"] = segs
    job.mutate(lambda st: st["result"].update(script=out))
    job.log(f"✅ script ရပြီ ({len(segs)} ပိုင်း)")
    if o.get("review_script", True):
        job.log("👀 script ကို စစ်ပြီး ပြင်ချင်တာပြင်၊ ပြီးရင် 'ဆက်လုပ်' နှိပ်ပါ")
        return "review_script"
    return None


def voice_key(text, voice, style=None):
    return hashlib.sha1(json.dumps([text, voice, style], ensure_ascii=False).encode()).hexdigest()[:16]


def st_voice(job):
    s = job.load()
    o, p = s["options"], s["result"]["probe"]
    segs = s["result"]["script"]["segments"]
    vdir = job.dir / "voice"
    vdir.mkdir(exist_ok=True)   # keep the old narration until the new one is ready
    cache = job.dir / "voice_cache"   # unchanged lines are not spoken again when you edit
    cache.mkdir(exist_ok=True)
    voice = o.get("voice", "nilar")
    job.log(f"🎙️ အသံသွင်းနေတယ် ({tts.VOICE_BY_ID.get(voice, tts.VOICES[0])['name']})...")
    clips, subs = [], []
    t_cursor = 0.0
    fell_back = False
    own = 0
    # all lines with ONE voice (if a Gemini voice runs out part-way, every line uses the same stand-in)
    mine_of = [job.dir / "voice_rec" / f"{voice_key(sg['text'], 'rec')}.wav" for sg in segs]   # own recordings win
    todo = [i for i in range(len(segs)) if not mine_of[i].exists()]
    job.progress(0, f"0/{len(segs)}")
    spoken, stand_in = tts.speak_all([segs[i]["text"] for i in todo], voice,
                                     lambda k, vid: cache / f"{voice_key(segs[todo[k]]['text'], vid, o.get('voice_style'))}.mp3",
                                     style=o.get("voice_style"), scratch=vdir)
    raws = {i: p_ for i, p_ in zip(todo, spoken)}
    fell_back = bool(stand_in)
    for i, seg in enumerate(segs):
        job.progress(i / max(1, len(segs)) * 100, f"{i + 1}/{len(segs)}")
        own += mine_of[i].exists()
        raw = mine_of[i] if mine_of[i].exists() else raws[i]
        nxt = segs[i + 1]["start"] if i + 1 < len(segs) else max(p["duration"], seg["end"]) + 3
        start = max(seg["start"], t_cursor)
        slot = max(0.8, nxt - start - 0.05)
        fitted, d = media.fit_audio(raw, slot, vdir / f"s{i:03d}_fit.wav")
        clips.append((start, fitted))
        subs.append({"start": start, "end": start + d, "text": seg["text"]})
        t_cursor = start + d + 0.05
    if own:
        job.log(f"🎙️ ကိုယ့်အသံ {own}/{len(segs)} ကြောင်း သုံးထားတယ်")
    if fell_back:
        job.log("⚠️ Gemini အသံ quota မရှိလို့ အခမဲ့ မြန်မာအသံ (နီလာ/သီဟ) နဲ့ အစားထိုး သွင်းထားတယ်")
    total = max(p["duration"], t_cursor)
    track = media.build_track(clips, total, vdir / "narration")
    job.mutate(lambda st: st["result"].update(subs=subs, narration=job.url(track), total=total, voice_dirty=False))
    job.log("✅ အသံ ရပြီ")


def _merge_regions(regs):
    merged = []
    for r in regs:
        for m in merged:
            ix = max(0, min(r["x"] + r["w"], m["x"] + m["w"]) - max(r["x"], m["x"]))
            iy = max(0, min(r["y"] + r["h"], m["y"] + m["h"]) - max(r["y"], m["y"]))
            inter = ix * iy
            if inter > 0.5 * min(r["w"] * r["h"], m["w"] * m["h"]):
                x0, y0 = min(r["x"], m["x"]), min(r["y"], m["y"])
                m.update(x=x0, y=y0, w=max(r["x"] + r["w"], m["x"] + m["w"]) - x0,
                         h=max(r["y"] + r["h"], m["y"] + m["h"]) - y0,
                         start=min(r["start"], m["start"]), end=max(r["end"], m["end"]))
                break
        else:
            merged.append(dict(r))
    return merged


def st_detect_text(job):
    s = job.load()
    o, p = s["options"], s["result"]["probe"]
    regions = []
    if o.get("blur_bottom"):
        regions.append({"x": 0.03, "y": 0.70, "w": 0.94, "h": 0.17, "start": 0, "end": p["duration"] + 1, "kind": "preset"})
    if o.get("blur_text", True):
        job.log("🔤 video ထဲက စာတွေ ရှာနေတယ်...")
        n = min(30, max(6, int(p["duration"] / 1.5)))
        frames = media.extract_frames(_src(job), n, job.dir / "frames_txt", 768)
        step = p["duration"] / max(1, len(frames))
        mock = {"regions": [{"box_2d": [820, 100, 900, 900], "start": 0, "end": p["duration"], "kind": "subtitle", "text": "demo"}]}
        res = llm.ask(prompts.TEXT_REGIONS, media=_frames_media(frames), mock=mock, temperature=0.1)
        pad = 0.012
        for r in res.get("regions", []):
            b = r.get("box_2d") or []
            if len(b) != 4:
                continue
            y0, x0, y1, x1 = [v / 1000 for v in b]
            if y1 <= y0 or x1 <= x0:
                continue
            regions.append({"x": max(0, x0 - pad), "y": max(0, y0 - pad),
                            "w": min(1, x1 - x0 + 2 * pad), "h": min(1, y1 - y0 + 2 * pad),
                            "start": max(0, float(r.get("start", 0)) - step / 2),
                            "end": float(r.get("end", p["duration"])) + step / 2,
                            "kind": r.get("kind", "other"), "text": r.get("text", "")})
    regions = _merge_regions(regions)
    job.mutate(lambda st: st["result"].update(regions=regions))
    job.log(f"✅ blur လုပ်မယ့်နေရာ {len(regions)} ခု")


def st_render(job):
    s = job.load()
    o, r = s["options"], s["result"]
    p = r["probe"]
    job.log("🎬 video ထုတ်နေတယ် (blur + မြန်မာစာတန်း + logo)...")
    # subtitle height: sit on top of a blurred caption band if there is one in the lower half
    margin_v = 300
    if o.get("sub_margin") not in (None, "", "auto"):
        margin_v = int(max(60, min(1500, float(o["sub_margin"]))))
    elif p["width"] and p["height"]:
        out_scale = min(config.OUT_W / p["width"], config.OUT_H / p["height"])
        if abs(p["width"] / p["height"] - 9 / 16) < 0.08:
            out_scale = max(config.OUT_W / p["width"], config.OUT_H / p["height"])
        off_y = (config.OUT_H - p["height"] * out_scale) / 2
        low = [g for g in r.get("regions", []) if g["y"] > 0.5]
        if low:
            g = max(low, key=lambda g: g["w"] * g["h"])
            center = off_y + (g["y"] + g["h"] / 2) * p["height"] * out_scale
            margin_v = int(max(120, min(900, config.OUT_H - center - 60)))
    subs = r.get("subs", []) if o.get("subtitles", True) else []
    top = [{"start": 0, "end": float(o.get("hook_seconds", 3.0)), "text": r["script"].get("title_my", "")}] if o.get("hook_title") else []
    ass = media.write_ass(subs, job.dir / "subs.ass", font_size=int(o.get("font_size", 62)), margin_v=margin_v, top_texts=top,
                          style=o.get("sub_style", "classic"), animate=o.get("sub_animate", True),
                          color=o.get("sub_color"), top_color=o.get("hook_color"),
                          template=o.get("sub_template") or None, overlays=r.get("overlays"))
    st = settings.load()
    st.update({k: o[k] for k in ("logo_pos", "logo_width", "logo_opacity") if o.get(k) not in (None, "")})
    logo = settings.logo_path() if o.get("logo", True) else None
    music = settings.music_path(o.get("music")) if o.get("music") else None
    out = job.dir / "final.mp4"
    nar = job.dir / "voice" / "narration.wav"
    src, regs = _src(job), r.get("regions") if o.get("blur_text", True) or o.get("blur_bottom") else []
    total, share = r.get("total"), 0.0
    clips = r.get("clips")
    if clips and not edl.is_plain(clips, p["duration"]):
        job.log(f"✂️ Clip {len(clips)} ခု ဖြတ်ပြီး ဆက်နေတယ် (speed / zoom / transition)...")
        share = 40.0
        base = job.dir / "base.mp4"
        edl.build_base(job, clips, base, regions=regs, progress=lambda pct: job.progress(pct * share / 100))
        src, regs = base, []
        total = max(media.duration(base), media.duration(nar) if nar.exists() else 0)
    orig_vol = float(o.get("orig_volume", 0.15))
    if o.get("remove_voice", True):      # drop the original people's voices, keep the background music/effects
        from ..providers import separate
        if separate.available():
            try:
                src = separate.background_video(src, job.dir, log=job.log)
                orig_vol = min(1.0, max(orig_vol * 3, 0.35))     # no voices left in it, so it can be louder
            except Exception as e:  # noqa
                job.log(f"⚠️ အသံ ခွဲလို့ မရပါ — မူရင်းအသံ အတိုင်း ထားမယ် ({str(e)[:120]})")
        else:
            job.log("⚠️ အသံခွဲတဲ့ Demucs မရှိသေးဘူး (နောက်ကွယ်မှာ ထည့်နေတယ်) — ဒီတစ်ခါ မူရင်းအသံ အတိုင်း ထားမယ်")
    media.render(src, out, regions=regs,
                 ass=ass, narration=nar if nar.exists() else None,
                 orig_volume=orig_vol, logo=logo, logo_opts=st,
                 music=music, music_volume=float(o.get("music_volume", 0.08)), total=total,
                 duck=o.get("duck", True), progress=lambda pct: job.progress(share + pct * (95 - share) / 100))
    t0, t1 = float(o.get("trim_start") or 0), float(o.get("trim_end") or 0)
    if t0 > 0.05 or t1 > 0:
        job.log("✂️ အစ/အဆုံး ဖြတ်နေတယ်...")
        cut = job.dir / "final_cut.mp4"
        media.trim(out, cut, t0, t1 if t1 > t0 + 0.5 else None)
        cut.replace(out)
    media.thumbnail(out, job.dir / "final_thumb.jpg", 1.5)
    job.log("🖼️ Cover ပုံ လုပ်နေတယ်...")
    cover = job.dir / "cover.jpg"
    try:
        cover_t = p["duration"] * 0.3
        media.make_cover(_src(job), r["script"].get("title_my") or s.get("title", ""), cover, t=cover_t, logo=logo, logo_opts=st,
                         regions=[g for g in r.get("regions", []) if g.get("start", 0) <= cover_t <= g.get("end", 1e9)]
                         if o.get("blur_text", True) or o.get("blur_bottom") else None)
    except Exception as e:  # a cover is nice-to-have; never fail the export for it
        job.log(f"⚠️ Cover မရပါ: {str(e)[:120]}")
        cover = None
    (job.dir / "caption.txt").write_text(
        f"{r['script'].get('title_my', '')}\n\n{r['script'].get('caption', '')}\n\nCover prompt:\n{r['script'].get('thumbnail_prompt', '')}\n",
        encoding="utf-8")
    job.mutate(lambda st_: st_["result"].update(final=job.url(out), final_thumb=job.url(job.dir / "final_thumb.jpg"), final_stale=False,
                                                caption_file=job.url(job.dir / "caption.txt"),
                                                cover=job.url(cover) if cover else None))
    job.log("🎉 ပြီးပါပြီ! Download လုပ်လို့ရပြီ")
    save_copy(job, out)


def save_copy(job, out):
    """Mac app: put a copy of the finished video in the user's folder (Movies/ZatLann Studio by default)."""
    if not config.LOCAL_MODE:
        return
    st = settings.load()
    if not st.get("auto_save", True):
        return
    folder = Path(os.path.expanduser(st.get("save_folder") or "~/Movies/ZatLann Studio"))
    s = job.load()
    title = ((s["result"].get("script") or {}).get("title_my") or s.get("title") or "video").strip()
    part = (s.get("options") or {}).get("part")
    if part and f"Part {part}" not in title:
        title = f"{title} - Part {part}"
    name = re.sub(r'[\\/:*?"<>|\n\r]+', " ", title).strip()[:80] or "video"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        prev = s["result"].get("saved_to")
        dest = Path(prev) if prev and Path(prev).parent == folder else folder / f"{name}.mp4"
        n = 2
        while dest.exists() and str(dest) != prev:
            dest = folder / f"{name} ({n}).mp4"; n += 1
        shutil.copyfile(out, dest)
        job.mutate(lambda st_: st_["result"].update(saved_to=str(dest)))
        job.log(f"💾 သိမ်းပြီး: {dest}")
    except OSError as e:
        job.log(f"⚠️ Folder ထဲ သိမ်းလို့ မရပါ: {str(e)[:120]}")


FUNCS = {"download": st_download, "transcribe": st_transcribe, "check": st_check, "script": st_script,
         "voice": st_voice, "detect_text": st_detect_text, "render": st_render}


def run_from(job, start="download"):
    """Driver: run stages from `start`. Stops early if a stage asks the user something."""
    for name in STAGES[STAGES.index(start):]:
        job.update(stage=name, progress=None, progress_label=None)
        res = FUNCS[name](job)
        if res in ("need_choice", "review_script"):
            nxt = STAGES[STAGES.index(name) + 1]
            job.update(next_stage=nxt)
            return res
    return "done"


def run_edit(job, export=True):
    """Editor: speak only what changed, then (optionally) export again. Text detection is not re-run."""
    s = job.load()
    if s["result"].get("voice_dirty") or not (job.dir / "voice" / "narration.wav").exists():
        job.update(stage="voice", progress=None, progress_label=None)
        st_voice(job)
    if export:
        job.update(stage="render", progress=None, progress_label=None)
        st_render(job)
    return "done"


def apply_choice(job, action, source_url=None):
    """After duplicate check: continue / switch to original source / stop."""
    if action == "stop":
        job.update(status="stopped")
        job.log("⏹️ ရပ်လိုက်ပြီ")
        return None
    if action == "source" and source_url:
        def go(j):
            j.log(f"⬇️ မူရင်း source ကို ဒေါင်းနေတယ်: {source_url}")
            for f in j.dir.glob("source.*"):
                f.unlink()
            j.mutate(lambda st: st["options"].update(url=source_url, check_duplicates=False))
            return run_from(j, "download")
        return go
    return lambda j: run_from(j, "script")
