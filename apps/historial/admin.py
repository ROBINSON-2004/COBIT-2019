from django.contrib import admin

from .models import Historial


@admin.register(Historial)
class HistorialAdmin(admin.ModelAdmin):
    """Vista de solo lectura del historial."""

    list_display = ("fecha", "usuario", "accion", "entidad", "identificador")
    list_filter = ("accion", "entidad")
    search_fields = ("accion", "entidad", "identificador")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
