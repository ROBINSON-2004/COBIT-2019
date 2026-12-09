from django.contrib import admin

from .models import Institucion


@admin.register(Institucion)
class InstitucionAdmin(admin.ModelAdmin):
    list_display = ("nombre", "ruc", "tipo", "activo")
    list_filter = ("tipo", "activo")
    search_fields = ("nombre", "ruc")
    exclude = ("logo",)

    def has_delete_permission(self, request, obj=None):
        # Las instituciones se desactivan; no se eliminan.
        return False
