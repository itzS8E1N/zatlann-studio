"""Split the original sound into voices and background (music, effects) with Demucs, on this Mac.
Used to drop the original people's voices but keep the background music under the Burmese narration."""
import shutil
import subprocess
import sys
from pathlib import Path

from ..pipeline import media


def available():
    try:
        import demucs  # noqa: F401
        return True
    except Exception:  # noqa
        return False


def background_video(src: Path, work: Path, log=None) -> Path:
    """→ a copy of `src` whose sound is only the background (voices removed). Cached next to the job."""
    src = Path(src)
    out = work / f"{src.stem}_bg.mp4"
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    info = media.probe(src)
    if not info.get("has_audio"):
        return src
    tmp = work / "sep"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    wav = tmp / "orig.wav"
    media.run(["-i", src, "-vn", "-ac", "2", "-ar", "44100", wav])
    if log:
        log("🎚️ မူရင်းအသံကို လူပြောသံ / နောက်ခံ တီးလုံး ခွဲနေတယ် (Demucs)...")
    r = subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-d", "cpu",
                        "-j", "2", "-o", str(tmp), str(wav)], capture_output=True, text=True)
    bg = tmp / "htdemucs" / "orig" / "no_vocals.wav"
    if r.returncode != 0 or not bg.exists():
        raise RuntimeError("Demucs: " + (r.stderr or r.stdout)[-600:])
    media.run(["-i", src, "-i", bg, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-shortest", out])
    shutil.rmtree(tmp, ignore_errors=True)
    return out
