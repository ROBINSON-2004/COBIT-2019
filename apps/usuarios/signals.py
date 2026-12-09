"""Registro en historial de eventos de sesión (sin credenciales)."""

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from apps.historial import services as historial


@receiver(user_logged_in)
def registrar_login(sender, request, user, **kwargs):
    historial.registrar_historial(user, historial.LOGIN, "Usuario", user.pk)


@receiver(user_logged_out)
def registrar_logout(sender, request, user, **kwargs):
    if user is not None:
        historial.registrar_historial(user, historial.LOGOUT, "Usuario", user.pk)


@receiver(user_login_failed)
def registrar_login_fallido(sender, credentials, request=None, **kwargs):
    # No se guarda el nombre de usuario ni la contraseña intentados.
    historial.registrar_historial(None, historial.LOGIN_FALLIDO, "Usuario", "", {})
