"""Modelo de usuario personalizado para AUDITPRO."""

from django.contrib.auth.models import AbstractUser
from django.db import models


class Usuario(AbstractUser):
    """Cuenta operativa de AUDITPRO (sin registro público; auditor operativo único)."""

    actualizado_en = models.DateTimeField(
        "última actualización",
        auto_now=True,
    )

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"
        ordering = ["username"]

    def __str__(self) -> str:
        nombre_completo = self.get_full_name().strip()
        return nombre_completo or self.username
