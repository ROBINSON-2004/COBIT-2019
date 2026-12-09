"""Instituciones auditadas (públicas y privadas)."""

import os
import uuid

from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q

from apps.auditores.storage import AlmacenamientoPrivado

validar_ruc = RegexValidator(
    regex=r"^\d{13}$",
    message="El RUC debe tener exactamente 13 dígitos numéricos.",
)


def ruta_logo(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"instituciones/logos/{uuid.uuid4().hex}{ext}"


class Institucion(models.Model):
    class Tipo(models.TextChoices):
        PUBLICA = "PUBLICA", "Pública"
        PRIVADA = "PRIVADA", "Privada"

    tipo = models.CharField(max_length=10, choices=Tipo.choices, db_index=True)
    nombre = models.CharField(max_length=200, db_index=True)
    # Solo se valida el formato (13 dígitos); no se afirma validación tributaria completa.
    ruc = models.CharField("RUC", max_length=13, unique=True, validators=[validar_ruc])
    representante = models.CharField("representante legal", max_length=150)
    cargo = models.CharField("cargo del representante", max_length=120)
    email = models.EmailField("correo electrónico", blank=True)
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    direccion = models.CharField("dirección", max_length=255)
    provincia = models.CharField(max_length=80, blank=True)
    ciudad = models.CharField(max_length=80, blank=True)
    logo = models.ImageField(
        upload_to=ruta_logo, storage=AlmacenamientoPrivado(), blank=True, null=True
    )
    activo = models.BooleanField(default=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Institución"
        verbose_name_plural = "Instituciones"
        ordering = ["nombre"]
        constraints = [
            models.CheckConstraint(
                condition=Q(ruc__regex=r"^[0-9]{13}$"), name="institucion_ruc_13_digitos"
            ),
        ]

    def __str__(self) -> str:
        return self.nombre
