"""Thumbnails / TikTok covers.

The picture is made first (a template from your frames/images, or AI art with NO text in it), and the Burmese title
is drawn afterwards by libass — so the Burmese spelling is always exactly what you typed.
Styles follow the Telegram notes: drama poster (red brush banner + yellow 3D title), recap infographic
(high contrast, title upper-middle, red arrow/circle), and a clean look.
"""
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from .. import config, settings
from ..providers import gemini, llm
from . import media

SIZES = {"9:16": (1080, 1920), "3:4": (1080, 1440)}
STYLES = ("drama", "recap", "clean")


# ---------------- picture helpers ----------------

def _cover(img, w, h):
    """Scale+crop to fill w×h (like CSS object-fit: cover), biased a little toward the top where faces usually are."""
    s = max(w / img.width, h / img.height)
    im = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.LANCZOS)
    x = (im.width - w) // 2
    y = int((im.height - h) * 0.35)
    return im.crop((x, y, x + w, y + h))


def _grade(img, contrast=1.15, color=1.25, bright=1.0):
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Color(img).enhance(color)
    return ImageEnhance.Brightness(img).enhance(bright)


def _vgrad(w, h, top_alpha, bottom_alpha, color=(0, 0, 0)):
    """Vertical gradient overlay (RGBA)."""
    g = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(g)
    for y in range(h):
        a = int(top_alpha + (bottom_alpha - top_alpha) * y / max(1, h - 1))
        d.line([(0, y), (w, y)], fill=color + (a,))
    return g


def _brush_banner(w, y0, y1, color=(214, 30, 36), seed=1):
    """A slightly tilted, rough-edged paint stroke across the picture."""
    rnd = random.Random(seed)
    layer = Image.new("RGBA", (w, int((y1 - y0) * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    hgt = y1 - y0
    top = int(hgt * 0.3)
    pts = []
    for x in range(-40, w + 60, 36):
        pts.append((x, top + rnd.randint(-14, 10)))
    for x in range(w + 60, -60, -36):
        pts.append((x, top + hgt + rnd.randint(-10, 14)))
    d.polygon(pts, fill=color + (240,))
    # darker streaks give the brush texture
    for _ in range(14):
        yy = top + rnd.randint(6, hgt - 6)
        d.line([(rnd.randint(-20, w // 3), yy), (rnd.randint(w // 2, w + 20), yy + rnd.randint(-4, 4))],
               fill=(150, 10, 18, 90), width=rnd.randint(2, 6))
    layer = layer.rotate(-2.5, resample=Image.BICUBIC, expand=False)
    return layer, y0 - top


def _arrow_and_ring(canvas, cx, cy, r, seed=3):
    """Red circle + red arrow pointing at (cx, cy) — the classic 'look here' marks."""
    d = ImageDraw.Draw(canvas)
    for k in range(9):
        d.ellipse((cx - r - k, cy - r - k, cx + r + k, cy + r + k), outline=(235, 30, 36, 255))
    rnd = random.Random(seed)
    side = rnd.choice([-1, 1])
    tip = (cx + side * (r + 30), cy - r - 10)
    tail = (tip[0] + side * 230, tip[1] - 260)
    d.line([tail, tip], fill=(235, 30, 36, 255), width=34)
    head = [(tip[0] - side * 10, tip[1] + 10), (tip[0] + side * 85, tip[1] - 10), (tip[0] + side * 5, tip[1] - 95)]
    d.polygon(head, fill=(235, 30, 36, 255))


def _collage(images, w, h):
    """Up to 3 images side by side with thin dark gaps (the 'faces' strip of a drama poster)."""
    n = min(3, len(images))
    if n == 0:
        return Image.new("RGB", (w, h), (30, 30, 40))
    base = Image.new("RGB", (w, h), (12, 12, 16))
    gap = 10
    cw = (w - gap * (n - 1)) // n
    for i, im in enumerate(images[:n]):
        base.paste(_cover(im, cw, h), (i * (cw + gap), 0))
    return base


# ---------------- templates (no text yet) ----------------

def _template(style, images, size, variant):
    w, h = size
    rnd = random.Random(variant)
    imgs = images[:] or [Image.new("RGB", (w, h), (40, 30, 70))]
    if variant:
        rnd.shuffle(imgs)
    if style == "drama":
        canvas = Image.new("RGBA", (w, h), (10, 10, 14, 255))
        top_h = int(h * 0.52)
        canvas.paste(_grade(_collage(imgs, w, top_h) if len(imgs) > 1 else _cover(imgs[0], w, top_h)), (0, 0))
        bottom = _grade(_cover(imgs[-1], w, h - top_h), contrast=1.2, bright=0.8)
        canvas.paste(bottom, (0, top_h))
        canvas.alpha_composite(_vgrad(w, h, 40, 120))
        # warm glow behind the banner
        glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(glow).ellipse((-w * 0.2, top_h - 260, w * 1.2, top_h + 260), fill=(255, 120, 30, 110))
        canvas.alpha_composite(glow.filter(ImageFilter.GaussianBlur(70)))
        banner, by = _brush_banner(w, top_h - 120, top_h + 120, seed=variant + 1)
        canvas.alpha_composite(banner, (0, by))
        return canvas.convert("RGB"), {"title_y": top_h, "sub_y": top_h + 190, "banner": True}
    if style == "recap":
        img = _grade(_cover(imgs[0], w, h), contrast=1.3, color=1.35)
        canvas = img.convert("RGBA")
        canvas.alpha_composite(_vgrad(w, int(h * 0.55), 200, 0), (0, 0))
        canvas.alpha_composite(_vgrad(w, int(h * 0.3), 0, 190), (0, h - int(h * 0.3)))
        _arrow_and_ring(canvas, int(w * (0.5 + rnd.uniform(-0.12, 0.12))), int(h * 0.62), int(w * 0.16), seed=variant)
        return canvas.convert("RGB"), {"title_y": int(h * 0.2), "sub_y": int(h * 0.2) + 260, "banner": False}
    # clean
    img = _grade(_cover(imgs[0], w, h), contrast=1.08, color=1.1)
    canvas = img.convert("RGBA")
    canvas.alpha_composite(_vgrad(w, int(h * 0.45), 0, 215), (0, h - int(h * 0.45)))
    return canvas.convert("RGB"), {"title_y": int(h * 0.74), "sub_y": int(h * 0.74) + 200, "banner": False}


# ---------------- AI art (no text) ----------------

AI_LOOK = {
    "drama": "dramatic Chinese/Korean short-drama movie poster: the characters' emotional faces large in the upper half, "
             "an action moment in the lower half, neon rim light around the characters, strong warm-vs-cold contrast",
    "recap": "commercial photomontage, high-contrast infographic style, one bold hero subject, vivid saturated colours, "
             "dramatic lighting, clean dark area in the upper-middle",
    "clean": "cinematic key art, one clear subject, soft depth of field, darker lower third",
}


def _ai_art(style, images, size, summary):
    aspect = "9:16" if size[1] / size[0] > 1.5 else "3:4"
    prompt = (f"Vertical {aspect} TikTok thumbnail background artwork. {AI_LOOK[style]}. "
              f"Story: {summary or 'see the attached images'}. Use the attached images for the characters and scene, keep their look. "
              "Leave a clear band across the middle for a title that will be added later. "
              "ABSOLUTELY NO text, letters, numbers, captions, logos, watermarks or UI.")
    refs = []
    for im in images[:4]:
        p = Path(f"/tmp/_ref_{id(im)}.jpg")
        im.convert("RGB").save(p, quality=88)
        refs.append((p.read_bytes(), "image/jpeg"))
    data, _ = gemini.generate_image(prompt, refs=refs, aspect=aspect)
    from io import BytesIO
    return Image.open(BytesIO(data)).convert("RGB")


# ---------------- Burmese title (libass) ----------------

def _title_ass(path, size, title, sub, style, layout):
    w, h = size
    clean = lambda x: str(x or "").replace("{", "(").replace("}", ")").strip()
    t1 = media._latin_small(media._wrap(clean(title), 14), 150)
    t2 = media._latin_small(media._wrap(clean(sub), 22), 76) if sub else ""
    if style == "drama":
        # yellow-orange 3D letters: dark red outline + offset shadow, sitting on the red banner
        st1 = "Style: T,{f},150,&H0022D8FF,&H000000FF,&H00141070,&H00000040,1,0,0,0,100,100,0,0,1,9,7,5,40,40,0,1"
        st2 = "Style: S,{f},76,&H00FFFFFF,&H000000FF,&H00101010,&H90000000,1,0,0,0,100,100,0,0,1,6,3,5,60,60,0,1"
        glow = r"{\blur3}"
    elif style == "recap":
        st1 = "Style: T,{f},150,&H0000E6FF,&H000000FF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,12,0,5,40,40,0,1"
        st2 = "Style: S,{f},76,&H00FFFFFF,&H000000FF,&HFF000000,&H002020D8,1,0,0,0,100,100,0,0,4,16,0,5,60,60,0,1"
        glow = r"{\blur2}"
    else:
        st1 = "Style: T,{f},132,&H00FFFFFF,&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,6,3,5,50,50,0,1"
        st2 = "Style: S,{f},70,&H0000E6FF,&H000000FF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,5,2,5,60,60,0,1"
        glow = ""
    f = config.FONT_NAME
    hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
{st1.format(f=f)}
{st2.format(f=f)}

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    rows = [f"Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{{\\pos({w // 2},{layout['title_y']})}}{glow}{t1}"]
    if t2:
        rows.append(f"Dialogue: 0,0:00:00.00,0:00:05.00,S,,0,0,0,,{{\\pos({w // 2},{layout['sub_y']})}}{t2}")
    Path(path).write_text(hdr + "\n".join(rows) + "\n", encoding="utf-8")


def _finish(canvas_path, ass_path, out, logo, logo_opts, size):
    args = ["-i", canvas_path]
    f = [f"[0:v]ass=filename='{media._esc(ass_path)}':fontsdir='{media._esc(config.FONTS_DIR)}'[v]"]
    last = "v"
    if logo:
        args += ["-i", logo]
        f.append(media.logo_filter(last, 1, "vl", logo_opts or {}))
        last = "vl"
    media.run(args + ["-filter_complex", ";".join(f), "-map", f"[{last}]", "-frames:v", 1, "-q:v", 2, out])
    return out


# ---------------- sources ----------------

def images_from_job(src_job):
    """Pick good pictures from a finished recap (frames) or AI story (scene images, sheets)."""
    s = src_job.load()
    d = src_job.dir
    out = []
    if s.get("kind") == "story":
        for p in sorted((d / "images").glob("s*.png"))[:6]:
            out.append(p)
        for p in sorted((d / "sheets").glob("*.png"))[:2]:
            out.append(p)
    else:
        src = d / "source.mp4"
        if src.exists():
            info = media.probe(src)
            dur = info["duration"]
            regions = s.get("result", {}).get("regions") or []
            fd = d / "thumb_frames"
            fd.mkdir(exist_ok=True)
            for i, frac in enumerate((0.2, 0.45, 0.7, 0.9)):
                t = dur * frac
                p = fd / f"f{i}.jpg"
                # hide the original video's captions/watermarks the same way the recap did
                live = [dict(g, start=0, end=99999) for g in regions if g.get("start", 0) <= t <= g.get("end", 1e9)]
                flt = media.blur_filter("0:v", "v", live, info["width"], info["height"])
                media.run(["-ss", f"{t:.2f}", "-i", src, "-filter_complex", flt, "-map", "[v]", "-frames:v", 1, "-q:v", 2, p])
                if p.exists():
                    out.append(p)
    return out


def default_title(src_job):
    s = src_job.load()
    r = s.get("result", {})
    if s.get("kind") == "story":
        return (r.get("story") or {}).get("title_my", "")
    return (r.get("script") or {}).get("title_my", "") or s.get("title", "")


def suggest_titles(context):
    mock = {"titles": ["ဒါကို မြင်ပြီး မယုံနိုင်ဘူး 😱", "နောက်ဆုံးမှာ ဘာဖြစ်သွားလဲ?", "လောဘကြီးရင် ဒီလိုဖြစ်မယ်",
                       "ငိုချင်စရာ ဇာတ်လမ်း 💔", "အဆုံးထိ ကြည့်ပါ"]}
    res = llm.ask(
        "Write 6 very short, catchy Burmese TikTok thumbnail titles (each max 22 characters, spoken style, "
        "curiosity hook, no hashtags, at most one emoji) for this video. Also 3 short second lines (max 26 chars) "
        f"like '(ဇာတ်သိမ်းပိုင်း)' or 'အပိုင်း ၂'.\nVideo: {context[:1500]}\n"
        'Return JSON: {"titles": ["..."], "subs": ["..."]}', mock=dict(mock, subs=["(ဇာတ်သိမ်းပိုင်း)", "အပိုင်း ၂"]),
        temperature=1.0)
    return {"titles": res.get("titles", [])[:6], "subs": res.get("subs", [])[:3]}


# ---------------- the job ----------------

def run(job):
    s = job.load()
    o = s["options"]
    size = SIZES.get(o.get("aspect", "9:16"), SIZES["9:16"])
    style = o.get("style", "drama") if o.get("style") in STYLES else "drama"
    paths = [job.dir / p for p in o.get("images", [])]
    if o.get("source_job"):
        from .. import jobs as jobs_mod
        try:
            paths = images_from_job(jobs_mod.get(o["source_job"])) + paths
        except KeyError:
            pass
    images = []
    for p in paths:
        try:
            images.append(Image.open(p).convert("RGB"))
        except Exception:
            pass
    if not images:
        raise RuntimeError("ပုံ မရှိပါ — video ရွေးပါ သို့ ပုံ upload တင်ပါ")
    n = max(1, min(4, int(o.get("count", 3))))
    use_ai = o.get("ai") and (gemini.available() or config.MOCK_MODE)
    st = settings.load()
    logo = settings.logo_path() if o.get("logo", True) else None
    out_dir = job.dir / "out"
    out_dir.mkdir(exist_ok=True)
    urls = []
    for i in range(n):
        job.progress(i / n * 100, f"{i + 1}/{n}")
        job.log(f"🎨 Thumbnail {i + 1}/{n} လုပ်နေတယ်...")
        art = None
        if use_ai and not config.MOCK_MODE:
            try:
                art = _ai_art(style, images, size, o.get("summary", ""))
            except Exception as e:
                job.log(f"⚠️ AI ပုံ မရပါ ({str(e)[:100]}) — template နဲ့ လုပ်မယ်")
        if art is not None:
            canvas = _cover(art, *size)
            if style == "drama":
                c = canvas.convert("RGBA")
                b, by = _brush_banner(size[0], int(size[1] * 0.52) - 120, int(size[1] * 0.52) + 120, seed=i + 1)
                c.alpha_composite(b, (0, by))
                canvas = c.convert("RGB")
            _, layout = _template(style, images, size, i)
        else:
            canvas, layout = _template(style, images, size, i)
        cpath = out_dir / f"canvas_{i}.png"
        canvas.save(cpath)
        apath = out_dir / f"title_{i}.ass"
        _title_ass(apath, size, o.get("title", ""), o.get("subtitle", ""), style, layout)
        out = out_dir / f"thumb_{i + 1}.jpg"
        _finish(cpath, apath, out, logo, st, size)
        cpath.unlink(missing_ok=True)
        urls.append(job.url(out))
        job.mutate(lambda st_, u=list(urls): st_["result"].update(thumbs=u))
    job.log(f"✅ Thumbnail {n} ခု ရပြီ")
