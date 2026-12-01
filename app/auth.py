"""Login with a long-lived cookie (works in the iPhone home-screen app), plus an API key for AI agents."""
import hashlib
import hmac
import secrets

from . import config

COOKIE = "zatlann_session"
MAX_AGE = 180 * 24 * 3600  # 180 days

# Paths anyone can open: the login page itself and the files the phone needs to install the app icon.
PUBLIC = ("/login", "/favicon.ico", "/api/login", "/health", "/manifest.webmanifest", "/sw.js", "/icon/",
          "/static/style.css", "/static/NotoSansMyanmar-Regular.ttf")


def _secret():
    p = config.DATA_DIR / "secret.key"
    if not p.exists():
        p.write_text(secrets.token_hex(32))
        p.chmod(0o600)
    return p.read_text().strip().encode()


def token():
    """Changes automatically when APP_PASSWORD changes, so old phones get logged out."""
    return hmac.new(_secret(), config.APP_PASSWORD.encode(), hashlib.sha256).hexdigest()


def enabled():
    return bool(config.APP_PASSWORD)


def check_password(pw):
    return enabled() and secrets.compare_digest(pw or "", config.APP_PASSWORD)


def is_public(path):
    return path == "/login" or any(path == p or (p.endswith("/") and path.startswith(p)) for p in PUBLIC)


def allowed(request):
    if not enabled() or is_public(request.url.path):
        return True
    c = request.cookies.get(COOKIE, "")
    if c and secrets.compare_digest(c, token()):
        return True
    key = request.headers.get("x-api-key", "")
    return bool(config.AGENT_API_KEY) and bool(key) and secrets.compare_digest(key, config.AGENT_API_KEY)
