"""Configuración base de AUDITPRO (Django 5.2 LTS + PostgreSQL 16)."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent.parent


def get_env(name: str, default: str | None = None, *, required: bool = False) -> str:
    """Obtiene una variable de entorno y falla de forma explícita si es obligatoria."""
    value = os.environ.get(name)
    if value is None or not value.strip():
        if required:
            raise ImproperlyConfigured(
                f"La variable de entorno obligatoria '{name}' no está definida o está vacía."
            )
        return "" if default is None else default
    return value.strip()


def get_env_bool(name: str, default: bool = False) -> bool:
    """Interpreta una variable de entorno booleana."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "si", "sí"}


def get_env_list(name: str, default: list[str] | None = None) -> list[str]:
    """Interpreta una lista separada por comas desde una variable de entorno."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return list(default) if default else []
    return [item.strip() for item in raw.split(",") if item.strip()]


def get_env_int(name: str, default: int) -> int:
    """Interpreta una variable de entorno entera positiva."""
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ImproperlyConfigured(
            f"La variable de entorno '{name}' debe ser un número entero válido."
        ) from exc


SECRET_KEY = get_env("DJANGO_SECRET_KEY", required=True)
DEBUG = get_env_bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = get_env_list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Aplicaciones modulares de AUDITPRO
    "apps.usuarios.apps.UsuariosConfig",
    "apps.auditores.apps.AuditoresConfig",
    "apps.instituciones.apps.InstitucionesConfig",
    "apps.cobit.apps.CobitConfig",
    "apps.auditorias.apps.AuditoriasConfig",
    "apps.evaluaciones.apps.EvaluacionesConfig",
    "apps.evidencias.apps.EvidenciasConfig",
    "apps.hallazgos.apps.HallazgosConfig",
    "apps.informes.apps.InformesConfig",
    "apps.firmas.apps.FirmasConfig",
    "apps.historial.apps.HistorialConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    # Restringe todo acceso anónimo por defecto (RF-04); las vistas públicas usan @login_not_required
    "django.contrib.auth.middleware.LoginRequiredMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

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

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# Base de datos PostgreSQL 16 (psycopg 3)
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": get_env("POSTGRES_DB", required=True),
        "USER": get_env("POSTGRES_USER", required=True),
        "PASSWORD": get_env("POSTGRES_PASSWORD", required=True),
        "HOST": get_env("DB_HOST", default="db"),
        "PORT": get_env("DB_PORT", default="5432"),
        "CONN_MAX_AGE": get_env_int("DB_CONN_MAX_AGE", default=60),
    }
}

# Modelo de usuario personalizado configurado antes de la primera migración
AUTH_USER_MODEL = "usuarios.Usuario"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internacionalización y zona horaria (Ecuador)
LANGUAGE_CODE = "es-ec"
TIME_ZONE = "America/Guayaquil"
USE_I18N = True
USE_TZ = True

# Archivos estáticos
STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# Almacenamiento privado persistente: nunca exponer evidencias ni informes por MEDIA_URL pública
PRIVATE_STORAGE_ROOT = Path(
    get_env("PRIVATE_STORAGE_ROOT", default="/var/lib/auditpro/private")
)
AUDITPRO_MAX_EVIDENCE_SIZE_MB = get_env_int("AUDITPRO_MAX_EVIDENCE_SIZE_MB", default=20)
AUDITPRO_MAX_IMAGE_SIZE_MB = get_env_int("AUDITPRO_MAX_IMAGE_SIZE_MB", default=5)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Rutas de autenticación (vistas a implementar en Fase 01)
LOGIN_URL = "usuarios:login"
LOGIN_REDIRECT_URL = "usuarios:inicio"
LOGOUT_REDIRECT_URL = "usuarios:login"

# Sesión y recuperación de cuenta (valores propuestos, ajustables por variable de entorno)
SESSION_COOKIE_AGE = get_env_int("DJANGO_SESSION_COOKIE_AGE", default=28800)
PASSWORD_RESET_TIMEOUT = get_env_int("DJANGO_PASSWORD_RESET_TIMEOUT", default=3600)

# Canal de recuperación de cuenta (PEND-01): SMTP configurable; consola en desarrollo
EMAIL_BACKEND = get_env(
    "EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend"
)
EMAIL_HOST = get_env("EMAIL_HOST", default="localhost")
EMAIL_PORT = get_env_int("EMAIL_PORT", default=25)
EMAIL_HOST_USER = get_env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = get_env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = get_env_bool("EMAIL_USE_TLS", default=False)
DEFAULT_FROM_EMAIL = get_env("DEFAULT_FROM_EMAIL", default="AUDITPRO <no-reply@auditpro.invalid>")

# Seguridad base de sesiones y cabeceras (RNF-01)
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True

# Registro estructurado sin secretos ni datos sensibles (RNF-07)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": get_env("DJANGO_LOG_LEVEL", default="INFO"),
    },
}
