from django.contrib import admin

from .models import Evidencia


@admin.register(Evidencia)
class EvidenciaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "auditoria", "tipo_mime", "tamano", "fecha_evidencia")
    list_filter = ("tipo_mime", "fecha_evidencia")
    search_fields = ("nombre", "nombre_original", "sha256", "auditoria__codigo")
    exclude = ("archivo",)
    readonly_fields = ("nombre_original", "tipo_mime", "tamano", "sha256", "creado_en")

    def has_delete_permission(self, request, obj=None):
        return False
