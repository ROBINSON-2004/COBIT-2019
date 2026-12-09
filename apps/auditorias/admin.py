from django.contrib import admin

from .models import TipoAuditoria


@admin.register(TipoAuditoria)
class TipoAuditoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "activo")
    list_filter = ("activo",)
    search_fields = ("nombre",)

    def has_delete_permission(self, request, obj=None):
        # Los tipos se desactivan; no se eliminan.
        return False
