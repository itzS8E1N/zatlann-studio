"""Home-screen icons. Uses the uploaded logo if there is one, otherwise an orange play mark."""
import io

from PIL import Image, ImageDraw

from . import settings

_cache = {}


def make_icon(size, maskable=False):
    logo = settings.logo_path()
    key = (size, maskable, logo.stat().st_mtime if logo else 0)
    if key in _cache:
        return _cache[key]
    s = size * 4  # draw big, then shrink for smooth edges
    img = Image.new("RGB", (s, s), (14, 15, 18))
    d = ImageDraw.Draw(img)
    pad = int(s * (0.2 if maskable else 0.12))
    if logo:
        lg = Image.open(logo).convert("RGBA")
        box = s - 2 * pad
        lg.thumbnail((box, box), Image.LANCZOS)
        img.paste(lg, ((s - lg.width) // 2, (s - lg.height) // 2), lg)
    else:
        r = s - 2 * pad
        d.rounded_rectangle((pad, pad, pad + r, pad + r), radius=int(r * 0.28), fill=(255, 122, 26))
        cx, cy, t = s / 2 + r * 0.04, s / 2, r * 0.22
        d.polygon([(cx - t * 0.8, cy - t), (cx - t * 0.8, cy + t), (cx + t, cy)], fill=(255, 255, 255))
    img = img.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    _cache.clear()
    _cache[key] = buf.getvalue()
    return _cache[key]
