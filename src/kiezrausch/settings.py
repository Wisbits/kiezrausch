"""Django settings for the pipeline: the admin and the pipeline apps."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path

from kiezrausch.config import ConfigError, load_config


BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from .env without overriding the real environment."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        key, separator, value = line.strip().partition("=")
        if separator and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_dotenv(BASE_DIR / ".env")


def _config_path() -> Path:
    """KIEZRAUSCH_CONFIG if set, else config.toml in the repo root."""
    if "KIEZRAUSCH_CONFIG" in os.environ:
        return Path(os.environ["KIEZRAUSCH_CONFIG"])
    path = BASE_DIR / "config.toml"
    if not path.exists():
        raise ConfigError(
            f"{path} not found. Copy config.example.toml to config.toml and edit it."
        )
    return path


# What defines this instance: see config.example.toml.
CONFIG = load_config(_config_path())
INSTANCE_CITY = CONFIG.instance.city
SOURCES = CONFIG.sources
ENABLED_SOURCES = CONFIG.enabled_names

# Setting KIEZRAUSCH_DOMAIN (server only) switches on production behaviour.
DOMAIN = os.environ.get("KIEZRAUSCH_DOMAIN", "")

SECRET_KEY = os.environ.get(
    "KIEZRAUSCH_SECRET_KEY",
    "development-only-secret-key-change-before-deployment",
)
DEBUG = not DOMAIN
ALLOWED_HOSTS = [DOMAIN] if DOMAIN else []
if DOMAIN:
    if SECRET_KEY.startswith("development-only"):
        raise RuntimeError("Set KIEZRAUSCH_SECRET_KEY when KIEZRAUSCH_DOMAIN is set.")
    CSRF_TRUSTED_ORIGINS = [f"https://{DOMAIN}"]
    # Assumes a reverse proxy that terminates TLS and sets X-Forwarded-Proto.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Browsers cache HSTS for this long and cannot be told to forget it sooner.
    # One week while the setup is new; raise to a year once it has held.
    SECURE_HSTS_SECONDS = 7 * 24 * 3600

# The admin lives at /<ADMIN_PATH>/. On a server, set KIEZRAUSCH_ADMIN_PATH to a
# long random value, so the login page is not at a guessable address.
ADMIN_PATH = os.environ.get("KIEZRAUSCH_ADMIN_PATH", "admin").strip("/")
if not re.fullmatch(r"[A-Za-z0-9_-]+", ADMIN_PATH):
    raise RuntimeError("KIEZRAUSCH_ADMIN_PATH takes letters, digits, - and _ only.")

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "ninja",  # serves its bundled Swagger UI instead of loading it from a CDN
    "kiezrausch.bvvs",
    "kiezrausch.pipelines",
    "kiezrausch.sources",
    "kiezrausch.extractions",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "kiezrausch.middleware.content_security_policy",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "kiezrausch.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "kiezrausch.wsgi.application"
ASGI_APPLICATION = "kiezrausch.asgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("KIEZRAUSCH_DB_PATH", BASE_DIR / "db.sqlite3"),
        # Wait for locks when two processes write at once.
        "OPTIONS": {"timeout": 20},
    }
}

AUTH_PASSWORD_VALIDATORS: list[dict[str, str]] = []

LANGUAGE_CODE = "en-us"
TIME_ZONE = CONFIG.instance.timezone
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = Path(os.environ.get("KIEZRAUSCH_STATIC_ROOT", BASE_DIR / "staticfiles"))
# Production serves hashed file names so browsers never keep a stale file after
# an update; run collectstatic before starting the app. Development and tests
# keep plain names.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"
        if DOMAIN
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Pipeline runtime configuration
DATA_DIR = Path(os.environ.get("KIEZRAUSCH_DATA_DIR", BASE_DIR / ".kiezrausch"))
HTTP_USER_AGENT = os.environ.get(
    "KIEZRAUSCH_HTTP_USER_AGENT", CONFIG.instance.user_agent
)
OPARL_REQUEST_DELAY_SECONDS = float(os.environ.get("KIEZRAUSCH_OPARL_DELAY", "0.2"))
NOMINATIM_URL = os.environ.get(
    "KIEZRAUSCH_NOMINATIM_URL", "https://nominatim.openstreetmap.org/search"
)
LLM_PROVIDER = CONFIG.llm.provider
MAX_USD_FINDINGS = CONFIG.llm.max_usd_findings
MAX_USD_TOPICS = CONFIG.llm.max_usd_topics
# config.toml names the model the prompts were verified against; the env var is
# for local experiments only.
EXTRACTION_MODEL = os.environ.get("KIEZRAUSCH_EXTRACTION_MODEL") or CONFIG.llm.model
if EXTRACTION_MODEL != CONFIG.llm.model:
    logging.getLogger(__name__).warning(
        "KIEZRAUSCH_EXTRACTION_MODEL=%s overrides the verified model %s from config.",
        EXTRACTION_MODEL,
        CONFIG.llm.model,
    )
LOGIN_URL = "admin:login"
