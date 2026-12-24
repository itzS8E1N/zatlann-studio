"""Tiny file-based job store. Each job = data/jobs/<id>/job.json + its files."""
import json
import threading
import time
import traceback
import uuid
from concurrent.futures import ThreadPoolExecutor

from . import config

_pool = ThreadPoolExecutor(max_workers=3)
_locks = {}
_glock = threading.Lock()


def _lock(jid):
    with _glock:
        return _locks.setdefault(jid, threading.RLock())


class Job:
    def __init__(self, jid):
        self.id = jid
        self.dir = config.JOBS_DIR / jid
        self.path = self.dir / "job.json"

    # ---- state ----
    def load(self):
        with _lock(self.id):
            return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self, state):
        with _lock(self.id):
            state["updated"] = time.time()
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path)

    def update(self, **kw):
        with _lock(self.id):
            s = self.load()
            s.update(kw)
            self.save(s)
            return s

    def mutate(self, fn):
        with _lock(self.id):
            s = self.load()
            fn(s)
            self.save(s)
            return s

    def log(self, msg):
        def f(s):
            s.setdefault("log", []).append({"t": time.time(), "msg": msg})
            s["log"] = s["log"][-200:]
            s["message"] = msg
        self.mutate(f)

    def progress(self, pct, label=None):
        """0-100 for the progress bar in the UI (None hides it)."""
        self.update(progress=None if pct is None else max(0, min(100, int(pct))), progress_label=label)

    def url(self, path):
        rel = path.relative_to(self.dir).as_posix() if hasattr(path, "relative_to") else path
        return f"/files/{self.id}/{rel}?v={int(time.time())}"


def create(kind, title, options):
    jid = time.strftime("%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    job = Job(jid)
    job.dir.mkdir(parents=True)
    job.save({"id": jid, "kind": kind, "title": title, "status": "queued", "stage": "",
              "message": "", "options": options, "created": time.time(), "log": [], "result": {}})
    return job


def get(jid):
    j = Job(jid)
    if not j.path.exists():
        raise KeyError(jid)
    return j


def list_all():
    out = []
    for p in sorted(config.JOBS_DIR.glob("*/job.json"), reverse=True)[:100]:
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
            row = {k: s.get(k) for k in ("id", "kind", "title", "status", "stage", "message", "created", "progress")}
            r, o = s.get("result") or {}, s.get("options") or {}
            row["thumb"] = r.get("final_thumb") or r.get("thumb") or r.get("cover") or ((r.get("thumbs") or [None])[0])
            row["parent"] = o.get("parent")
            row["part"] = o.get("part")
            out.append(row)
        except Exception:
            pass
    return out


def run(job, stage, fn, *args, done_status="done"):
    """Run fn(job, *args) in background with status bookkeeping."""
    job.update(status="running", stage=stage, error=None, progress=None, progress_label=None)

    def wrapper():
        try:
            result_status = fn(job, *args)
            job.update(status=result_status or done_status, progress=None, progress_label=None)
            notify(job)
        except Exception as e:  # noqa
            traceback.print_exc()
            job.log(f"❌ အမှား: {e}")
            job.update(status="error", error=str(e)[:1500], progress=None)
            notify(job)
    _pool.submit(wrapper)


def notify(job):
    """Mac app: a macOS notification when a video is ready or needs you (so you can do other things meanwhile)."""
    import subprocess
    import sys
    if not config.LOCAL_MODE or sys.platform != "darwin":
        return
    try:
        s = job.load()
        if s.get("kind") not in ("recap", "movie"):
            return
        msg = {"done": "Video ထွက်ပါပြီ ✅", "need_choice": "ရွေးပေးဖို့ လိုတယ်", "review_script": "Script စစ်ပေးပါ", "error": "အမှား ဖြစ်သွားတယ်"}.get(s.get("status"))
        if not msg or (s.get("kind") == "movie" and s.get("status") == "done"):
            return
        title = str(s.get("title") or "ZatLann")[:80].replace('"', "'").replace("\\", "")
        subprocess.Popen(["osascript", "-e", f'display notification "{title}" with title "ZatLann Studio" subtitle "{msg}" sound name "Glass"'])
    except Exception:  # a notification is a nice-to-have
        pass


def recover_interrupted():
    """At start-up: a job still marked running/queued was cut off when the app closed — nothing is working on it.
    Mark it as stopped so the page shows 'Try again' (which continues from the step where it stopped)."""
    for p in config.JOBS_DIR.glob("*/job.json"):
        try:
            j = Job(p.parent.name)
            s = j.load()
            if s.get("status") in ("running", "queued"):
                j.log("⏸️ App ပိတ်သွားလို့ ရပ်သွားတယ် — 🔄 ပြန်စမ်း နှိပ်ရင် ဒီအဆင့်ကနေ ဆက်လုပ်မယ်")
                j.update(status="error", error="App ပိတ်သွားလို့ ရပ်သွားတယ် — ပြန်စမ်း နှိပ်ရင် ရပ်ခဲ့တဲ့နေရာကနေ ဆက်လုပ်မယ်",
                         progress=None, progress_label=None)
        except Exception:  # noqa
            pass


recover_interrupted()
