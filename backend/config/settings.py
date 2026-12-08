import os
from pathlib import Path
from urllib.parse import urlparse, unquote

BASE_DIR = Path(__file__).resolve().parent.parent

# Production (Render) sets DJANGO_SECRET_KEY + DJANGO_DEBUG=0 via render.yaml.
# The fallback key is for local dev only and is labelled as such.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = os.environ.get("DJANGO_ALLOWED_HOSTS", "*").split(",")
# Render injects the public hostname; trust it without hardcoding the URL.
_render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "")
if _render_host and _render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_render_host)
CSRF_TRUSTED_ORIGINS = ["https://*.onrender.com"]
if _render_host:
    CSRF_TRUSTED_ORIGINS.append(f"https://{_render_host}")
# Render terminates TLS at its proxy.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework.authtoken",
    "desk",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    # Serves the built React app (assets + favicon) in the single-container
    # production setup; harmless in dev where Vite serves the frontend.
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Built frontend. In the production image this is /app/frontend_dist
# (FRONTEND_DIST env); locally it is frontend/dist after `npm run build`.
FRONTEND_DIST = Path(os.environ.get(
    "FRONTEND_DIST", BASE_DIR.parent / "frontend" / "dist"))
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
WHITENOISE_ROOT = FRONTEND_DIST if FRONTEND_DIST.exists() else None
WHITENOISE_INDEX_FILE = True

# DATABASE_URL=postgres://user:pass@host:5432/db  -> PostgreSQL (Docker)
# No DATABASE_URL -> local SQLite, so the app runs anywhere for a demo.
# On Render's free tier the disk is ephemeral: SQLite + Qdrant local data
# reset on redeploy/restart and the entrypoint re-seeds the demo.
_db_url = os.environ.get("DATABASE_URL", "")
if _db_url.startswith(("postgres://", "postgresql://")):
    u = urlparse(_db_url)
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": u.path.lstrip("/"),
        "USER": unquote(u.username or ""),
        "PASSWORD": unquote(u.password or ""),
        "HOST": u.hostname or "localhost",
        "PORT": u.port or 5432,
    }}
else:
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }}

# Same-origin in production (Django serves the SPA), so CORS only needs to
# be open for local dev against the Vite server.
CORS_ALLOW_ALL_ORIGINS = DEBUG
USE_TZ = True
TIME_ZONE = "Asia/Kolkata"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    # Phase 3: every API endpoint needs a logged-in agent (DRF token auth).
    # Only /api/health/ and /api/auth/login/ opt out explicitly.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.TokenAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
if GEMINI_API_KEY.lower() in {"disabled", "none", "placeholder", "changeme"}:
    GEMINI_API_KEY = ""  # some hosts force a value; these mean "no key"

# Embeddings + Qdrant (Phase 2). QDRANT_URL set -> server mode (docker
# compose). Empty -> Qdrant local embedded mode at QDRANT_PATH, so the app
# runs with no Docker. Retrieval falls back to TF-IDF if either is down.
EMBEDDING_MODEL = os.environ.get(
    "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
FASTEMBED_CACHE_DIR = os.environ.get("FASTEMBED_CACHE_DIR", "")
QDRANT_URL = os.environ.get("QDRANT_URL", "")
QDRANT_PATH = Path(os.environ.get("QDRANT_PATH", BASE_DIR / "qdrant_data"))
