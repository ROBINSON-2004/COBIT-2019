"""Formulario del perfil profesional del auditor."""

from django import forms
from django.core.exceptions import ValidationError

from config.archivos import validar_imagen

from .models import Auditor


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
        return validar_imagen(self.cleaned_data.get("foto"))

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
