"""Validación compartida de archivos subidos."""

import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from PIL import Image, UnidentifiedImageError

EXTENSIONES_IMAGEN = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}


def validar_imagen(archivo):
    """Valida tamaño, extensión y contenido real de una imagen PNG/JPEG subida.

    Ignora valores que no son cargas nuevas (por ejemplo, un archivo ya guardado).
    """
    if not isinstance(archivo, UploadedFile):
        return archivo
    limite = settings.AUDITPRO_MAX_IMAGE_SIZE_MB * 1024 * 1024
    if archivo.size > limite:
        raise ValidationError(
            f"La imagen supera el límite de {settings.AUDITPRO_MAX_IMAGE_SIZE_MB} MiB."
        )
    ext = os.path.splitext(archivo.name)[1].lower()
    if ext not in EXTENSIONES_IMAGEN:
        raise ValidationError("Solo se permiten imágenes PNG o JPEG.")
    try:
        archivo.seek(0)
        with Image.open(archivo) as img:
            formato = img.format
            img.verify()
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ValidationError("El archivo no es una imagen válida.")
    finally:
        archivo.seek(0)
    if formato != EXTENSIONES_IMAGEN[ext]:
        raise ValidationError("El contenido de la imagen no coincide con su extensión.")
    return archivo
