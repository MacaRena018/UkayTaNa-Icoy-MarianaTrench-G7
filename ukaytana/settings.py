import os
from pathlib import Path
from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ImproperlyConfigured("Set SECRET_KEY in your .env file.")

DEBUG = os.getenv("DEBUG", "False").lower() in {"true", "1", "yes"}
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "dashboard",
    "listings",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "ukaytana.urls"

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

WSGI_APPLICATION = "ukaytana.wsgi.application"

database_variables = ("DB_NAME", "DB_USER", "DB_PASSWORD", "DB_HOST")
missing_database_variables = [
    name for name in database_variables if not os.getenv(name)
]
if missing_database_variables:
    missing = ", ".join(missing_database_variables)
    raise ImproperlyConfigured(f"Set PostgreSQL settings in .env: {missing}.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["DB_NAME"],
        "USER": os.environ["DB_USER"],
        "PASSWORD": os.environ["DB_PASSWORD"],
        "HOST": os.environ["DB_HOST"],
        "PORT": os.getenv("DB_PORT", "5432"),
        "OPTIONS": {"sslmode": os.getenv("DB_SSLMODE", "require")},
        "CONN_MAX_AGE": 60,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Asia/Manila"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

supabase_storage_env = {
    "bucket_name": os.getenv("SUPABASE_STORAGE_BUCKET", "").strip(),
    "endpoint_url": os.getenv("SUPABASE_S3_ENDPOINT_URL", "").strip(),
    "region_name": os.getenv("SUPABASE_S3_REGION", "").strip(),
    "access_key": os.getenv("SUPABASE_S3_ACCESS_KEY_ID", "").strip(),
    "secret_key": os.getenv("SUPABASE_S3_SECRET_ACCESS_KEY", "").strip(),
}
configured_storage_values = {
    name: value for name, value in supabase_storage_env.items() if value
}

if configured_storage_values and len(configured_storage_values) != len(
    supabase_storage_env
):
    missing_storage_values = sorted(
        set(supabase_storage_env) - set(configured_storage_values)
    )
    raise ImproperlyConfigured(
        "Set all Supabase Storage settings in .env; missing: "
        + ", ".join(missing_storage_values)
        + "."
    )

if configured_storage_values:
    if not DEBUG and not supabase_storage_env["endpoint_url"].startswith("https://"):
        raise ImproperlyConfigured(
            "Supabase Storage must use an HTTPS endpoint when DEBUG is False."
        )
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                **supabase_storage_env,
                "addressing_style": "path",
                "signature_version": "s3v4",
                "querystring_auth": True,
                "querystring_expire": 3600,
                "file_overwrite": False,
            },
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
elif DEBUG:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
else:
    raise ImproperlyConfigured(
        "Configure Supabase Storage in .env when DEBUG is False."
    )

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.CustomUser"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "login"

SMTP_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_BACKEND = os.getenv("EMAIL_BACKEND") or (
    "django.core.mail.backends.console.EmailBackend"
    if DEBUG
    else SMTP_BACKEND
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
try:
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
except ValueError as exc:
    raise ImproperlyConfigured("EMAIL_PORT must be an integer.") from exc
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv(
    "EMAIL_USE_TLS", "false" if DEBUG else "true"
).lower() in {"true", "1", "yes"}
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "false").lower() in {
    "true",
    "1",
    "yes",
}
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "").strip()
if DEBUG and not DEFAULT_FROM_EMAIL:
    DEFAULT_FROM_EMAIL = "webmaster@localhost"

if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured("Use either EMAIL_USE_TLS or EMAIL_USE_SSL, not both.")

if not DEBUG and EMAIL_BACKEND == SMTP_BACKEND:
    missing_email_settings = [
        name
        for name, value in (
            ("EMAIL_HOST", EMAIL_HOST),
            ("DEFAULT_FROM_EMAIL", DEFAULT_FROM_EMAIL),
        )
        if not value
    ]
    if missing_email_settings:
        raise ImproperlyConfigured(
            "Set production email settings in .env: "
            + ", ".join(missing_email_settings)
            + "."
        )
    if not (EMAIL_USE_TLS or EMAIL_USE_SSL):
        raise ImproperlyConfigured(
            "Enable TLS or SSL for production SMTP email."
        )