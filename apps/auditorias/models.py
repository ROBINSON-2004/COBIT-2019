"""Catálogo de tipos de auditoría (editable; se desactiva, no se elimina)."""

from django.db import models
from django.db.models.functions import Lower


class TipoAuditoria(models.Model):
    nombre = models.CharField(max_length=120, unique=True)
    descripcion = models.TextField("descripción", blank=True)
    activo = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Tipo de auditoría"
        verbose_name_plural = "Tipos de auditoría"
        ordering = ["nombre"]
        constraints = [
            models.UniqueConstraint(Lower("nombre"), name="tipo_auditoria_nombre_ci_unico"),
        ]

    def __str__(self) -> str:
        return self.nombre
