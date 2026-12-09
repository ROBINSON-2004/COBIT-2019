"""Catálogo COBIT 2019: dominios, objetivos, prácticas y criterios de evaluación."""

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class DominioCOBIT(models.Model):
    codigo = models.CharField("código", max_length=3, unique=True)
    nombre = models.CharField(max_length=120)
    descripcion = models.TextField("descripción", blank=True)
    fuente = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "Dominio COBIT"
        verbose_name_plural = "Dominios COBIT"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.codigo} — {self.nombre}"


class ObjetivoCOBIT(models.Model):
    dominio = models.ForeignKey(DominioCOBIT, on_delete=models.PROTECT, related_name="objetivos")
    codigo = models.CharField("código", max_length=5, unique=True)
    nombre = models.CharField(max_length=200)
    descripcion = models.TextField("descripción", blank=True)
    fuente = models.CharField(max_length=200, blank=True)
    version = models.CharField("versión", max_length=30, blank=True)
    fecha_fuente = models.DateField("fecha de la fuente", null=True, blank=True)
    # True mientras nombre/descripción oficiales no se hayan importado de una fuente autorizada.
    pendiente_autorizacion = models.BooleanField(default=True, db_index=True)
    activo = models.BooleanField(default=True, db_index=True)

    class Meta:
        verbose_name = "Objetivo COBIT"
        verbose_name_plural = "Objetivos COBIT"
        ordering = ["dominio_id", "codigo"]
        constraints = [
            models.CheckConstraint(
                condition=Q(codigo__regex=r"^[A-Z]{3}[0-9]{2}$"), name="objetivo_cobit_codigo_formato"
            ),
        ]

    def __str__(self) -> str:
        return self.codigo


class PracticaCOBIT(models.Model):
    objetivo = models.ForeignKey(ObjetivoCOBIT, on_delete=models.PROTECT, related_name="practicas")
    codigo = models.CharField("código", max_length=8)
    nombre = models.CharField(max_length=300)
    descripcion = models.TextField("descripción", blank=True)
    fuente = models.CharField(max_length=200, blank=True)
    version = models.CharField("versión", max_length=30, blank=True)
    fecha_fuente = models.DateField("fecha de la fuente", null=True, blank=True)

    class Meta:
        verbose_name = "Práctica COBIT"
        verbose_name_plural = "Prácticas COBIT"
        ordering = ["objetivo_id", "codigo"]
        constraints = [
            models.UniqueConstraint(fields=["objetivo", "codigo"], name="practica_unica_por_objetivo"),
        ]

    def __str__(self) -> str:
        return self.codigo


class Criterio(models.Model):
    class Origen(models.TextChoices):
        PROPIO = "PROPIO", "Propio de AUDITPRO (no es texto oficial COBIT)"
        OFICIAL = "OFICIAL", "Fuente oficial autorizada"

    objetivo = models.ForeignKey(ObjetivoCOBIT, on_delete=models.PROTECT, related_name="criterios")
    practica = models.ForeignKey(
        PracticaCOBIT, null=True, blank=True, on_delete=models.PROTECT, related_name="criterios"
    )
    pregunta = models.TextField()
    descripcion = models.TextField("descripción", blank=True)
    obligatorio = models.BooleanField(default=False)
    activo = models.BooleanField(default=True, db_index=True)
    origen = models.CharField(max_length=10, choices=Origen.choices, default=Origen.PROPIO)
    version = models.CharField("versión", max_length=30, default="1.0")
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Criterio de evaluación"
        verbose_name_plural = "Criterios de evaluación"
        ordering = ["objetivo_id", "id"]

    def __str__(self) -> str:
        return f"{self.objetivo.codigo}: {self.pregunta[:60]}"

    def clean(self):
        super().clean()
        if self.practica_id and self.objetivo_id and self.practica.objetivo_id != self.objetivo_id:
            raise ValidationError(
                {"practica": "La práctica seleccionada no pertenece al mismo objetivo del criterio."}
            )
