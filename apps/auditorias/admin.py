from django.contrib import admin

from .models import Auditoria, ObjetivoAuditoria, TipoAuditoria


class SinEliminacionAdmin(admin.ModelAdmin):
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(TipoAuditoria)
class TipoAuditoriaAdmin(SinEliminacionAdmin):
    list_display = ("nombre", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre",)


@admin.register(Auditoria)
class AuditoriaAdmin(SinEliminacionAdmin):
    list_display = ("codigo", "institucion", "tipo", "estado", "fecha_inicio", "fecha_fin")
    list_filter = ("estado", "tipo")
    search_fields = ("codigo", "area", "institucion__nombre")
    readonly_fields = ("codigo", "creado_en", "actualizado_en")


@admin.register(ObjetivoAuditoria)
class ObjetivoAuditoriaAdmin(SinEliminacionAdmin):
    list_display = ("auditoria", "codigo_snapshot", "nombre_snapshot", "estado")
    list_filter = ("estado",)
    search_fields = ("auditoria__codigo", "codigo_snapshot", "nombre_snapshot")
    readonly_fields = ("codigo_snapshot", "nombre_snapshot", "descripcion_snapshot", "creado_en")
