"""Google Vids bridge.

Google Vids has no API, so the ZatLann Chrome extension (in the owner's own logged-in Chrome) does the clicking:
  1. the story stage "vids" puts one task per scene in the queue (stored inside each job.json)
  2. the extension asks GET /api/vids/next, types the prompt into Vids → AI video → Create, waits, downloads the clip
  3. it sends the clip to POST /api/vids/{task}/result (or /fail), and the clip becomes that scene's animation.
"""
import re
import threading
import time
import uuid

from . import jobs

LEASE = 12 * 60          # a task the extension took but never finished goes back to the queue after 12 min
MAX_TRIES = 3
_lock = threading.Lock()

STYLE_HINT = {
    "fruit": "3D Pixar-style animation", "moral": "3D Pixar-style animation", "vegetable": "3D Pixar-style animation",
    "military_comedy": "3D Pixar-style cartoon animation", "horror": "cinematic realistic live-action film",
    "romance": "cinematic realistic live-action film", "history": "cinematic realistic historical film",
}


def _clean(text):
    text = re.sub(r"STRICTLY (follow|base)[^.]*\.", "", text or "", flags=re.I)
    text = re.sub(r"3D Pixar-style animation, vertical 9:16\.|Cinematic realistic film still, vertical 9:16\.", "", text)
    return re.sub(r"\s+", " ", text).strip()


def build_prompt(story, scene, preset="fruit", sec=8):
    """One self-contained English prompt for Vids 'Create' (it can't see our character sheets, so describe everyone)."""
    chars = {c["id"]: c for c in story.get("characters", [])}
    cast = [chars[c] for c in scene.get("characters", []) if c in chars]
    who = " ".join(f"{c.get('name_en') or 'Character ' + str(i + 1)}: {_clean(c.get('design_en', ''))}."
                   for i, c in enumerate(cast))
    style = STYLE_HINT.get(preset, "3D Pixar-style animation")
    p = (f"Vertical 9:16 portrait video, {style}, about {min(int(sec), 10)} seconds. "
         f"{who} Scene: {_clean(scene.get('image_prompt'))} "
         f"Action: {_clean(scene.get('video_prompt'))} "
         "Keep every character's look exactly as described. Expressive acting and reactions. "
         "No dialogue, no voices, no text, no subtitles, no logos; only ambient sound effects.")
    return p[:1900]


def enqueue(job, scene_numbers=None):
    s = job.load()
    story = s["result"]["story"]
    o = s["options"]
    tasks = {}
    for sc in story.get("scenes", []):
        if scene_numbers and sc["n"] not in scene_numbers:
            continue
        tasks[str(sc["n"])] = {"id": uuid.uuid4().hex[:12], "status": "queued", "tries": 0, "error": None,
                               "prompt": build_prompt(story, sc, o.get("preset", "fruit"), o.get("sec", 8)),
                               "updated": time.time()}

    def f(st):
        v = st["result"].setdefault("vids", {})
        v.update(tasks)
    job.mutate(f)
    return len(tasks)


def _pending(state):
    return [(n, t) for n, t in (state["result"].get("vids") or {}).items() if t["status"] in ("queued", "working")]


def next_task():
    """Oldest waiting scene across all story jobs; marks it 'working' with a lease."""
    with _lock:
        now = time.time()
        best = None
        for meta in jobs.list_all():
            if meta.get("kind") != "story" or meta.get("status") != "waiting_vids":
                continue
            j = jobs.get(meta["id"])
            st = j.load()
            for n, t in (st["result"].get("vids") or {}).items():
                stale = t["status"] == "working" and now - t.get("updated", 0) > LEASE
                if t["status"] == "queued" or stale:
                    key = (t.get("updated", 0), int(n))
                    if best is None or key < best[0]:
                        best = (key, j, n)
        if not best:
            return None
        _, j, n = best

        def f(st):
            t = st["result"]["vids"][n]
            t.update(status="working", updated=now, tries=t.get("tries", 0) + 1)
        st = j.mutate(f)
        t = st["result"]["vids"][n]
        j.log(f"🌐 Google Vids: Scene {n} ကို Chrome က ယူသွားပြီ")
        return {"task": t["id"], "job": j.id, "scene": int(n), "prompt": t["prompt"], "title": st.get("title", "")}


def find(task_id):
    for meta in jobs.list_all():
        if meta.get("kind") != "story":
            continue
        j = jobs.get(meta["id"])
        for n, t in (j.load()["result"].get("vids") or {}).items():
            if t["id"] == task_id:
                return j, n
    return None, None


def _finish_if_done(j):
    st = j.load()
    if st.get("status") == "waiting_vids" and not _pending(st):
        failed = [n for n, t in st["result"]["vids"].items() if t["status"] == "failed"]
        j.update(status="ready", stage="animate", progress=None, progress_label=None)
        j.log("✅ Google Vids clip တွေ ရပြီ" if not failed else
              f"⚠️ Google Vids: Scene {', '.join(failed)} မထွက်ပါ — prompt ပြင်ပြီး ပြန်လုပ်ပါ သို့ clip upload တင်ပါ")
    else:
        v = st["result"].get("vids") or {}
        done = sum(1 for t in v.values() if t["status"] == "done")
        j.progress(done / max(1, len(v)) * 100, f"{done}/{len(v)}")


def mark_done(j, n, clip_url):
    def f(st):
        st["result"]["vids"][n].update(status="done", error=None, updated=time.time())
        st["result"].setdefault("clips", {})[n] = clip_url
    j.mutate(f)
    j.log(f"✅ Google Vids: Scene {n} clip ရပြီ")
    _finish_if_done(j)


def mark_failed(j, n, error):
    def f(st):
        t = st["result"]["vids"][n]
        retry = t.get("tries", 0) < MAX_TRIES
        t.update(status="queued" if retry else "failed", error=str(error)[:300], updated=time.time())
    st = j.mutate(f)
    t = st["result"]["vids"][n]
    j.log(f"⚠️ Google Vids: Scene {n} — {t['error']}" + (" (ပြန်ကြိုးစားမယ်)" if t["status"] == "queued" else ""))
    _finish_if_done(j)


def cancel(j):
    def f(st):
        for t in (st["result"].get("vids") or {}).values():
            if t["status"] in ("queued", "working"):
                t.update(status="cancelled", updated=time.time())
    j.mutate(f)
    j.update(status="ready", progress=None, progress_label=None)
    j.log("⏹️ Google Vids ရပ်လိုက်ပြီ")


# ---- who is connected (the extension reports in every time it asks for work) ----
def _status_path():
    from . import config
    return config.DATA_DIR / "vids_status.json"


def seen(account):
    import json
    p = _status_path()
    p.write_text(json.dumps({"last_seen": time.time(), "account": account or ""}))


def status():
    import json
    p = _status_path()
    if not p.exists():
        return {"connected": False}
    d = json.loads(p.read_text())
    d["online"] = time.time() - d.get("last_seen", 0) < 120
    d["connected"] = True
    return d
