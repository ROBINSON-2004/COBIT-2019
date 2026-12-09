"""Comando idempotente para inicializar y verificar la estructura de 5 dominios y 40 objetivos COBIT 2019."""

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.cobit.services import sembrar_estructura_cobit


class Command(BaseCommand):
    help = (
        "Inicializa de forma idempotente los 5 dominios y 40 objetivos estructurales COBIT 2019 "
        "marcando las descripciones oficiales como pendientes hasta importar material autorizado."
    )

    def handle(self, *args, **options):
        try:
            resumen = sembrar_estructura_cobit(usuario=None)
        except ValidationError as exc:
            raise CommandError("; ".join(exc.messages)) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Catálogo COBIT verificado: {resumen['dominios']} dominios "
                f"({resumen['dominios_creados']} creados), {resumen['objetivos']} objetivos "
                f"({resumen['objetivos_creados']} creados), {resumen['pendientes']} pendientes de fuente autorizada."
            )
        )
