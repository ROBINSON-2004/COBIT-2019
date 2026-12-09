"""Comando CLI para importar contenido COBIT 2019 autorizado (JSON o CSV validado)."""

from pathlib import Path

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.cobit.services import importar_catalogo_csv, importar_catalogo_json


class Command(BaseCommand):
    help = "Importa objetivos y/o prácticas COBIT 2019 autorizadas desde un archivo JSON o CSV validado."

    def add_arguments(self, parser):
        parser.add_argument("archivo", help="Ruta al archivo JSON o CSV.")
        parser.add_argument(
            "--formato",
            choices=["json", "csv"],
            help="Formato del archivo (si se omite, se infiere por extensión).",
        )
        parser.add_argument(
            "--tipo",
            choices=["objetivos", "practicas"],
            default="objetivos",
            help="Solo para CSV: 'objetivos' o 'practicas'.",
        )
        parser.add_argument("--fuente", default="", help="Fuente autorizada del contenido.")
        parser.add_argument(
            "--version-fuente",
            dest="version_fuente",
            default="",
            help="Versión del documento o catálogo autorizado.",
        )
        parser.add_argument("--fecha", default="", help="Fecha de la fuente (AAAA-MM-DD).")

    def handle(self, *args, **opts):
        ruta = Path(opts["archivo"])
        if not ruta.is_file():
            raise CommandError(f"No se encontró el archivo: {ruta}")

        formato = opts["formato"] or ruta.suffix.lstrip(".").lower()
        if formato not in {"json", "csv"}:
            raise CommandError("Formato no soportado. Use --formato json o --formato csv.")

        contenido = ruta.read_bytes()
        try:
            if formato == "json":
                resumen = importar_catalogo_json(
                    contenido,
                    fuente=opts["fuente"],
                    version=opts["version_fuente"],
                    fecha_valor=opts["fecha"],
                )
            else:
                resumen = importar_catalogo_csv(
                    contenido,
                    tipo=opts["tipo"],
                    fuente=opts["fuente"],
                    version=opts["version_fuente"],
                    fecha_valor=opts["fecha"],
                )
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Importación {resumen['formato']} completada "
                f"(fuente='{resumen['fuente']}', versión='{resumen['version']}', fecha={resumen['fecha']}): "
                f"{resumen['objetivos_actualizados']} objetivos actualizados, "
                f"{resumen['practicas_creadas']} prácticas creadas, "
                f"{resumen['practicas_actualizadas']} prácticas actualizadas."
            )
        )
