"""Aprovisiona la cuenta del auditor operativo durante la instalación."""

import getpass
import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.auditores.models import Auditor


class Command(BaseCommand):
    help = (
        "Crea la cuenta del auditor operativo. La contraseña se toma de la variable "
        "AUDITPRO_ADMIN_PASSWORD o se solicita de forma interactiva (nunca por argumento)."
    )

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", required=True)

    def handle(self, *args, **opts):
        User = get_user_model()
        if Auditor.objects.exists():
            raise CommandError("Ya existe un auditor operativo; no se crean cuentas adicionales.")
        if User.objects.filter(username=opts["username"]).exists():
            raise CommandError("El nombre de usuario ya existe.")
        password = os.environ.get("AUDITPRO_ADMIN_PASSWORD") or getpass.getpass("Contraseña: ")
        usuario = User(username=opts["username"], email=opts["email"])
        try:
            validate_password(password, usuario)
        except ValidationError as exc:
            raise CommandError("Contraseña inválida: " + " ".join(exc.messages))
        usuario.set_password(password)
        usuario.save()
        self.stdout.write(
            self.style.SUCCESS(
                f"Usuario '{usuario.username}' creado. Complete el perfil en /perfil/ tras iniciar sesión."
            )
        )
