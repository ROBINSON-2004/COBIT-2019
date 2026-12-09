"""Configuración de desarrollo local para AUDITPRO."""

from .base import *  # noqa: F401, F403
from .base import get_env_bool, get_env_list

DEBUG = get_env_bool("DJANGO_DEBUG", default=True)
ALLOWED_HOSTS = get_env_list(
    "DJANGO_ALLOWED_HOSTS",
    default=["localhost", "127.0.0.1"],
)

EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
