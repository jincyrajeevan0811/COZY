from .base import *  # noqa: F401,F403
from .base import ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, STORAGES, env, env_bool

DEBUG = False
SECRET_KEY = env("DJANGO_SECRET_KEY", required=True)
if SECRET_KEY.startswith("insecure"):
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured("Set a strong DJANGO_SECRET_KEY in production.")

# HTTPS / cookies
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = int(env("SECURE_HSTS_SECONDS", "31536000"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
X_FRAME_OPTIONS = "DENY"

STORAGES = {
    **STORAGES,
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# ---------------------------------------------------------------------------
# Vercel (detected through Vercel's system environment variables)
# ---------------------------------------------------------------------------
IS_VERCEL = bool(env("VERCEL", ""))
if IS_VERCEL:
    for host in (env("VERCEL_URL", ""), env("VERCEL_PROJECT_PRODUCTION_URL", ""), env("VERCEL_BRANCH_URL", "")):
        if host:
            ALLOWED_HOSTS.append(host)
            CSRF_TRUSTED_ORIGINS.append(f"https://{host}")
    ALLOWED_HOSTS.append(".vercel.app")
    # Vercel runs collectstatic at build time and serves /static/ from its CDN.
    STORAGES = {**STORAGES, "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}}
    # Vercel's request body limit is 4.5 MB, so keep uploads below it.
    MAX_IMAGE_UPLOAD_MB = min(MAX_IMAGE_UPLOAD_MB, 4)  # noqa: F405
    DEMO_AUTO_SEED = False
    # No permanent disk on Vercel: keep uploads in the database unless S3-compatible storage is configured
    if not env("S3_BUCKET", ""):
        STORAGES = {**STORAGES, "default": {"BACKEND": "apps.core.storage.DatabaseStorage"}}
