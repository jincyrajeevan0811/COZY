"""
Base settings for the COZY fashion jewellery platform.

Environment-specific values are read from environment variables (see .env.example).
Never commit real secrets to source control.
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv is optional at runtime
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent.parent

if load_dotenv:
    load_dotenv(BASE_DIR / ".env")


def env(key, default=None, required=False):
    value = os.environ.get(key, default)
    if required and (value is None or value == ""):
        raise ImproperlyConfigured(f"Environment variable {key} is required.")
    return value


def env_bool(key, default=False):
    value = os.environ.get(key)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def env_list(key, default=""):
    return [item.strip() for item in os.environ.get(key, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "insecure-dev-key-change-me")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "django.contrib.sitemaps",
    # COZY apps
    "apps.core",
    "apps.accounts",
    "apps.categories",
    "apps.products",
    "apps.inventory",
    "apps.cart",
    "apps.wishlist",
    "apps.coupons",
    "apps.shipping",
    "apps.orders",
    "apps.payments",
    "apps.reviews",
    "apps.notifications",
    "apps.support",
    "apps.website_settings",
    "apps.dashboard",
    "apps.reports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.ServerlessSetupCheckMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

try:  # whitenoise is used in production; skip silently if not installed in dev
    import whitenoise  # noqa: F401
except ImportError:
    MIDDLEWARE.remove("whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.website_settings.context_processors.site_context",
            ],
            "builtins": ["apps.core.templatetags.cozy_tags"],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Database: DATABASE_URL (MySQL/TiDB or Postgres), MySQL via DB_* settings, or SQLite for local development
# ---------------------------------------------------------------------------
DB_ENGINE = env("DB_ENGINE", "sqlite").lower()
DATABASE_URL = env("DATABASE_URL", "")


def _database_from_url(url):
    """postgres://user:pass@host:port/name?sslmode=require  or  mysql://… → Django DATABASES entry."""
    from urllib.parse import parse_qsl, unquote, urlparse

    parsed = urlparse(url)
    engines = {"postgres": "django.db.backends.postgresql", "postgresql": "django.db.backends.postgresql",
               "mysql": "apps.core.db_backends.mysql"}
    scheme = parsed.scheme.split("+")[0]
    if scheme not in engines:
        raise ImproperlyConfigured(f"Unsupported DATABASE_URL scheme: {parsed.scheme}")
    config = {
        "ENGINE": engines[scheme],
        "NAME": unquote(parsed.path.lstrip("/")),
        "USER": unquote(parsed.username or ""),
        "PASSWORD": unquote(parsed.password or ""),
        "HOST": parsed.hostname or "",
        "PORT": str(parsed.port or ""),
        "OPTIONS": dict(parse_qsl(parsed.query)),
        # Serverless: don't keep connections between requests
        "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "0")),
    }
    if scheme in ("postgres", "postgresql"):
        # Works with transaction-mode connection poolers (Supabase pooler port 6543, Neon pooled URLs)
        config["DISABLE_SERVER_SIDE_CURSORS"] = True
    else:
        # MySQL / MySQL-compatible (TiDB Cloud, Aiven, Railway, own server)
        opts = config["OPTIONS"]
        ssl_flag = ""
        for key in ("ssl-mode", "ssl_mode", "sslmode", "ssl"):
            ssl_flag = ssl_flag or str(opts.pop(key, ""))
        opts.setdefault("charset", "utf8mb4")
        opts.setdefault("init_command", "SET sql_mode='STRICT_TRANS_TABLES'")
        cloud_host = config["HOST"].endswith((".tidbcloud.com", ".aivencloud.com", ".psdb.cloud"))
        if cloud_host or ssl_flag.lower() in ("1", "true", "require", "required", "verify_ca", "verify_identity"):
            try:
                import certifi

                opts["ssl"] = {"ca": certifi.where()}  # encrypted + verified connection
            except ImportError:
                opts["ssl"] = {}
    return config


if DATABASE_URL:
    DATABASES = {"default": _database_from_url(DATABASE_URL)}
elif DB_ENGINE == "mysql":
    DATABASES = {
        "default": {
            "ENGINE": "apps.core.db_backends.mysql",  # Django's MySQL backend, TiDB-compatible
            "NAME": env("DB_NAME", "cozy"),
            "USER": env("DB_USER", "cozy"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "127.0.0.1"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
            },
            "CONN_MAX_AGE": int(env("DB_CONN_MAX_AGE", "60")),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["apps.accounts.backends.EmailBackend"]
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "home"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.ScryptPasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_RATE_LIMIT_ATTEMPTS = int(env("LOGIN_RATE_LIMIT_ATTEMPTS", "5"))
LOGIN_RATE_LIMIT_WINDOW = int(env("LOGIN_RATE_LIMIT_WINDOW", "900"))  # seconds

SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # JS reads the token for AJAX requests

# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "en-in"
TIME_ZONE = env("TIME_ZONE", "Asia/Kolkata")
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static and media files
# ---------------------------------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
MAX_IMAGE_UPLOAD_MB = int(env("MAX_IMAGE_UPLOAD_MB", "5"))

# Serverless hosts (Vercel) have no permanent disk, so uploaded images must go to object storage.
S3_BUCKET = env("S3_BUCKET", "")
MEDIA_STORAGE = env("MEDIA_STORAGE", "").lower()  # "database" keeps uploads in the database
if MEDIA_STORAGE == "database" and not S3_BUCKET:
    STORAGES["default"] = {"BACKEND": "apps.core.storage.DatabaseStorage"}
if S3_BUCKET:
    # Newer boto3 adds checksums that some S3-compatible services (Supabase, R2) reject
    os.environ.setdefault("AWS_REQUEST_CHECKSUM_CALCULATION", "when_required")
    os.environ.setdefault("AWS_RESPONSE_CHECKSUM_VALIDATION", "when_required")
    INSTALLED_APPS.append("storages")
    STORAGES["default"] = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": S3_BUCKET,
            "endpoint_url": env("S3_ENDPOINT_URL", "") or None,
            "access_key": env("S3_ACCESS_KEY_ID", ""),
            "secret_key": env("S3_SECRET_ACCESS_KEY", ""),
            "region_name": env("S3_REGION", "") or None,
            # Public URL prefix without https://, e.g. <ref>.supabase.co/storage/v1/object/public/cozy-media
            "custom_domain": env("S3_PUBLIC_DOMAIN", "") or None,
            "querystring_auth": False,
            "file_overwrite": False,
            "default_acl": None,
            "addressing_style": "path",
        },
    }

# ---------------------------------------------------------------------------
# Cache (Redis if configured, otherwise local memory)
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL", "")
if REDIS_URL:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}}
else:
    CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache", "LOCATION": "cozy"}}

# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "COZY <no-reply@cozy.local>")
SERVER_EMAIL = DEFAULT_FROM_EMAIL
SITE_URL = env("SITE_URL", "http://127.0.0.1:8000").rstrip("/")

# ---------------------------------------------------------------------------
# Payments (Razorpay) — start in TEST mode
# ---------------------------------------------------------------------------
RAZORPAY_KEY_ID = env("RAZORPAY_KEY_ID", "")
RAZORPAY_KEY_SECRET = env("RAZORPAY_KEY_SECRET", "")
RAZORPAY_WEBHOOK_SECRET = env("RAZORPAY_WEBHOOK_SECRET", "")
CRON_SECRET = env("CRON_SECRET", "")
UNPAID_ORDER_TIMEOUT_MINUTES = int(env("UNPAID_ORDER_TIMEOUT_MINUTES", "30"))

# ---------------------------------------------------------------------------
# Optional integrations (left blank unless configured)
# ---------------------------------------------------------------------------
WHATSAPP_API_URL = env("WHATSAPP_API_URL", "")
WHATSAPP_API_TOKEN = env("WHATSAPP_API_TOKEN", "")

# Load demo catalogue automatically after the first migrate (dev only; see website_settings/signals.py)
DEMO_AUTO_SEED = env_bool("DEMO_AUTO_SEED", False)

DJANGO_ADMIN_URL = env("DJANGO_ADMIN_URL", "secure-django-admin/")
DASHBOARD_URL = env("DASHBOARD_URL", "cozy-admin/")

MESSAGE_TAGS = {40: "danger"}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"simple": {"format": "[{levelname}] {asctime} {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "simple"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}
