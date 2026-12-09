"""Perfil profesional del auditor operativo único."""

import os
import uuid

from django.conf import settings
from django.db import models

from .storage import AlmacenamientoPrivado


def _ruta_privada(carpeta):
    def upload_to(instance, filename):
        ext = os.path.splitext(filename)[1].lower()
        return f"{carpeta}/{uuid.uuid4().hex}{ext}"

    return upload_to


def ruta_foto(instance, filename):
    return _ruta_privada("auditores/fotos")(instance, filename)


def ruta_firma(instance, filename):
    return _ruta_privada("auditores/firmas")(instance, filename)


class Auditor(models.Model):
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="auditor"
    )
    # Garantiza a nivel SQL que exista un único perfil de auditor operativo.
    unico = models.BooleanField(default=True, editable=False)
    nombres = models.CharField(max_length=100)
    apellidos = models.CharField(max_length=100)
    identificacion = models.CharField("identificación", max_length=20, unique=True)
    profesion = models.CharField("profesión", max_length=120)
    especialidad = models.CharField(max_length=120, blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    direccion = models.CharField("dirección", max_length=255, blank=True)
    foto = models.ImageField(
        upload_to=ruta_foto, storage=AlmacenamientoPrivado(), blank=True, null=True
    )
    # Se completará con el lienzo de firma en la Fase 09.
    firma_dibujada = models.ImageField(
        upload_to=ruta_firma, storage=AlmacenamientoPrivado(), blank=True, null=True
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Auditor"
        verbose_name_plural = "Auditores"
        constraints = [
            models.UniqueConstraint(fields=["unico"], name="auditor_unico_operativo"),
            models.CheckConstraint(condition=models.Q(unico=True), name="auditor_unico_true"),
        ]

    def __str__(self) -> str:
        return f"{self.nombres} {self.apellidos}"
