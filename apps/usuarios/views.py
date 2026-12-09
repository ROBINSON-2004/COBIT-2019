"""Vistas de autenticación, cambio de contraseña y recuperación de cuenta."""

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.shortcuts import render
from django.urls import reverse_lazy

from apps.auditores.models import Auditor
from apps.historial import services as historial


def inicio(request):
    perfil = Auditor.objects.filter(usuario=request.user).first()
    return render(request, "inicio.html", {"perfil": perfil})


class CambioPasswordView(auth_views.PasswordChangeView):
    template_name = "registration/password_change_form.html"
    success_url = reverse_lazy("usuarios:password_change_done")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        historial.registrar_historial(
            self.request.user, historial.CAMBIO_PASSWORD, "Usuario", self.request.user.pk
        )
        messages.success(self.request, "Contraseña actualizada correctamente.")
        return respuesta


class RecuperarPasswordConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "registration/password_reset_confirm.html"
    success_url = reverse_lazy("usuarios:password_reset_complete")

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        historial.registrar_historial(
            form.user, historial.RECUPERACION_PASSWORD, "Usuario", form.user.pk
        )
        return respuesta
