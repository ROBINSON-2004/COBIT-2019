"""Operaciones de dominio sobre instituciones."""

from django.db import transaction

from apps.historial import services as historial


@transaction.atomic
def cambiar_estado(institucion, activo, usuario):
    """Desactiva o reactiva una institución (nunca se elimina) y lo registra en historial."""
    if institucion.activo == activo:
        return False
    institucion.activo = activo
    institucion.save(update_fields=["activo", "actualizado_en"])
    historial.registrar_historial(
        usuario,
        historial.REACTIVACION if activo else historial.DESACTIVACION,
        "Institucion",
        institucion.pk,
        {"nombre": institucion.nombre},
    )
    return True
