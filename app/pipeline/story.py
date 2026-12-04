"""Function 2: AI story → character sheets → scene images → animation (Gemini video or Flow upload) → voices → export."""
import textwrap

from .. import config, prompts, settings
from ..providers import gemini, llm, tts
from . import media

GAP = 0.25  # seconds between dialogue lines


def _story(job):
    return job.load()["result"].get("story") or {}


def _default_voice(ch):
    g, a = ch.get("gender", "female"), ch.get("age", "adult")
    if g == "male":
        return {"child": "thiha_young", "young": "thiha", "old": "thiha_deep"}.get(a, "thiha")
    return {"child": "nilar_kid", "young": "nilar", "old": "nilar_old"}.get(a, "nilar")


def _mock_image(text, size, out):
    from PIL import Image, ImageDraw
    import hashlib
    h = hashlib.md5(text.encode()).digest()
    img = Image.new("RGB", size, (h[0] // 2 + 60, h[1] // 2 + 60, h[2] // 2 + 60))
    d = ImageDraw.Draw(img)
    d.multiline_text((40, 80), "\n".join(textwrap.wrap(text[:400], 38)), fill=(255, 255, 255))
    img.save(out)
    return out


# ---------------- stages ----------------

def st_write(job):
    o = job.load()["options"]
    job.log("✍️ ဇာတ်လမ်း ရေးနေတယ်...")
    n = int(o.get("scenes", 9))
    mock = {"title_my": "ရိုးသားတဲ့ ငှက်ပျောသီး", "summary_my": "စမ်းသပ်ဇာတ်လမ်း",
            "characters": [{"id": "c1", "name_my": "ကိုငှက်ပျော", "gender": "male", "age": "young",
                            "design_en": "banana head, blue shirt", "sheet_prompt": "banana character sheet"},
                           {"id": "c2", "name_my": "မစတော်ဘယ်ရီ", "gender": "female", "age": "young",
                            "design_en": "strawberry head, red dress", "sheet_prompt": "strawberry character sheet"}],
            "scenes": [{"n": i + 1, "characters": ["c1", "c2"], "image_prompt": f"scene {i + 1} image",
                        "video_prompt": f"scene {i + 1} motion",
                        "dialogue": [{"speaker": "c1", "text": "မင်း ဘာလို့ ငိုနေတာလဲ?", "emotion": "worried"},
                                     {"speaker": "c2", "text": "ငါ့ကို ထားခဲ့တော့မှာလား...", "emotion": "sad"}],
                        "screen_text": "အပိုင်း ၁ 🍌" if i == 0 else ""} for i in range(n)],
            "thumbnail_prompt": "poster", "caption": "ရိုးသားတဲ့ ငှက်ပျောသီး 🍌 #fyp #aicontent #ai"}
    story = llm.ask(prompts.STORY.format(preset=prompts.STORY_PRESETS.get(o.get("preset", "fruit"), o.get("preset")),
                                         idea=o.get("idea") or "(none — invent a fresh, viral idea)",
                                         previous=o.get("previous") or "(none — new story)",
                                         scenes=n, sec=int(o.get("sec", 8)), style=prompts.BURMESE_STYLE),
                    mock=mock, temperature=1.0)
    for i, sc in enumerate(story.get("scenes", [])):
        sc["n"] = i + 1
    voices = {c["id"]: _default_voice(c) for c in story.get("characters", [])}
    job.mutate(lambda s: s["result"].update(story=story, voices=voices, sheets={}, images={}, clips={}, audio={}))
    job.update(title=story.get("title_my", "AI story"))
    job.log(f"✅ ဇာတ်လမ်း ရပြီ: {story.get('title_my')} — ဇာတ်ကောင် {len(story.get('characters', []))}၊ scene {len(story.get('scenes', []))}")


def st_sheets(job, only=None):
    story = _story(job)
    d = job.dir / "sheets"
    d.mkdir(exist_ok=True)
    todo = [c for c in story.get("characters", []) if not only or c["id"] in only]
    for k, ch in enumerate(todo):
        job.progress(k / len(todo) * 100, f"{k + 1}/{len(todo)}")
        job.log(f"🎨 Character sheet: {ch['name_my']}")
        out = d / f"{ch['id']}.png"
        if config.MOCK_MODE:
            _mock_image(ch["sheet_prompt"], (1280, 720), out)
        else:
            data, _ = gemini.generate_image(ch["sheet_prompt"], aspect="16:9")
            out.write_bytes(data)
        job.mutate(lambda s, cid=ch["id"], o=out: s["result"]["sheets"].__setitem__(cid, job.url(o)))
    job.log("✅ Character sheet တွေ ရပြီ — မကြိုက်တာ ပြန်ထုတ်လို့ရတယ်")


def st_images(job, only=None):
    story = _story(job)
    d = job.dir / "images"
    d.mkdir(exist_ok=True)
    todo = [x for x in story.get("scenes", []) if not only or x["n"] in only]
    for k, sc in enumerate(todo):
        job.progress(k / len(todo) * 100, f"{k + 1}/{len(todo)}")
        job.log(f"🖼️ Scene {sc['n']} ပုံ ထုတ်နေတယ်...")
        out = d / f"s{sc['n']:02d}.png"
        if config.MOCK_MODE:
            _mock_image(sc["image_prompt"], (1080, 1920), out)
        else:
            refs = []
            for cid in sc.get("characters", []):
                p = job.dir / "sheets" / f"{cid}.png"
                if p.exists():
                    refs.append((p.read_bytes(), "image/png"))
            names = {c["id"]: c for c in story["characters"]}
            cast = "; ".join(f"{names[c]['name_my']} = {names[c]['design_en']}" for c in sc.get("characters", []) if c in names)
            data, _ = gemini.generate_image(f"{sc['image_prompt']}\nCharacters (match the reference sheets): {cast}", refs=refs)
            out.write_bytes(data)
        job.mutate(lambda s, n=sc["n"], o=out: s["result"]["images"].__setitem__(str(n), job.url(o)))
    job.log("✅ Scene ပုံတွေ ရပြီ")


def st_animate(job, only=None):
    story = _story(job)
    d = job.dir / "clips"
    d.mkdir(exist_ok=True)
    sec = int(job.load()["options"].get("sec", 8))
    todo = [x for x in story.get("scenes", []) if not only or x["n"] in only]
    for k, sc in enumerate(todo):
        job.progress(k / len(todo) * 100, f"{k + 1}/{len(todo)}")
        img = job.dir / "images" / f"s{sc['n']:02d}.png"
        if not img.exists():
            raise RuntimeError(f"Scene {sc['n']} ပုံ မရှိသေးပါ")
        out = d / f"s{sc['n']:02d}.mp4"
        job.log(f"🎞️ Scene {sc['n']} animation လုပ်နေတယ်...")
        if config.MOCK_MODE:
            media.image_to_clip(img, sec, out)
        else:
            prompt = (f"{sc['video_prompt']}\nKeep the characters exactly as in the image. Vertical 9:16, about {sec} seconds. "
                      "Characters act and react expressively (mouths may move as if talking), but generate NO speech, "
                      "NO voices, NO text or subtitles — only ambient sound effects and music-free background.")
            out.write_bytes(gemini.generate_video(img.read_bytes(), prompt, progress=job.log))
        job.mutate(lambda s, n=sc["n"], o=out: s["result"]["clips"].__setitem__(str(n), job.url(o)))
    job.log("✅ Animation တွေ ရပြီ")


def st_voices(job, only=None):
    s = job.load()
    story, voices = s["result"]["story"], s["result"].get("voices", {})
    d = job.dir / "voice"
    d.mkdir(exist_ok=True)
    todo = [x for x in story.get("scenes", []) if not only or x["n"] in only]
    for k, sc in enumerate(todo):
        job.progress(k / len(todo) * 100, f"{k + 1}/{len(todo)}")
        job.log(f"🎙️ Scene {sc['n']} အသံ သွင်းနေတယ်...")
        lines, t = [], 0.3
        for i, dl in enumerate(sc.get("dialogue", [])):
            if not dl.get("text", "").strip():
                continue
            vid = voices.get(dl.get("speaker"), "nilar")
            p = tts.speak(dl["text"], vid, d / f"s{sc['n']:02d}_{i}.mp3", style=dl.get("emotion"))
            if tts.pop_fallbacks() and not getattr(job, "_fb_logged", False):
                job._fb_logged = True
                job.log("⚠️ Gemini အသံ quota မရှိလို့ အခမဲ့ မြန်မာအသံ (နီလာ/သီဟ) နဲ့ အစားထိုး သွင်းထားတယ်")
            dur = media.duration(p)
            lines.append({"offset": t, "file": str(p.relative_to(job.dir)), "dur": dur,
                          "speaker": dl.get("speaker"), "text": dl["text"]})
            t += dur + GAP
        job.mutate(lambda st, n=sc["n"], ln=lines: st["result"]["audio"].__setitem__(str(n), ln))
    job.log("✅ အသံတွေ ရပြီ")


def st_render(job):
    s = job.load()
    o, r = s["options"], s["result"]
    story = r["story"]
    d = job.dir / "render"
    d.mkdir(exist_ok=True)
    chars = story.get("characters", [])
    names = {c["id"]: c["name_my"] for c in chars}
    colors = {c["id"]: media.SPEAKER_COLORS[i % len(media.SPEAKER_COLORS)] for i, c in enumerate(chars)}
    scenes = story.get("scenes", [])
    parts, durs, per_scene = [], [], []
    for k, sc in enumerate(scenes):
        clip = job.dir / "clips" / f"s{sc['n']:02d}.mp4"
        if not clip.exists():
            raise RuntimeError(f"Scene {sc['n']} video မရှိသေးပါ (Animation လုပ်ပါ သို့ Flow clip upload တင်ပါ)")
        job.log(f"🎬 Scene {sc['n']} ပေါင်းနေတယ်...")
        job.progress(k / len(scenes) * 40, f"{k + 1}/{len(scenes)}")
        lines = r.get("audio", {}).get(str(sc["n"]), [])
        part, dur = media.make_scene(clip, [(ln["offset"], job.dir / ln["file"]) for ln in lines], d / f"p{sc['n']:02d}.mp4",
                                     ambient_volume=float(o.get("ambient_volume", 0.35)))
        parts.append(part); durs.append(dur); per_scene.append((sc, lines, dur))

    fade = 0.3 if o.get("transitions", True) else 0
    joined, starts = media.concat_xfade(parts, durs, d / "joined.mp4", fade=fade,
                                        progress=lambda pct: job.progress(40 + pct * 0.25))
    total = starts[-1] + durs[-1]
    subs, tops = [], []
    for (sc, lines, dur), t in zip(per_scene, starts):
        for ln in lines:
            label = f"{names.get(ln['speaker'], '')}: " if o.get("speaker_names") else ""
            subs.append({"start": t + ln["offset"], "end": t + ln["offset"] + ln["dur"], "text": label + ln["text"],
                         "color": colors.get(ln["speaker"]) if o.get("speaker_colors", True) else None})
        if sc.get("screen_text"):
            tops.append({"start": t, "end": t + min(dur, 3.5), "text": sc["screen_text"]})
    ass = media.write_ass(subs if o.get("subtitles", True) else [], job.dir / "subs.ass",
                          font_size=int(o.get("font_size", 60)), margin_v=int(o.get("sub_margin", 330)), top_texts=tops,
                          style=o.get("sub_style", "classic"), animate=o.get("sub_animate", True))
    st = settings.load()
    logo = settings.logo_path() if o.get("logo", True) else None
    out = job.dir / "final.mp4"
    job.log("🎬 စာတန်း + logo + music ထည့်ပြီး ထုတ်နေတယ်...")
    media.render(joined, out, ass=ass, orig_volume=1.0, logo=logo, logo_opts=st,
                 music=settings.music_path(o.get("music")) if o.get("music") else None,
                 music_volume=float(o.get("music_volume", 0.1)), total=total,
                 duck=True, voice_in_src=True, progress=lambda pct: job.progress(65 + pct * 0.33))
    media.thumbnail(out, job.dir / "final_thumb.jpg", 1.0)
    job.log("🖼️ Cover ပုံ လုပ်နေတယ်...")
    cover = job.dir / "cover.jpg"
    try:
        media.make_cover(joined, story.get("title_my", ""), cover, t=min(1.5, durs[0] / 2), logo=logo, logo_opts=st)
    except Exception as e:
        job.log(f"⚠️ Cover မရပါ: {str(e)[:120]}")
        cover = None
    (job.dir / "caption.txt").write_text(
        f"{story.get('title_my', '')}\n\n{story.get('caption', '')}\n\nThumbnail prompt:\n{story.get('thumbnail_prompt', '')}\n",
        encoding="utf-8")
    job.mutate(lambda s_: s_["result"].update(final=job.url(out), final_thumb=job.url(job.dir / "final_thumb.jpg"),
                                              caption_file=job.url(job.dir / "caption.txt"), total=total,
                                              cover=job.url(cover) if cover else None))
    job.log(f"🎉 ပြီးပါပြီ! ({total:.0f} စက္ကန့်)")


STAGES = {"write": st_write, "sheets": st_sheets, "images": st_images, "animate": st_animate,
          "voices": st_voices, "render": st_render}


def run_stages(job, names, only=None):
    for n in names:
        job.update(stage=n, progress=None, progress_label=None)
        if n in ("write", "render"):
            STAGES[n](job)
        else:
            STAGES[n](job, only)
    return "ready"
