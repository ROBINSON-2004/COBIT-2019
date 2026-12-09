"""Modelos de auditorías: catálogo de tipos, auditorías y snapshots de objetivos COBIT."""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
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


class Auditoria(models.Model):
    class Estado(models.TextChoices):
        PLANIFICACION = "PLANIFICACION", "Planificación"
        EJECUCION = "EJECUCION", "Ejecución"
        REVISION = "REVISION", "Revisión"
        FINALIZADA = "FINALIZADA", "Finalizada"
        CANCELADA = "CANCELADA", "Cancelada"

    codigo = models.CharField("código", max_length=20, unique=True)
    institucion = models.ForeignKey(
        "instituciones.Institucion",
        on_delete=models.PROTECT,
        related_name="auditorias",
        verbose_name="institución",
    )
    auditor = models.ForeignKey(
        "auditores.Auditor",
        on_delete=models.PROTECT,
        related_name="auditorias",
        verbose_name="auditor",
    )
    tipo = models.ForeignKey(
        TipoAuditoria,
        on_delete=models.PROTECT,
        related_name="auditorias",
        verbose_name="tipo de auditoría",
    )
    area = models.CharField("área auditada", max_length=200)
    objetivo_general = models.TextField("objetivo general")
    objetivos_especificos = models.TextField("objetivos específicos")
    alcance = models.TextField("alcance")
    limitaciones = models.TextField("limitaciones", blank=True)
    fecha_inicio = models.DateField("fecha de inicio", db_index=True)
    fecha_fin = models.DateField("fecha de finalización")
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PLANIFICACION,
        db_index=True,
    )
    motivo_cancelacion = models.TextField("motivo de cancelación", blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Auditoría"
        verbose_name_plural = "Auditorías"
        ordering = ["-creado_en", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(fecha_fin__gte=F("fecha_inicio")),
                name="auditoria_fecha_fin_gte_inicio",
            ),
        ]
        indexes = [
            models.Index(fields=["estado", "fecha_inicio"], name="auditoria_estado_fecha_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} — {self.institucion.nombre}"

    @property
    def es_editable(self) -> bool:
        return self.estado not in {self.Estado.FINALIZADA, self.Estado.CANCELADA}

    def clean(self):
        super().clean()
        if self.fecha_inicio and self.fecha_fin and self.fecha_fin < self.fecha_inicio:
            raise ValidationError(
                {"fecha_fin": "La fecha de finalización no puede ser anterior a la fecha de inicio."}
            )


class ObjetivoAuditoria(models.Model):
    class Estado(models.TextChoices):
        ACTIVO = "ACTIVO", "Activo"
        EXCLUIDO = "EXCLUIDO", "Excluido"

    auditoria = models.ForeignKey(
        Auditoria,
        on_delete=models.PROTECT,
        related_name="objetivos_seleccionados",
        verbose_name="auditoría",
    )
    objetivo = models.ForeignKey(
        "cobit.ObjetivoCOBIT",
        on_delete=models.PROTECT,
        related_name="selecciones_auditoria",
        verbose_name="objetivo COBIT",
    )
    codigo_snapshot = models.CharField("código (snapshot)", max_length=5)
    nombre_snapshot = models.CharField("nombre (snapshot)", max_length=200)
    descripcion_snapshot = models.TextField("descripción (snapshot)", blank=True)
    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.ACTIVO,
        db_index=True,
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Objetivo de auditoría"
        verbose_name_plural = "Objetivos de auditoría"
        ordering = ["codigo_snapshot"]
        constraints = [
            models.UniqueConstraint(
                fields=["auditoria", "objetivo"],
                name="objetivo_unico_por_auditoria",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.auditoria.codigo} — {self.codigo_snapshot}"
