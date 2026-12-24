"""Movie recap: a full movie → a Burmese recap SERIES (Part 1, 2, 3 …).

download → transcribe (in 10-minute chunks) → TikTok check → plan (AI picks scenes + writes narration per part)
→ parts: for each part, speak the lines, cut the matching footage, and finish it as a normal Recap video
(blur → subtitles → logo → export), so every part opens in the Editor like any other recap.
"""
import shutil
from pathlib import Path

from .. import config, jobs, prompts
from ..providers import llm, tts, whisper
from . import media, recap

STAGES = ["download", "transcribe", "check", "plan", "parts"]
CHUNK = 600  # seconds of audio per transcription request
CHILD_KEYS = ("voice", "voice_style", "tone", "music", "music_volume", "orig_volume", "duck", "sub_style", "sub_animate",
              "font_size", "subtitles", "logo", "blur_text", "blur_bottom", "hook_title",
              # Style keys, so a saved Style reaches every part
              "sub_color", "sub_margin", "sub_template", "hook_color", "logo_pos", "logo_width", "logo_opacity")


def _src(job):
    return job.dir / "source.mp4"


def st_download(job):
    recap.st_download(job)


def st_transcribe(job):
    s = job.load()
    p = s["result"]["probe"]
    if not p["has_audio"]:
        job.mutate(lambda st: st["result"].update(transcript={"has_speech": False, "segments": []}))
        return
    dur = p["duration"]
    if not config.MOCK_MODE and whisper.wanted():
        job.log("📝 Whisper နဲ့ ဇာတ်ကား တစ်ကားလုံး နားထောင်နေတယ် (အခမဲ့ — ကြာနိုင်တယ်)...")
        try:
            wav = job.dir / "audio16k.mp3"
            media.run(["-i", _src(job), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", wav])
            tr = whisper.transcribe(wav, dur, lambda pct: job.progress(pct, f"{int(pct)}%"))
            job.mutate(lambda st: st["result"].update(transcript=tr))
            job.log(f"✅ စကားပြော {len(tr['segments'])} ကြောင်း ရပြီ ({tr.get('language', '')})")
            return
        except Exception as e:
            job.log(f"⚠️ Whisper မရပါ ({str(e)[:120]}) — Gemini နဲ့ နားထောင်မယ်")
    n = max(1, int((dur + CHUNK - 1) // CHUNK))
    job.log(f"📝 ဇာတ်ကား တစ်ကားလုံးကို နားထောင်နေတယ် ({n} ပိုင်း)...")
    cdir = job.dir / "audio_chunks"
    cdir.mkdir(exist_ok=True)
    segs, lang = [], ""
    done = {c["i"]: c for c in s["result"].get("transcript_chunks", [])}   # resume after an error
    for i in range(n):
        job.progress(i / n * 100, f"{i + 1}/{n}")
        if i in done:
            segs += done[i]["segments"]
            continue
        off = i * CHUNK
        part = cdir / f"c{i:03d}.mp3"
        media.run(["-ss", f"{off}", "-t", f"{CHUNK}", "-i", _src(job), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", part])
        cd = media.duration(part)
        mock = {"language": "en", "segments": [{"start": 1.0, "end": min(4.0, cd), "text": f"Line from part {i + 1}."}]}
        res = llm.ask(prompts.TRANSCRIBE_RAW.format(dur=cd), media=[(part.read_bytes(), "audio/mp3")], mock=mock, temperature=0.1)
        lang = lang or res.get("language", "")
        chunk = []
        for x in res.get("segments", []):
            try:
                a, b = float(x["start"]) + off, float(x["end"]) + off
            except (KeyError, TypeError, ValueError):
                continue
            if str(x.get("text", "")).strip():
                chunk.append({"start": round(a, 2), "end": round(max(a + 0.2, b), 2), "text": str(x["text"]).strip()})
        segs += chunk
        job.mutate(lambda st, i=i, chunk=chunk: st["result"].setdefault("transcript_chunks", []).append({"i": i, "segments": chunk}))
    tr = {"language": lang, "has_speech": bool(segs), "segments": segs}
    job.mutate(lambda st: st["result"].update(transcript=tr))
    job.log(f"✅ စကားပြော {len(segs)} ကြောင်း ရပြီ")


def st_check(job):
    return recap.st_check(job)


def _auto_parts(dur, part_sec):
    # roughly one part per 20 minutes of movie, 1–10 parts
    return int(max(1, min(10, round(dur / 1200))))


def _transcript_text(segs, limit=90000):
    lines = [f"[{int(x['start'])}] {x['text']}" for x in segs]
    txt = "\n".join(lines)
    if len(txt) <= limit:
        return txt
    step = len(txt) / limit + 0.01                     # very talky movies: keep an even sample
    keep = [ln for i, ln in enumerate(lines) if int(i % step) == 0]
    return "\n".join(keep)[:limit]


def st_plan(job):
    s = job.load()
    o, r = s["options"], s["result"]
    dur = r["probe"]["duration"]
    part_sec = int(o.get("part_sec", 90))
    parts = int(o.get("parts") or 0) or _auto_parts(dur, part_sec)
    job.log(f"🎬 ဇာတ်လမ်းကို နားလည်ပြီး Part {parts} ပိုင်း ခွဲရေးနေတယ်...")
    nf = int(max(12, min(120, dur / 45)))
    frames = media.extract_frames(_src(job), nf, job.dir / "frames_plan", 384)
    segs = (r.get("transcript") or {}).get("segments", [])
    guess = ((r.get("check") or {}).get("keywords") or {}).get("source_guess") or ""
    mock_lines = lambda k: [{"text": f"အပိုင်း {k} — ဇာတ်ကောင် ဝင်လာတယ်။", "src": [dur * (k - 1) / parts, dur * (k - 1) / parts + 4]},
                            {"text": "နောက်တော့ မထင်မှတ်တာ ဖြစ်သွားတယ်။", "src": [dur * (k - 0.5) / parts, dur * (k - 0.5) / parts + 4]}]
    mock = {"title_my": "ဇာတ်ကား Recap", "source_guess": "", "caption": "🎬 #movierecap #fyp",
            "parts": [{"n": k, "title_my": f"အပိုင်း {k}", "lines": mock_lines(k)} for k in range(1, parts + 1)]}
    plan = llm.ask(prompts.MOVIE_PLAN.format(title=r["source"].get("title", ""), duration_min=dur / 60, duration=dur,
                                            guess=f"(It may be: {guess})" if guess else "",
                                            transcript=_transcript_text(segs) or "(no dialogue)", parts=parts,
                                            part_sec=part_sec, chars=part_sec * 9, style=prompts.BURMESE_STYLE,
                                            tone=o.get("tone", "exciting, dramatic")),
                   media=recap._frames_media(frames), mock=mock, temperature=0.7)
    out = []
    for k, pt in enumerate(plan.get("parts", []), 1):
        lines = []
        for ln in pt.get("lines", []):
            t = str(ln.get("text", "")).strip()
            try:
                a, b = [float(v) for v in (ln.get("src") or [0, 0])[:2]]
            except (TypeError, ValueError):
                continue
            if not t:
                continue
            a = max(0.0, min(a, dur - 1.0))
            lines.append({"text": t, "src": [round(a, 2), round(max(a + 1.0, min(b, dur)), 2)]})
        if lines:
            out.append({"n": k, "title_my": str(pt.get("title_my") or f"အပိုင်း {k}")[:60], "lines": lines})
    if not out:
        raise RuntimeError("AI က Part မခွဲပေးနိုင်ပါ — ပြန်စမ်းပါ")
    plan = {"title_my": str(plan.get("title_my") or "")[:60], "caption": plan.get("caption", ""),
            "source_guess": plan.get("source_guess") or guess, "parts": out}
    job.mutate(lambda st: st["result"].update(plan=plan))
    job.update(title=(plan["title_my"] or s.get("title") or "Movie")[:80])
    job.log(f"✅ Part {len(out)} ပိုင်း ရေးပြီး — တစ်ပိုင်းချင်း ထုတ်တော့မယ်")


def _build_part(job, plan, pt, total_parts):
    """Make one part as its own Recap project: speak → cut footage → voice → blur → render."""
    s = job.load()
    o = s["options"]
    n = pt["n"]
    title = f"{plan['title_my'] or s['title']} — Part {n}"
    existing = {p["n"]: p for p in s["result"].get("parts", [])}
    if n in existing:
        child = jobs.get(existing[n]["id"])
    else:
        copts = {k: o[k] for k in CHILD_KEYS if k in o}
        copts.update(mode="recap", review_script=False, check_duplicates=False, parent=job.id, part=n,
                     hook_title=o.get("hook_title", True), hook_seconds=o.get("hook_seconds", 3.0))
        child = jobs.create("recap", title, copts)
        job.mutate(lambda st: st["result"].setdefault("parts", []).append({"n": n, "id": child.id, "title": pt["title_my"]}))
    child.update(status="running", stage="voice", error=None)
    co = child.load()["options"]
    voice, style = co.get("voice", "nilar"), co.get("voice_style")
    cache = child.dir / "voice_cache"
    cache.mkdir(exist_ok=True)
    cuts = child.dir / "cuts"
    shutil.rmtree(cuts, ignore_errors=True)
    cuts.mkdir()
    src = _src(job)
    mdur = s["result"]["probe"]["duration"]
    pieces, segs, t = [], [], 0.0
    lines = pt["lines"]
    job.progress((n - 1) / total_parts * 100, f"Part {n}: 🎙️")
    raws, stand_in = tts.speak_all([ln["text"] for ln in lines], voice,     # ONE voice for the whole part
                                   lambda k, vid: cache / f"{recap.voice_key(lines[k]['text'], vid, style)}.mp3",
                                   style=style, scratch=cuts)
    if stand_in:
        job.log(f"⚠️ Part {n}: Gemini အသံ quota ကုန်လို့ တစ်ပိုင်းလုံးကို အခမဲ့ အသံ တစ်မျိုးတည်းနဲ့ သွင်းထားတယ်")
    for i, ln in enumerate(lines):
        job.progress(((n - 1) + i / max(1, len(lines)) * 0.5) / total_parts * 100, f"Part {n}: {i + 1}/{len(lines)}")
        raw = raws[i]
        speak = media.duration(raw)
        need = speak + 0.35
        a = ln["src"][0]
        if a + need > mdur:
            a = max(0.0, mdur - need)
        clip = cuts / f"p{i:03d}.mp4"
        media.run(["-ss", f"{a:.2f}", "-t", f"{need:.2f}", "-i", src,
                   "-vf", "scale='min(1280,iw)':-2,fps=30,format=yuv420p", "-af", "aresample=44100,aformat=channel_layouts=stereo",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "128k", "-ar", "44100", "-ac", "2", clip])
        real = media.duration(clip)
        pieces.append(clip)
        segs.append({"start": round(t + 0.12, 2), "end": round(t + 0.12 + speak, 2), "text": ln["text"]})
        t += real
    media.concat(pieces, child.dir / "source.mp4")
    shutil.rmtree(cuts, ignore_errors=True)
    p = media.probe(child.dir / "source.mp4")
    media.thumbnail(child.dir / "source.mp4", child.dir / "thumb.jpg", min(1.0, p["duration"] / 2))
    head = f"Part {n}" + (f" — {pt['title_my']}" if pt.get("title_my") else "")
    child.mutate(lambda st: st["result"].update(
        source={"title": title, "movie": s["result"]["source"].get("title")}, probe=p,
        thumb=child.url(child.dir / "thumb.jpg"), source_video=child.url(child.dir / "source.mp4"),
        transcript={"has_speech": True, "segments": []},
        script={"segments": segs, "title_my": head, "caption": plan.get("caption", ""), "thumbnail_prompt": ""}))
    child.log(f"🎞️ Part {n}: ဇာတ်ကားထဲက အခန်း {len(pieces)} ခန်း ဖြတ်ပြီး ({p['duration']:.0f} စက္ကန့်)")
    try:
        for stage in ("voice", "detect_text", "render"):
            child.update(stage=stage, progress=None, progress_label=None)
            recap.FUNCS[stage](child)
            job.progress(((n - 1) + 0.5 + 0.5 * ("voice", "detect_text", "render").index(stage) / 3) / total_parts * 100, f"Part {n}: {stage}")
        child.update(status="done", progress=None)
    except Exception as e:
        child.log(f"❌ အမှား: {e}")
        child.update(status="error", error=str(e)[:1500], progress=None)
        raise


def st_parts(job):
    s = job.load()
    plan = s["result"]["plan"]
    parts = plan["parts"]
    only = s["options"].get("only_parts")
    done_ids = {p["n"] for p in s["result"].get("parts", []) if jobs.get(p["id"]).load().get("status") == "done"}
    failed = []
    for pt in parts:
        if only and pt["n"] not in only:
            continue
        if pt["n"] in done_ids and not only:
            continue
        job.log(f"🎬 Part {pt['n']}/{len(parts)} ထုတ်နေတယ်...")
        try:
            _build_part(job, plan, pt, len(parts))
            job.log(f"✅ Part {pt['n']} ပြီးပြီ")
        except Exception as e:  # keep going with the other parts
            failed.append(pt["n"])
            job.log(f"⚠️ Part {pt['n']} မရပါ: {str(e)[:160]}")
    job.mutate(lambda st: st["options"].pop("only_parts", None))
    if failed:
        raise RuntimeError(f"Part {', '.join(map(str, failed))} မထွက်ပါ — 'ပြန်စမ်း' နှိပ်ရင် အဲဒီ Part တွေကိုပဲ ပြန်လုပ်မယ်")
    job.log("🎉 Part အားလုံး ပြီးပါပြီ!")


FUNCS = {"download": st_download, "transcribe": st_transcribe, "check": st_check, "plan": st_plan, "parts": st_parts}


def run_from(job, start="download"):
    for name in STAGES[STAGES.index(start):]:
        job.update(stage=name, progress=None, progress_label=None)
        res = FUNCS[name](job)
        if res == "need_choice":
            job.update(next_stage=STAGES[STAGES.index(name) + 1])
            return res
    return "done"


def apply_choice(job, action, source_url=None):
    if action == "stop":
        job.update(status="stopped")
        job.log("⏹️ ရပ်လိုက်ပြီ")
        return None
    if action == "source" and source_url:
        def go(j):
            j.log(f"⬇️ မူရင်း source ကို ဒေါင်းနေတယ်: {source_url}")
            for f in j.dir.glob("source.*"):
                f.unlink()
            j.mutate(lambda st: (st["options"].update(url=source_url, check_duplicates=False),
                                 st["result"].pop("transcript_chunks", None)))
            return run_from(j, "download")
        return go
    return lambda j: run_from(j, "plan")
