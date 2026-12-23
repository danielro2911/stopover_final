"""Django settings for StopOver.

Configuration comes from environment variables (optionally from a local ".env" file).
All tunable planning assumptions (speeds, buffer, breaks, ...) live in the STOPOVER dict below.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv(BASE_DIR / ".env")


def env(name, default=""):
    return os.environ.get(name, default)


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [h.strip() for h in env("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in env("DJANGO_CSRF_TRUSTED_ORIGINS").split(",") if o.strip()]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "pois",
    "trips",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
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

if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER", "stopover"),
            "PASSWORD": env("POSTGRES_PASSWORD", "stopover"),
            "HOST": env("POSTGRES_HOST", "localhost"),
            "PORT": env("POSTGRES_PORT", "5432"),
            "OPTIONS": {
            "sslmode": env("POSTGRES_SSLMODE", "prefer"),
            },
        }
    }
else:  # quick try-out without a database server
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

LANGUAGE_CODE = "en"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 90  # guests stay "logged in" for the lifetime of a trip

# Planning assumptions (requirements: "Assumptions for the time calculation")
STOPOVER = {
    # Average speeds in km/h, used when no routing service answers (and for detour estimates).
    "SPEED_KMH": {"car": 75.0, "bike": 15.0, "hike": 4.0},
    # Speed used to convert a detour distance into minutes (local roads are slower than the main route).
    "DETOUR_SPEED_KMH": {"car": 50.0, "bike": 15.0, "hike": 4.0},
    # Road distance = straight-line distance x factor (only for the fallback estimate).
    "CIRCUITY": {"car": 1.3, "bike": 1.25, "hike": 1.2},
    # How far (km) a POI may be from the route to be suggested, per transport mode.
    "CORRIDOR_KM": {"car": 25.0, "bike": 8.0, "hike": 3.0},
    "SUGGESTIONS_PER_LEG": 6,
    "BUFFER": 0.10,            # 10 % time reserve
    "WARN_THRESHOLD": 0.90,    # utilisation above this = "tight"
    "BREAK_EVERY_MIN": 120,    # a break after this many minutes of continuous travel ...
    "BREAK_MIN": 15,           # ... lasting this long (car and bike only)
    "BREAK_MODES": ["car", "bike"],
    "DAILY_START_HOUR": 9,     # start of day 2, 3, ... (day 1 starts at the trip start time)
    "ACCEPT_MIN_NET_VOTES": 1,  # a stop counts as "confirmed" if (thumbs up - thumbs down) >= this
    "MAX_MEMBERS": 6,
    "TRIP_TTL_DAYS": 90,
    "JOIN_RATE_LIMIT": (10, 600),  # max attempts per window (seconds) and IP
    "ORS_API_KEY": env("ORS_API_KEY"),
    "ONLINE_GEOCODING": env("ONLINE_GEOCODING", "1") == "1",
    "USER_AGENT": "StopOver-student-project/1.0 (set your contact address here)",
    "POI_CSV": BASE_DIR / "data" / "pois.csv",
    "CATEGORY_CSV": BASE_DIR / "data" / "categories.csv",
    "PLACES_CSV": BASE_DIR / "data" / "places.csv",
}
