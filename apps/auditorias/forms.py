"""Formularios del catálogo de tipos de auditoría."""

from django import forms

from .models import TipoAuditoria


class TipoAuditoriaForm(forms.ModelForm):
    class Meta:
        model = TipoAuditoria
        fields = ["nombre", "descripcion"]

    def clean_nombre(self):
        nombre = " ".join(self.cleaned_data["nombre"].split())
        duplicado = TipoAuditoria.objects.filter(nombre__iexact=nombre)
        if self.instance.pk:
            duplicado = duplicado.exclude(pk=self.instance.pk)
        if duplicado.exists():
            raise forms.ValidationError("Ya existe un tipo de auditoría con ese nombre.")
        return nombre
