from django.contrib import admin

from .models import CriterioAuditoria, Evaluacion, Respuesta


class SinEliminacionAdmin(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CriterioAuditoria)
class CriterioAuditoriaAdmin(SinEliminacionAdmin):
    list_display = ("objetivo_auditoria", "orden", "origen", "obligatorio", "activo")
    list_filter = ("origen", "obligatorio", "activo")
    search_fields = ("pregunta_snapshot", "objetivo_auditoria__codigo_snapshot")


@admin.register(Evaluacion)
class EvaluacionAdmin(SinEliminacionAdmin):
    list_display = ("objetivo_auditoria", "estado", "porcentaje", "actualizado_en")
    list_filter = ("estado",)
    readonly_fields = ("porcentaje", "creado_en", "actualizado_en")


@admin.register(Respuesta)
class RespuestaAdmin(SinEliminacionAdmin):
    list_display = ("evaluacion", "criterio_auditoria", "estado", "actualizado_en")
    list_filter = ("estado",)
