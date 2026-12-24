"""Download videos (yt-dlp) and search TikTok / YouTube / Bilibili for duplicates & original sources."""
import re
from pathlib import Path
from urllib.parse import quote

from .. import config

MY_RE = re.compile(r"[က-႟]")


def _ydl_opts(extra=None):
    o = {"quiet": True, "no_warnings": True, "noplaylist": True, "socket_timeout": 30}
    if config.COOKIES_FILE and Path(config.COOKIES_FILE).exists():
        o["cookiefile"] = config.COOKIES_FILE
    o.update(extra or {})
    return o


def download(url, out_dir: Path, name="source", max_height=1920):
    from yt_dlp import YoutubeDL
    h = int(max_height)
    opts = _ydl_opts({
        "outtmpl": str(out_dir / f"{name}.%(ext)s"),
        "format": f"bv*[height<={h}][ext=mp4]+ba[ext=m4a]/bv*[height<={h}]+ba/b",
        "merge_output_format": "mp4",
    })
    with YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
    files = sorted(out_dir.glob(f"{name}.*"), key=lambda p: p.stat().st_size, reverse=True)
    files = [f for f in files if f.suffix in (".mp4", ".mkv", ".webm", ".mov")]
    if not files:
        raise RuntimeError("video ဒေါင်းလို့ မရပါ")
    path = files[0]
    if path.suffix != ".mp4":
        from .media import run
        mp4 = out_dir / f"{name}.mp4"
        run(["-i", path, "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-c:a", "aac", mp4])
        path = mp4
    keep = ("title", "description", "uploader", "duration", "webpage_url", "thumbnail", "tags", "extractor_key")
    return path, {k: info.get(k) for k in keep}


def _flat_search(prefix, query, n=8):
    from yt_dlp import YoutubeDL
    try:
        with YoutubeDL(_ydl_opts({"extract_flat": True, "skip_download": True, "socket_timeout": 15})) as y:
            res = y.extract_info(f"{prefix}{n}:{query}", download=False)
    except Exception as e:  # noqa
        return [], str(e)[:200]
    out = []
    for e in res.get("entries") or []:
        url = e.get("url") or e.get("webpage_url") or ""
        if prefix.startswith("yt") and url and not url.startswith("http"):
            url = f"https://www.youtube.com/watch?v={url}"
        thumbs = e.get("thumbnails") or []
        out.append({"title": e.get("title"), "url": url, "duration": e.get("duration"),
                    "channel": e.get("channel") or e.get("uploader"),
                    "thumb": (thumbs[-1].get("url") if thumbs else e.get("thumbnail"))})
    return out, None


def search_sources(keywords):
    """Find the full/original video on YouTube and Bilibili."""
    results = []
    for q in (keywords.get("en") or [])[:2]:
        items, err = _flat_search("ytsearch", q)
        results += [dict(i, site="YouTube", query=q) for i in items]
    for q in (keywords.get("zh") or [])[:1] + (keywords.get("en") or [])[:1]:
        items, err = _flat_search("bilisearch", q, 6)
        results += [dict(i, site="Bilibili", query=q) for i in items]
    seen, uniq = set(), []
    for r in results:
        if r["url"] and r["url"] not in seen:
            seen.add(r["url"])
            uniq.append(r)
    return uniq[:24]


def _netscape_cookies(path):
    cookies = []
    for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith("#") or not line.strip():
            if not line.startswith("#HttpOnly_"):
                continue
            line = line[len("#HttpOnly_"):]
        p = line.split("\t")
        if len(p) >= 7 and "tiktok" in p[0]:
            cookies.append({"name": p[5], "value": p[6].strip(), "domain": p[0], "path": p[2],
                            "secure": p[3] == "TRUE"})
    return cookies


def tiktok_search(queries, limit=24):
    """Best-effort headless TikTok search. Returns (items, error)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return [], "playwright မထည့်ထားလို့ TikTok ကို auto မရှာနိုင်ပါ — link တွေနဲ့ ကိုယ်တိုင်စစ်ပါ"
    items, err = [], None
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, args=["--no-sandbox"])
            ctx = b.new_context(locale="en-US", viewport={"width": 1280, "height": 900},
                                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                           "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
            if config.COOKIES_FILE and Path(config.COOKIES_FILE).exists():
                ctx.add_cookies(_netscape_cookies(config.COOKIES_FILE))
            page = ctx.new_page()
            for q in queries[:2]:
                page.goto(f"https://www.tiktok.com/search/video?q={quote(q)}", timeout=25000)
                try:   # wait for results instead of a fixed pause
                    page.wait_for_selector('a[href*="/video/"]', timeout=9000)
                except Exception:  # noqa
                    pass
                page.mouse.wheel(0, 2500)
                page.wait_for_timeout(1500)
                found = page.evaluate("""() => [...document.querySelectorAll('a[href*="/video/"]')].map(a => {
                    const card = a.closest('[data-e2e="search_video-item"]') || a.closest('div[class*="DivItemContainer"]') || a.parentElement;
                    const img = card ? card.querySelector('img') : null;
                    return {url: a.href.split('?')[0], text: (card ? card.innerText : a.innerText || '').slice(0, 300),
                            alt: img ? (img.alt || '') : '', thumb: img ? img.src : ''};
                })""")
                for f in found:
                    f["query"] = q
                items += found
            b.close()
    except Exception as e:  # noqa
        err = f"TikTok auto ရှာတာ မအောင်မြင်ပါ ({str(e)[:120]}) — link တွေနဲ့ ကိုယ်တိုင်စစ်ပါ"
    seen, out = set(), []
    for it in items:
        if it["url"] in seen:
            continue
        seen.add(it["url"])
        txt = f"{it.get('text', '')} {it.get('alt', '')}"
        it["burmese"] = bool(MY_RE.search(txt))
        out.append(it)
    out.sort(key=lambda x: not x["burmese"])
    if not out and not err:
        err = "TikTok က ရလဒ်မပြပါ (login လိုနိုင်) — COOKIES_FILE ထည့်ရင် ပိုရှာနိုင်တယ်"
    return out[:limit], err


def search_links(keywords):
    links = []
    for q in (keywords.get("my") or [])[:3]:
        links.append({"site": "TikTok (မြန်မာ)", "query": q, "url": f"https://www.tiktok.com/search/video?q={quote(q)}"})
    for q in (keywords.get("en") or [])[:2]:
        links.append({"site": "TikTok", "query": q, "url": f"https://www.tiktok.com/search/video?q={quote(q)}"})
        links.append({"site": "YouTube", "query": q, "url": f"https://www.youtube.com/results?search_query={quote(q)}"})
    for q in (keywords.get("zh") or [])[:2]:
        links.append({"site": "Douyin", "query": q, "url": f"https://www.douyin.com/search/{quote(q)}"})
        links.append({"site": "Bilibili", "query": q, "url": f"https://search.bilibili.com/all?keyword={quote(q)}"})
    return links
