"""Formulario del perfil profesional del auditor."""

import os

from django import forms
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, UnidentifiedImageError

from .models import Auditor

EXTENSIONES_FOTO = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}


class PerfilAuditorForm(forms.ModelForm):
    email = forms.EmailField(label="Correo electrónico")

    class Meta:
        model = Auditor
        fields = [
            "nombres",
            "apellidos",
            "identificacion",
            "profesion",
            "especialidad",
            "telefono",
            "direccion",
            "foto",
        ]

    def __init__(self, *args, usuario, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.fields["email"].initial = usuario.email
        self.order_fields(["nombres", "apellidos", "email"])

    def clean(self):
        datos = super().clean()
        if Auditor.objects.exclude(usuario=self.usuario).exists():
            raise ValidationError(
                "Ya existe un perfil de auditor operativo; no se permiten perfiles adicionales."
            )
        return datos

    def clean_foto(self):
        foto = self.cleaned_data.get("foto")
        if not isinstance(foto, UploadedFile):
            return foto
        limite = settings.AUDITPRO_MAX_IMAGE_SIZE_MB * 1024 * 1024
        if foto.size > limite:
            raise ValidationError(
                f"La imagen supera el límite de {settings.AUDITPRO_MAX_IMAGE_SIZE_MB} MiB."
            )
        ext = os.path.splitext(foto.name)[1].lower()
        if ext not in EXTENSIONES_FOTO:
            raise ValidationError("Solo se permiten imágenes PNG o JPEG.")
        try:
            foto.seek(0)
            with Image.open(foto) as img:
                formato = img.format
                img.verify()
        except (UnidentifiedImageError, OSError, SyntaxError):
            raise ValidationError("El archivo no es una imagen válida.")
        finally:
            foto.seek(0)
        if formato != EXTENSIONES_FOTO[ext]:
            raise ValidationError("El contenido de la imagen no coincide con su extensión.")
        return foto

    def save(self, commit=True):
        auditor = super().save(commit=False)
        auditor.usuario = self.usuario
        self.usuario.email = self.cleaned_data["email"]
        self.usuario.first_name = auditor.nombres
        self.usuario.last_name = auditor.apellidos
        if commit:
            self.usuario.save()
            auditor.save()
        return auditor
