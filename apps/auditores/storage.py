"""Almacenamiento privado: sin URL pública; solo se sirve mediante vistas autenticadas."""

import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class AlmacenamientoPrivado(FileSystemStorage):
    """Guarda en PRIVATE_STORAGE_ROOT (leído en cada uso) y no genera URLs."""

    @property
    def base_location(self):
        return str(settings.PRIVATE_STORAGE_ROOT)

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        raise ValueError("Los archivos privados no tienen URL pública.")
