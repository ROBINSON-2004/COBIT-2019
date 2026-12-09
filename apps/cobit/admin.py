from django.contrib import admin

from .models import Criterio, DominioCOBIT, ObjetivoCOBIT, PracticaCOBIT


class SoloDesactivarAdmin(admin.ModelAdmin):
    """El catálogo COBIT y sus criterios no se eliminan para preservar integridad histórica."""

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DominioCOBIT)
class DominioCOBITAdmin(SoloDesactivarAdmin):
    list_display = ("codigo", "nombre", "fuente")
    search_fields = ("codigo", "nombre")


@admin.register(ObjetivoCOBIT)
class ObjetivoCOBITAdmin(SoloDesactivarAdmin):
    list_display = ("codigo", "dominio", "nombre", "pendiente_autorizacion", "version", "activo")
    list_filter = ("dominio", "pendiente_autorizacion", "activo")
    search_fields = ("codigo", "nombre", "descripcion")


@admin.register(PracticaCOBIT)
class PracticaCOBITAdmin(SoloDesactivarAdmin):
    list_display = ("codigo", "objetivo", "nombre", "version", "fecha_fuente")
    list_filter = ("objetivo__dominio",)
    search_fields = ("codigo", "nombre", "objetivo__codigo")


@admin.register(Criterio)
class CriterioAdmin(SoloDesactivarAdmin):
    list_display = ("objetivo", "practica", "origen", "obligatorio", "activo", "version")
    list_filter = ("origen", "obligatorio", "activo", "objetivo__dominio")
    search_fields = ("pregunta", "objetivo__codigo")
