"""Evidencias documentales privadas vinculadas a auditorías y evaluaciones."""

import os
import uuid

from django.db import models

from apps.auditores.storage import AlmacenamientoPrivado


def ruta_evidencia(instance, filename):
    ext = os.path.splitext(filename)[1].lower()
    return f"evidencias/{uuid.uuid4().hex}{ext}"


class Evidencia(models.Model):
    auditoria = models.ForeignKey(
        "auditorias.Auditoria",
        on_delete=models.PROTECT,
        related_name="evidencias",
        verbose_name="auditoría",
    )
    nombre = models.CharField(max_length=200)
    nombre_original = models.CharField("nombre original del archivo", max_length=255)
    descripcion = models.TextField("descripción")
    archivo = models.FileField(
        upload_to=ruta_evidencia,
        storage=AlmacenamientoPrivado(),
    )
    tipo_mime = models.CharField("tipo MIME", max_length=120)
    tamano = models.PositiveBigIntegerField("tamaño (bytes)")
    sha256 = models.CharField("hash SHA-256", max_length=64, db_index=True)
    fecha_evidencia = models.DateField("fecha de la evidencia")
    evaluaciones = models.ManyToManyField(
        "evaluaciones.Evaluacion",
        blank=True,
        related_name="evidencias",
        verbose_name="evaluaciones vinculadas",
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Evidencia"
        verbose_name_plural = "Evidencias"
        ordering = ["-fecha_evidencia", "-id"]

    def __str__(self) -> str:
        return f"{self.auditoria.codigo} — {self.nombre}"
