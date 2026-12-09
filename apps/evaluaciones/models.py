"""Modelos de evaluación de objetivos COBIT: criterios congelados, evaluaciones y respuestas."""

from django.core.exceptions import ValidationError
from django.db import models


class CriterioAuditoria(models.Model):
    """Snapshot congelado de un criterio (o criterio personalizado) dentro de un objetivo de auditoría."""

    class Origen(models.TextChoices):
        PROPIO = "PROPIO", "Propio de AUDITPRO"
        OFICIAL = "OFICIAL", "Fuente oficial autorizada"
        PERSONALIZADO = "PERSONALIZADO", "Personalizado en auditoría"

    objetivo_auditoria = models.ForeignKey(
        "auditorias.ObjetivoAuditoria",
        on_delete=models.PROTECT,
        related_name="criterios_auditoria",
        verbose_name="objetivo de auditoría",
    )
    criterio_origen = models.ForeignKey(
        "cobit.Criterio",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="criterios_congelados",
        verbose_name="criterio de origen",
    )
    pregunta_snapshot = models.TextField("pregunta (snapshot)")
    descripcion_snapshot = models.TextField("descripción (snapshot)", blank=True)
    obligatorio = models.BooleanField(default=False)
    orden = models.PositiveIntegerField(default=1)
    origen = models.CharField(
        max_length=20,
        choices=Origen.choices,
        default=Origen.PERSONALIZADO,
    )
    activo = models.BooleanField(default=True, db_index=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Criterio de auditoría"
        verbose_name_plural = "Criterios de auditoría"
        ordering = ["orden", "id"]

    def __str__(self) -> str:
        return f"{self.objetivo_auditoria.codigo_snapshot} #{self.orden}: {self.pregunta_snapshot[:60]}"


class Evaluacion(models.Model):
    """Evaluación de cumplimiento de un objetivo seleccionado dentro de una auditoría."""

    class Estado(models.TextChoices):
        BORRADOR = "BORRADOR", "Borrador"
        FINAL = "FINAL", "Final"

    objetivo_auditoria = models.OneToOneField(
        "auditorias.ObjetivoAuditoria",
        on_delete=models.PROTECT,
        related_name="evaluacion",
        verbose_name="objetivo de auditoría",
    )
    estado = models.CharField(
        max_length=15,
        choices=Estado.choices,
        default=Estado.BORRADOR,
        db_index=True,
    )
    # Almacena alta precisión; redondeo a 2 decimales al presentar. None indica «Sin datos».
    porcentaje = models.DecimalField(
        "porcentaje de cumplimiento",
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
    )
    observaciones = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Evaluación"
        verbose_name_plural = "Evaluaciones"
        ordering = ["objetivo_auditoria__codigo_snapshot"]

    def __str__(self) -> str:
        return f"Evaluación {self.objetivo_auditoria}"

    @property
    def es_editable(self) -> bool:
        return (
            self.estado == self.Estado.BORRADOR
            and self.objetivo_auditoria.auditoria.es_editable
            and self.objetivo_auditoria.estado == self.objetivo_auditoria.Estado.ACTIVO
        )


class Respuesta(models.Model):
    """Respuesta a un criterio congelado dentro de una evaluación."""

    class Estado(models.TextChoices):
        CUMPLE = "CUMPLE", "Cumple"
        PARCIAL = "PARCIAL", "Parcial"
        NO_CUMPLE = "NO_CUMPLE", "No cumple"
        NO_APLICA = "NO_APLICA", "No aplica"
        PENDIENTE = "PENDIENTE", "Pendiente"

    evaluacion = models.ForeignKey(
        Evaluacion,
        on_delete=models.PROTECT,
        related_name="respuestas",
        verbose_name="evaluación",
    )
    criterio_auditoria = models.ForeignKey(
        CriterioAuditoria,
        on_delete=models.PROTECT,
        related_name="respuestas",
        verbose_name="criterio de auditoría",
    )
    estado = models.CharField(
        max_length=15,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
        db_index=True,
    )
    comentario = models.TextField(blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Respuesta"
        verbose_name_plural = "Respuestas"
        ordering = ["criterio_auditoria__orden", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["evaluacion", "criterio_auditoria"],
                name="respuesta_unica_por_evaluacion_criterio",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.evaluacion.objetivo_auditoria.codigo_snapshot} — {self.get_estado_display()}"

    def clean(self):
        super().clean()
        if (
            self.evaluacion_id
            and self.criterio_auditoria_id
            and self.criterio_auditoria.objetivo_auditoria_id != self.evaluacion.objetivo_auditoria_id
        ):
            raise ValidationError(
                {"criterio_auditoria": "El criterio no pertenece al objetivo de esta evaluación."}
            )
