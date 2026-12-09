"""Modelo de trazabilidad append-only (RNF-06)."""

from django.conf import settings
from django.db import models


class HistorialQuerySet(models.QuerySet):
    """Impide modificar o borrar registros desde la aplicación."""

    def update(self, **kwargs):
        raise PermissionError("El historial es de solo anexado: no se puede modificar.")

    def delete(self):
        raise PermissionError("El historial es de solo anexado: no se puede eliminar.")


class Historial(models.Model):
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="historial",
    )
    accion = models.CharField(max_length=60, db_index=True)
    entidad = models.CharField(max_length=60, db_index=True)
    identificador = models.CharField(max_length=64, blank=True)
    detalle = models.JSONField(default=dict, blank=True)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)

    objects = HistorialQuerySet.as_manager()

    class Meta:
        verbose_name = "Registro de historial"
        verbose_name_plural = "Historial"
        ordering = ["-fecha", "-id"]

    def __str__(self) -> str:
        return f"{self.fecha:%Y-%m-%d %H:%M:%S} {self.accion} {self.entidad}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise PermissionError("El historial es de solo anexado: no se puede modificar.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise PermissionError("El historial es de solo anexado: no se puede eliminar.")
