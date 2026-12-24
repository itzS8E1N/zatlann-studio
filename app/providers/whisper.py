"""Free speech-to-text on this server (faster-whisper, CPU). Replaces Gemini for listening to videos and movies."""
import threading

from .. import config, settings

_model = None
_name = None
_lock = threading.Lock()


def available():
    try:
        import faster_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def wanted():
    """Whisper listens only when chosen, or as a fallback when Gemini has no key."""
    if not available():
        return False
    if settings.load().get("transcriber", "gemini") == "whisper":
        return True
    return not config.GEMINI_API_KEYS


def _load():
    global _model, _name
    name = settings.load().get("whisper_model") or config.WHISPER_MODEL
    if _model is None or _name != name:
        from faster_whisper import WhisperModel
        _model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=config.WHISPER_THREADS,
                              download_root=str(config.WHISPER_DIR))
        _name = name
    return _model


def transcribe(path, total=None, progress=None, language=None):
    """→ {"language", "has_speech", "segments": [{"start", "end", "text"}]}. One file at a time (CPU bound)."""
    with _lock:
        model = _load()
        segs, info = model.transcribe(str(path), beam_size=1, vad_filter=True, language=language,
                                      condition_on_previous_text=False,
                                      vad_parameters={"min_silence_duration_ms": 400})
        out = []
        for sg in segs:
            t = sg.text.strip()
            if t:
                out.append({"start": round(sg.start, 2), "end": round(sg.end, 2), "text": t})
            if progress and total:
                progress(min(99.0, sg.end / total * 100))
    return {"language": info.language, "has_speech": bool(out), "segments": out}
