"""ZatLann Studio — web app. Run: uvicorn app.main:app --host 0.0.0.0 --port 8000"""
import re
import os
import shutil
import time
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response

from . import auth, config, editor, jobs, settings, vids
from .pipeline import media, movie, recap, story, thumb
from .providers import agy_cli, claude, claude_cli, gemini, llm, tts, whisper

app = FastAPI(title="ZatLann Studio")


LOCAL_HOSTS = ("localhost", "127.0.0.1", "[::1]")


def _local_ok(request):
    """Local mode has no password, so only this computer's browser may use it: block other Host names
    (DNS rebinding) and requests sent from other websites (Origin)."""
    host = (request.headers.get("host") or "").rsplit(":", 1)[0].lower()
    if host not in LOCAL_HOSTS:
        return False
    origin = request.headers.get("origin")
    if origin and origin != "null":
        o = re.sub(r"^https?://", "", origin.lower()).rsplit(":", 1)[0]
        if o not in LOCAL_HOSTS and not origin.startswith("chrome-extension://"):
            return False
    return True


@app.middleware("http")
async def guard(request: Request, call_next):
    if config.LOCAL_MODE and not _local_ok(request):
        return JSONResponse({"detail": "this computer only"}, status_code=403)
    if not auth.allowed(request):
        if request.url.path.startswith(("/api/", "/files/", "/assets/")):
            return JSONResponse({"detail": "login လိုတယ်"}, status_code=401)
        return RedirectResponse("/login", status_code=303)
    return await call_next(request)


@app.get("/login")
def login_page():
    if not auth.enabled():
        return RedirectResponse("/", status_code=303)
    return FileResponse(config.STATIC_DIR / "login.html")


@app.post("/api/login")
def do_login(data: dict = Body(...)):
    if not auth.check_password(data.get("password")):
        time.sleep(1.2)  # slow down guessing
        raise HTTPException(401, "password မှားနေတယ်")
    r = JSONResponse({"ok": True})
    r.set_cookie(auth.COOKIE, auth.token(), max_age=auth.MAX_AGE, httponly=True, samesite="lax",
                 secure=config.env("COOKIE_SECURE", "1") == "1")
    return r


@app.post("/api/logout")
def do_logout():
    r = JSONResponse({"ok": True})
    r.delete_cookie(auth.COOKIE)
    return r


# ---------------- installable app (PWA) ----------------

@app.get("/manifest.webmanifest")
def manifest():
    st = settings.load()
    return JSONResponse({
        "name": "ZatLann Studio", "short_name": "ZatLann", "id": "/", "start_url": "/", "scope": "/",
        "display": "standalone", "orientation": "portrait",
        "background_color": "#0E0F12", "theme_color": "#0E0F12",
        "description": st.get("channel_name", "TTKCL'S AI WORLD") + " — TikTok AI studio",
        "icons": [{"src": f"/icon/{n}.png", "sizes": f"{n}x{n}", "type": "image/png", "purpose": "any"} for n in (192, 512)]
                 + [{"src": "/icon/512m.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}],
    }, media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    return FileResponse(config.STATIC_DIR / "sw.js", media_type="text/javascript",
                        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})


@app.get("/favicon.ico")
def favicon():
    from .pwa import make_icon
    return Response(make_icon(192), media_type="image/png")


@app.get("/icon/{name}")
def icon(name: str):
    from .pwa import make_icon
    m = re.fullmatch(r"(180|192|512)(m?)\.png", name)
    if not m:
        raise HTTPException(404)
    return Response(make_icon(int(m.group(1)), maskable=bool(m.group(2))), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=3600"})


def _job(jid):
    try:
        return jobs.get(jid)
    except KeyError:
        raise HTTPException(404, "job မရှိပါ")


def _busy(job, vids_ok=True):
    st = job.load()["status"]
    if st in ("running", "queued") or (st == "waiting_vids" and not vids_ok):
        raise HTTPException(409, "အလုပ်လုပ်နေဆဲ — ခဏစောင့်ပါ")


# ---------------- pages / static ----------------

@app.get("/")
def index():
    # no-cache: the Mac app's web view must check for a newer page every time (updates arrive via git pull)
    # add ?v=<file time> to every /static/*.css|js link so the web view never mixes a new page with an old stylesheet
    html = (config.STATIC_DIR / "index.html").read_text(encoding="utf-8")

    def ver(m):
        f = config.STATIC_DIR / m.group(1)
        return f'/static/{m.group(1)}?v={int(f.stat().st_mtime)}' if f.exists() else m.group(0)
    html = re.sub(r"/static/([\w.-]+\.(?:css|js))(?![?\w])", ver, html)
    return Response(html, media_type="text/html", headers={"Cache-Control": "no-cache"})


@app.get("/static/{name}")
def static(name: str):
    p = (config.STATIC_DIR / name).resolve()
    if p.parent != config.STATIC_DIR.resolve() or not p.exists():
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "no-cache"})


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/files/{jid}/{path:path}")
def files(jid: str, path: str):
    base = (config.JOBS_DIR / jid).resolve()
    p = (base / path).resolve()
    if base not in p.parents or not p.is_file():
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "no-cache"})


@app.get("/assets/music/{name}")
def music_file(name: str):
    p = settings.music_path(name)
    if not p:
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "no-cache"})


@app.get("/assets/logo.png")
def logo():
    p = settings.logo_path()
    if not p:
        raise HTTPException(404)
    return FileResponse(p, headers={"Cache-Control": "no-cache"})


# ---------------- config / settings ----------------

@app.get("/api/config")
def get_config():
    return {"voices": tts.public_list(), "presets": list(story.prompts.STORY_PRESETS.keys()),
            "gemini": gemini.available(), "gemini_keys": len(config.GEMINI_API_KEYS), "claude": claude.available(),
            "claude_code": claude_cli.available(), "agy": agy_cli.available(), "local": config.LOCAL_MODE,
            "gemini_key": (lambda k: ("…" + k[-4:]) if k else "")(settings.secrets().get("gemini_key", "")),
            "text_provider": config.TEXT_PROVIDER, "mock": config.MOCK_MODE,
            "models": {"text": config.GEMINI_TEXT_MODEL, "image": config.GEMINI_IMAGE_MODEL,
                       "tts": config.GEMINI_TTS_MODEL, "video": config.GEMINI_VIDEO_MODEL},
            "settings": settings.load(), "has_logo": settings.logo_path() is not None,
            "vids_ext": config.VIDS_EXTENSION_ID,
            "music": settings.music_list(),
            "whisper": whisper.available(),
            "claude_key": (lambda k: ("…" + k[-4:]) if k else "")(claude.key())}


@app.post("/api/settings")
def save_settings(data: dict = Body(...)):
    if "claude_key" in data:   # write-only; never sent back
        k = str(data.pop("claude_key") or "").strip()
        if k == "-":
            settings.set_secret("anthropic_key", "")
        elif k:
            if not k.startswith("sk-ant-"):
                raise HTTPException(400, "Claude API key က sk-ant- နဲ့ စရမယ်")
            settings.set_secret("anthropic_key", k)
    if "gemini_key" in data:   # write-only; an AI Studio key for pictures and Gemini voices
        k = str(data.pop("gemini_key") or "").strip()
        old = settings.secrets().get("gemini_key")
        if old in config.GEMINI_API_KEYS:
            config.GEMINI_API_KEYS.remove(old)
        if k == "-":
            settings.set_secret("gemini_key", "")
        elif k:
            # AI Studio keys start with "AIza" (older) or "AQ." (newer) — accept any key that looks like a key
            if len(k) < 20 or any(c.isspace() for c in k):
                raise HTTPException(400, "Gemini API key မှားနေတယ် — aistudio.google.com/apikey က key အပြည့်ကို copy ယူပါ")
            settings.set_secret("gemini_key", k)
            config.GEMINI_API_KEYS.insert(0, k)
    return settings.save(data)


def _load_gemini_key():
    k = settings.secrets().get("gemini_key")
    if k and k not in config.GEMINI_API_KEYS:
        config.GEMINI_API_KEYS.insert(0, k)


_load_gemini_key()


@app.post("/api/ai/test")
def ai_test(data: dict = Body(default={})):
    """Say hello through one provider so the user knows it works."""
    who = data.get("provider", "claude")
    q = 'Reply with JSON {"ok": true, "my": "<one short friendly Burmese greeting>"}'
    try:
        if who == "claude_code":
            if not claude_cli.available():
                raise HTTPException(400, "Claude Code မတွေ့ပါ — Mac မှာ Claude Code ထည့်ပြီး sign in လုပ်ပါ")
            r = claude_cli.generate_text(q, as_json=True, timeout=180)
        elif who == "agy":
            if not agy_cli.available():
                raise HTTPException(400, "Antigravity CLI (agy) မတွေ့ပါ")
            r = agy_cli.generate_text(q, as_json=True, timeout=180)
        elif who == "claude":
            if not claude.available():
                raise HTTPException(400, "Claude API key မထည့်ရသေးပါ")
            r = claude.generate_text(q, as_json=True, temperature=0.5)
        else:
            r = gemini.generate_text(q, as_json=True, temperature=0.5)
    except llm.ERRORS as e:
        raise HTTPException(400, str(e))
    return {"ok": True, "reply": (r or {}).get("my", "")}


@app.post("/api/settings/logo")
async def upload_logo(file: UploadFile = File(...)):
    from PIL import Image
    tmp = config.ASSETS_DIR / ("logo_upload" + Path(file.filename or "x.png").suffix)
    tmp.write_bytes(await file.read())
    Image.open(tmp).convert("RGBA").save(config.ASSETS_DIR / "logo.png")
    tmp.unlink()
    return {"ok": True}


@app.post("/api/settings/music")
async def upload_music(file: UploadFile = File(...)):
    name = Path(file.filename or "music.mp3").name.replace(" ", "_")
    (settings.MUSIC_DIR / name).write_bytes(await file.read())
    return {"music": settings.music_list()}


@app.post("/api/voice-preview")
def voice_preview(data: dict = Body(...)):
    d = config.ASSETS_DIR / "previews"
    d.mkdir(exist_ok=True)
    vid = data.get("voice", "nilar")
    text = data.get("text") or "မင်္ဂလာပါ။ TTKCL'S AI WORLD ကနေ ကြိုဆိုပါတယ်။"
    p = tts.speak(text, vid, d / f"{vid}.mp3")
    return FileResponse(p)


# ---------------- jobs ----------------

@app.get("/api/jobs")
def list_jobs():
    return jobs.list_all()


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    return _job(jid).load()


@app.delete("/api/jobs/{jid}")
def delete_job(jid: str):
    j = _job(jid)
    _busy(j)
    shutil.rmtree(j.dir)
    return {"ok": True}


# ---------------- Function 1: recap ----------------

def _recap_opts(raw):
    o = {**settings.default_style_options(), **dict(raw or {})}
    o.setdefault("voice", settings.load()["default_voice"])
    return o


@app.post("/api/recap")
def recap_start(data: dict = Body(...)):
    url = (data.get("url") or "").strip()
    if not url.startswith("http"):
        raise HTTPException(400, "video link ထည့်ပါ")
    o = _recap_opts(data.get("options"))
    o["url"] = url
    job = jobs.create("recap", url, o)
    jobs.run(job, "download", recap.run_from, "download")
    return {"id": job.id}


@app.post("/api/recap/upload")
async def recap_upload(file: UploadFile = File(...), options: str = Form("{}")):
    import json
    o = _recap_opts(json.loads(options))
    o["filename"] = file.filename
    job = jobs.create("recap", file.filename or "upload", o)
    with open(job.dir / "source.mp4", "wb") as f:
        shutil.copyfileobj(file.file, f)
    jobs.run(job, "download", recap.run_from, "download")
    return {"id": job.id}


def _movie_opts(raw):
    o = _recap_opts(raw)
    o.setdefault("max_height", 720)      # movies: 720p is plenty for TikTok and much faster to process
    o.setdefault("orig_volume", 0.15)
    o.setdefault("part_sec", 90)
    o["mode"] = "movie"
    return o


@app.post("/api/movie")
def movie_start(data: dict = Body(...)):
    url = (data.get("url") or "").strip()
    if not url.startswith("http"):
        raise HTTPException(400, "video link ထည့်ပါ")
    o = _movie_opts(data.get("options"))
    o["url"] = url
    job = jobs.create("movie", url, o)
    jobs.run(job, "download", movie.run_from, "download")
    return {"id": job.id}


@app.post("/api/movie/upload")
async def movie_upload(file: UploadFile = File(...), options: str = Form("{}")):
    import json
    o = _movie_opts(json.loads(options))
    o["filename"] = file.filename
    job = jobs.create("movie", file.filename or "movie", o)
    with open(job.dir / "source.mp4", "wb") as f:
        shutil.copyfileobj(file.file, f, 4 << 20)
    jobs.run(job, "download", movie.run_from, "download")
    return {"id": job.id}


@app.post("/api/movie/{jid}/redo")
def movie_redo(jid: str, data: dict = Body(default={})):
    """Make some parts again (e.g. after editing the plan) — data: {parts: [n, ...]} (empty = all)."""
    j = _job(jid)
    _busy(j)
    if j.load().get("kind") != "movie":
        raise HTTPException(400)
    nums = [int(n) for n in data.get("parts") or []]
    if "plan" in data:
        j.mutate(lambda s_: s_["result"].update(plan=data["plan"]))
    j.mutate(lambda s_: s_["options"].update(only_parts=nums or [p["n"] for p in s_["result"]["plan"]["parts"]]))
    jobs.run(j, "parts", movie.run_from, "parts")
    return {"ok": True}


@app.post("/api/recap/{jid}/choice")
def recap_choice(jid: str, data: dict = Body(...)):
    j = _job(jid)
    _busy(j)
    mod = movie if j.load().get("kind") == "movie" else recap
    fn = mod.apply_choice(j, data.get("action", "continue"), data.get("source_url"))
    if fn:
        jobs.run(j, "script", fn)
    return {"ok": True}


@app.post("/api/recap/{jid}/script")
def recap_script(jid: str, data: dict = Body(...)):
    """Save edited script (and options) then continue: voice → blur → render."""
    j = _job(jid)
    _busy(j)

    def f(s):
        if data.get("segments") is not None:
            s["result"]["script"]["segments"] = sorted(
                [x for x in data["segments"] if str(x.get("text", "")).strip()], key=lambda x: float(x["start"]))
        for k in ("title_my", "caption"):
            if k in data:
                s["result"]["script"][k] = data[k]
        s["options"].update(data.get("options") or {})
    j.mutate(f)
    start = data.get("from", "voice")
    jobs.run(j, start, recap.run_from, start)
    return {"ok": True}


@app.post("/api/recap/{jid}/rerun")
def recap_rerun(jid: str, data: dict = Body(...)):
    """Re-run from a stage with new options (e.g. new voice → from 'voice')."""
    j = _job(jid)
    _busy(j)
    j.mutate(lambda s: s["options"].update(data.get("options") or {}))
    start = data.get("from", "script")
    if start not in recap.STAGES:
        raise HTTPException(400)
    jobs.run(j, start, recap.run_from, start)
    return {"ok": True}


@app.post("/api/jobs/{jid}/retry")
def job_retry(jid: str):
    """Run a failed job again from the stage where it stopped."""
    j = _job(jid)
    _busy(j)
    st = j.load()
    kind, stage = st.get("kind"), st.get("stage") or ""
    if kind == "recap":
        start = stage if stage in recap.STAGES else "download"
        jobs.run(j, start, recap.run_from, start)
    elif kind == "story":
        start = stage if stage in story.STAGES else "write"
        jobs.run(j, start, story.run_stages, [start], done_status="ready")
    elif kind == "movie":
        start = stage if stage in movie.STAGES else "download"
        jobs.run(j, start, movie.run_from, start)
    elif kind == "thumb":
        jobs.run(j, "thumb", thumb.run)
    else:
        raise HTTPException(400)
    return {"ok": True}


# ---------------- Editor ----------------

@app.get("/api/editor/meta")
def editor_meta():
    return {"voices": [{"id": v["id"], "name": v["name"], "name_en": v["name_en"]} for v in tts.VOICES],
            "music": settings.music_list(), "styles": editor.STYLES, "logo_pos": editor.LOGO_POS,
            "has_logo": bool(settings.logo_path()), "settings": settings.load()}


def _recap_job(jid):
    j = _job(jid)
    if j.load().get("kind") != "recap":
        raise HTTPException(400, "Recap video မဟုတ်ပါ")
    return j


@app.post("/api/recap/{jid}/edit")
def recap_edit(jid: str, data: dict = Body(...)):
    j = _recap_job(jid)
    _busy(j)
    return editor.save(j, data)


@app.post("/api/recap/{jid}/revoice")
def recap_revoice(jid: str, data: dict = Body(default={})):
    j = _recap_job(jid)
    _busy(j)
    if data:
        editor.save(j, data)
    j.mutate(lambda s_: s_["result"].update(voice_dirty=True))
    jobs.run(j, "voice", recap.run_edit, False)
    return {"ok": True}


# ---------------- Styles: saved looks to reuse on every video ----------------
@app.post("/api/styles")
def styles_save(data: dict = Body(...)):
    name = str(data.get("name") or "").strip()[:40]
    if not name:
        raise HTTPException(400, "Style နာမည် ထည့်ပါ")
    opts = {k: v for k, v in (data.get("options") or {}).items() if k in settings.STYLE_KEYS}
    cur = [x for x in settings.load().get("styles") or [] if x.get("name") != name]
    cur.append({"name": name, "options": opts})
    upd = {"styles": cur[-24:]}
    if data.get("default"):
        upd["default_style"] = name
    d = settings.save(upd)
    return {"styles": d["styles"], "default_style": d["default_style"]}


@app.post("/api/styles/delete")
def styles_delete(data: dict = Body(...)):
    name = str(data.get("name") or "")
    d = settings.load()
    upd = {"styles": [x for x in d.get("styles") or [] if x.get("name") != name]}
    if d.get("default_style") == name:
        upd["default_style"] = ""
    d = settings.save(upd)
    return {"styles": d["styles"], "default_style": d["default_style"]}


@app.post("/api/styles/default")
def styles_default(data: dict = Body(...)):
    d = settings.save({"default_style": str(data.get("name") or "")})
    return {"styles": d["styles"], "default_style": d["default_style"]}


@app.post("/api/recap/{jid}/reveal")
def recap_reveal(jid: str):
    """Mac app: show the saved video in Finder."""
    import subprocess
    import sys
    path = (_job(jid).load()["result"] or {}).get("saved_to")
    if not config.LOCAL_MODE or sys.platform != "darwin" or not path or not os.path.exists(path):
        raise HTTPException(400, "Finder မှာ ပြလို့ မရပါ")
    subprocess.Popen(["open", "-R", path])
    return {"ok": True}


@app.get("/api/recap/{jid}/sources")
def recap_sources(jid: str):
    """Footage the editor can use for clips: this video, and the whole movie for movie-recap parts."""
    from .pipeline import edl
    info = edl.sources_info(_job(jid))
    for v in info.values():
        if v.get("duration"):
            v["strip"] = {"interval": edl.strip_interval(v["duration"]), "n": edl.STRIP_N, "w": edl.STRIP_W, "h": edl.STRIP_H}
    return info


@app.get("/api/recap/{jid}/strip/{src}/{tile}.jpg")
def recap_strip(jid: str, src: str, tile: int):
    """Small frames for the editor's video track."""
    from .pipeline import edl
    if src not in ("self", "movie") or not 0 <= tile < 2000:
        raise HTTPException(404)
    try:
        path = edl.strip(_job(jid), src, tile)
    except (FileNotFoundError, RuntimeError):
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})


@app.post("/api/recap/{jid}/record")
async def recap_record(jid: str, text: str = Form(...), file: UploadFile = File(...)):
    """Save the creator's own recording of one line; it replaces the AI voice for that line."""
    j = _recap_job(jid)
    text = text.strip()
    if not text:
        raise HTTPException(400, "စာ မရှိပါ")
    d = j.dir / "voice_rec"
    d.mkdir(exist_ok=True)
    key = recap.voice_key(text, "rec")
    raw = d / f"{key}.in"
    raw.write_bytes(await file.read())
    out = d / f"{key}.wav"
    try:   # trim silence at both ends, gentle denoise, even loudness
        media.run(["-i", raw, "-af", "highpass=f=70,afftdn=nf=-25,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,"
                   "areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,areverse,loudnorm=I=-16:TP=-1.5",
                   "-ar", "44100", "-ac", "1", out])
    except Exception:
        raise HTTPException(400, "အသံဖိုင် မဖတ်နိုင်ပါ — ပြန်သွင်းပါ")
    finally:
        raw.unlink(missing_ok=True)
    if media.duration(out) < 0.2:
        out.unlink(missing_ok=True)
        raise HTTPException(400, "အသံ မကြားရပါ — mic ကို စစ်ပြီး ပြန်သွင်းပါ")

    def f(s_):
        r = s_["result"]
        texts = [t for t in r.get("rec_texts", []) if t != text] + [text]
        r.update(rec_texts=texts, voice_dirty=True)
        if r.get("final"):
            r["final_stale"] = True
    j.mutate(f)
    return {"ok": True, "url": j.url(out), "seconds": round(media.duration(out), 2)}


@app.post("/api/recap/{jid}/record/delete")
def recap_record_delete(jid: str, data: dict = Body(...)):
    j = _recap_job(jid)
    text = str(data.get("text") or "").strip()
    (j.dir / "voice_rec" / f"{recap.voice_key(text, 'rec')}.wav").unlink(missing_ok=True)
    j.mutate(lambda s_: s_["result"].update(rec_texts=[t for t in s_["result"].get("rec_texts", []) if t != text], voice_dirty=True))
    return {"ok": True}


@app.post("/api/recap/{jid}/export")
def recap_export(jid: str, data: dict = Body(default={})):
    j = _recap_job(jid)
    _busy(j)
    if data:
        editor.save(j, data)
    jobs.run(j, "render", recap.run_edit, True)
    return {"ok": True}


@app.post("/api/assist")
def assist(data: dict = Body(...)):
    msg = str(data.get("message") or "").strip()
    if not msg:
        raise HTTPException(400, "စာ ရေးပါ")
    try:
        return editor.assist(msg[:1500], data.get("state") or {}, data.get("history") or [],
                             point=data.get("point"), frame=data.get("frame"), brain=data.get("brain"))
    except llm.ERRORS as e:
        raise HTTPException(503, str(e))


# ---------------- Function 2: AI story ----------------

@app.post("/api/story")
def story_start(data: dict = Body(...)):
    o = dict(data.get("options") or {})
    job = jobs.create("story", o.get("idea") or "AI ဇာတ်လမ်း", o)
    jobs.run(job, "write", story.run_stages, ["write"], done_status="ready")
    return {"id": job.id}


@app.post("/api/story/{jid}/save")
def story_save(jid: str, data: dict = Body(...)):
    """Save edited story JSON / character voices / options."""
    j = _job(jid)
    _busy(j, vids_ok=False)

    def f(s):
        if "story" in data:
            s["result"]["story"] = data["story"]
        if "voices" in data:
            s["result"]["voices"] = data["voices"]
        s["options"].update(data.get("options") or {})
    j.mutate(f)
    return {"ok": True}


@app.post("/api/story/{jid}/run")
def story_run(jid: str, data: dict = Body(...)):
    """data: {stages: ["sheets","images",...], only: [ids or scene numbers]}"""
    j = _job(jid)
    _busy(j, vids_ok=False)
    stages = [s for s in data.get("stages", []) if s in story.STAGES]
    if not stages:
        raise HTTPException(400, "stage မရွေးရသေးပါ")
    if "write" in stages and len(stages) == 1:
        j.mutate(lambda s: s["options"].update(data.get("options") or {}))
    jobs.run(j, stages[0], story.run_stages, stages, data.get("only"), done_status="ready")
    return {"ok": True}


@app.post("/api/story/{jid}/upload/{kind}/{key}")
async def story_upload(jid: str, kind: str, key: str, file: UploadFile = File(...)):
    """Replace a character sheet / scene image / scene clip with your own (e.g. a Google Flow clip)."""
    j = _job(jid)
    _busy(j)
    data = await file.read()
    if kind == "sheet":
        p = j.dir / "sheets" / f"{key}.png"; field = "sheets"
    elif kind == "image":
        p = j.dir / "images" / f"s{int(key):02d}.png"; field = "images"
    elif kind == "clip":
        p = j.dir / "clips" / f"s{int(key):02d}.mp4"; field = "clips"
    else:
        raise HTTPException(400)
    p.parent.mkdir(exist_ok=True)
    if kind in ("sheet", "image"):
        from io import BytesIO
        from PIL import Image
        Image.open(BytesIO(data)).convert("RGB").save(p)
    else:
        tmp = p.with_suffix(".upload")
        tmp.write_bytes(data)
        from .pipeline.media import run
        run(["-i", tmp, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", p])
        tmp.unlink()
    j.mutate(lambda s: s["result"].setdefault(field, {}).__setitem__(str(key), j.url(p)))
    if kind == "clip":
        t = (j.load()["result"].get("vids") or {}).get(str(int(key)))
        if t and t["status"] in ("queued", "working"):
            vids.mark_done(j, str(int(key)), j.url(p))
    return {"ok": True}


# ---------------- Thumbnails ----------------

@app.get("/api/thumb/sources")
def thumb_sources():
    out = []
    for m in jobs.list_all():
        if m.get("kind") not in ("recap", "story"):
            continue
        st = jobs.get(m["id"]).load()
        r = st.get("result", {})
        pic = r.get("final_thumb") or r.get("thumb") or next(iter((r.get("images") or {}).values()), None)
        if not pic:
            continue
        out.append({"id": m["id"], "kind": m["kind"], "title": m.get("title"), "pic": pic,
                    "default_title": thumb.default_title(jobs.get(m["id"]))})
    return out[:40]


@app.post("/api/thumb/titles")
def thumb_titles(data: dict = Body(...)):
    ctx = data.get("text") or ""
    if data.get("source_job"):
        st = _job(data["source_job"]).load()
        r = st.get("result", {})
        story_ = r.get("story") or {}
        ctx += " " + " ".join(filter(None, [st.get("title"), story_.get("title_my"), story_.get("summary_my"),
                                            (r.get("check") or {}).get("keywords", {}).get("summary_my"),
                                            " ".join(x.get("text", "") for x in (r.get("script") or {}).get("segments", [])[:8])]))
    if not ctx.strip():
        raise HTTPException(400, "video ရွေးပါ သို့ အကြောင်းအရာ ရေးပါ")
    return thumb.suggest_titles(ctx)


@app.post("/api/thumb")
async def thumb_create(options: str = Form("{}"), files: list[UploadFile] = File(default=[])):
    import json
    o = json.loads(options)
    if not (o.get("title") or "").strip():
        raise HTTPException(400, "ခေါင်းစဉ် ရေးပါ")
    if not files and not o.get("source_job"):
        raise HTTPException(400, "video ရွေးပါ သို့ ပုံ upload တင်ပါ")
    job = jobs.create("thumb", o.get("title", "Thumbnail")[:60], o)
    names = []
    for k, f in enumerate(files[:6]):
        ext = Path(f.filename or "x.jpg").suffix.lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp"):
            ext = ".jpg"
        (job.dir / f"in{k}{ext}").write_bytes(await f.read())
        names.append(f"in{k}{ext}")
    job.mutate(lambda s_: s_["options"].update(images=names))
    jobs.run(job, "thumb", thumb.run)
    return {"id": job.id}


# ---------------- Google Vids bridge (used by the ZatLann Chrome extension) ----------------

def _to_mp4(src_bytes, dest):
    dest.parent.mkdir(exist_ok=True)
    tmp = dest.with_suffix(".upload")
    tmp.write_bytes(src_bytes)
    from .pipeline.media import probe, run
    if not probe(tmp)["width"]:
        tmp.unlink()
        raise HTTPException(400, "video ဖိုင် မဟုတ်ပါ")
    run(["-i", tmp, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", dest])
    tmp.unlink()


@app.post("/api/story/{jid}/vids")
def story_vids(jid: str, data: dict = Body(...)):
    """Send scenes to Google Vids (all, or data.only = [scene numbers])."""
    j = _job(jid)
    _busy(j, vids_ok=False)
    if not j.load()["result"].get("story"):
        raise HTTPException(400, "ဇာတ်လမ်း မရှိသေးပါ")
    n = vids.enqueue(j, data.get("only"))
    j.update(status="waiting_vids", stage="animate", error=None, progress=0, progress_label=f"0/{n}")
    j.log(f"🌐 Google Vids ဆီ scene {n} ခု ပို့ပြီ — ကွန်ပျူတာ Chrome (ZatLann extension) က ထုတ်ပေးမယ်")
    return {"ok": True, "count": n}


@app.get("/api/story/{jid}/vids/prompts")
def story_vids_prompts(jid: str):
    st = _job(jid).load()
    story_ = st["result"].get("story") or {}
    o = st["options"]
    return {str(sc["n"]): vids.build_prompt(story_, sc, o.get("preset", "fruit"), o.get("sec", 8)) for sc in story_.get("scenes", [])}


@app.post("/api/story/{jid}/vids/cancel")
def story_vids_cancel(jid: str):
    vids.cancel(_job(jid))
    return {"ok": True}


@app.get("/api/vids/ping")
def vids_ping():
    waiting = 0
    for m in jobs.list_all():
        if m.get("kind") == "story" and m.get("status") == "waiting_vids":
            waiting += len(vids._pending(jobs.get(m["id"]).load()))
    return {"ok": True, "app": "ZatLann Studio", "waiting": waiting}


@app.get("/api/vids/next")
def vids_next(request: Request):
    vids.seen(request.headers.get("x-vids-account", ""))
    t = vids.next_task()
    return t or Response(status_code=204)


@app.post("/api/vids/{task}/result")
async def vids_result(task: str, file: UploadFile = File(...)):
    j, n = vids.find(task)
    if not j:
        raise HTTPException(404, "task မရှိတော့ပါ")
    p = j.dir / "clips" / f"s{int(n):02d}.mp4"
    _to_mp4(await file.read(), p)
    vids.mark_done(j, n, j.url(p))
    return {"ok": True}


@app.post("/api/vids/{task}/fail")
def vids_fail(task: str, data: dict = Body(...)):
    j, n = vids.find(task)
    if not j:
        raise HTTPException(404, "task မရှိတော့ပါ")
    vids.mark_failed(j, n, data.get("error") or "unknown error")
    return {"ok": True}


@app.get("/api/vids/status")
def vids_status():
    return {**vids.status(), "extension_id": config.VIDS_EXTENSION_ID}


@app.get("/api/vids/connect")
def vids_connect(request: Request):
    """Connection code for the extension. Only for a logged-in person, never for an API-key caller."""
    if request.headers.get("x-api-key"):
        raise HTTPException(403)
    if not config.AGENT_API_KEY:
        raise HTTPException(400, "AGENT_API_KEY မထည့်ရသေးပါ (.env)")
    base = str(request.base_url).rstrip("/")
    if request.headers.get("x-forwarded-proto") == "https":
        base = base.replace("http://", "https://", 1)
    return {"url": base, "key": config.AGENT_API_KEY}


@app.get("/extension.zip")
def extension_zip():
    import io
    import zipfile
    buf = io.BytesIO()
    root = config.BASE_DIR / "extension"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(root.rglob("*")):
            if f.is_file():
                z.write(f, "zatlann-vids/" + f.relative_to(root).as_posix())
    return Response(buf.getvalue(), media_type="application/zip",
                    headers={"Content-Disposition": 'attachment; filename="zatlann-vids-extension.zip"'})


@app.exception_handler(Exception)
async def errors(request, exc):
    return JSONResponse({"detail": str(exc)[:500]}, status_code=500)
