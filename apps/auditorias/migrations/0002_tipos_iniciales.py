"""Carga idempotente de los tipos de auditoría iniciales definidos en la especificación."""

from django.db import migrations

TIPOS_INICIALES = [
    "Seguridad",
    "Infraestructura",
    "Bases de datos",
    "Sistemas y aplicaciones",
    "Redes",
    "Respaldo y continuidad",
    "Servicios TI",
    "Gobierno y gestión",
    "Integral informática",
]


def cargar(apps, schema_editor):
    TipoAuditoria = apps.get_model("auditorias", "TipoAuditoria")
    for nombre in TIPOS_INICIALES:
        if not TipoAuditoria.objects.filter(nombre__iexact=nombre).exists():
            TipoAuditoria.objects.create(nombre=nombre)


class Migration(migrations.Migration):
    dependencies = [("auditorias", "0001_initial")]
    # Sin reversa destructiva: los tipos pueden estar referenciados por auditorías.
    operations = [migrations.RunPython(cargar, migrations.RunPython.noop)]
