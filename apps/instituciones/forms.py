"""Formularios de instituciones."""

from django import forms

from config.archivos import validar_imagen

from .models import Institucion


class InstitucionForm(forms.ModelForm):
    class Meta:
        model = Institucion
        fields = [
            "tipo",
            "nombre",
            "ruc",
            "representante",
            "cargo",
            "email",
            "telefono",
            "direccion",
            "provincia",
            "ciudad",
            "logo",
        ]

    def clean_ruc(self):
        return self.cleaned_data["ruc"].strip()

    def clean_nombre(self):
        return " ".join(self.cleaned_data["nombre"].split())

    def clean_logo(self):
        return validar_imagen(self.cleaned_data.get("logo"))

    def clean(self):
        datos = super().clean()
        if not (datos.get("email") or datos.get("telefono")):
            raise forms.ValidationError(
                "Indique al menos un medio de contacto: correo electrónico o teléfono."
            )
        return datos
