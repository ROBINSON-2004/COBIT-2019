"""Formularios de auditorías y del catálogo de tipos de auditoría."""

from django import forms
from django.db.models import Q

from apps.instituciones.models import Institucion

from .models import Auditoria, TipoAuditoria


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


class AuditoriaForm(forms.ModelForm):
    class Meta:
        model = Auditoria
        fields = [
            "institucion",
            "tipo",
            "area",
            "fecha_inicio",
            "fecha_fin",
            "objetivo_general",
            "objetivos_especificos",
            "alcance",
            "limitaciones",
        ]
        widgets = {
            "fecha_inicio": forms.DateInput(attrs={"type": "date"}),
            "fecha_fin": forms.DateInput(attrs={"type": "date"}),
            "objetivo_general": forms.Textarea(attrs={"rows": 3}),
            "objetivos_especificos": forms.Textarea(attrs={"rows": 4}),
            "alcance": forms.Textarea(attrs={"rows": 3}),
            "limitaciones": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        inst_q = Q(activo=True)
        tipo_q = Q(activo=True)
        if self.instance and self.instance.pk:
            inst_q |= Q(pk=self.instance.institucion_id)
            tipo_q |= Q(pk=self.instance.tipo_id)
        self.fields["institucion"].queryset = Institucion.objects.filter(inst_q).order_by("nombre")
        self.fields["tipo"].queryset = TipoAuditoria.objects.filter(tipo_q).order_by("nombre")

    def clean(self):
        datos = super().clean()
        inicio = datos.get("fecha_inicio")
        fin = datos.get("fecha_fin")
        if inicio and fin and fin < inicio:
            self.add_error(
                "fecha_fin",
                "La fecha de finalización no puede ser anterior a la fecha de inicio.",
            )
        return datos
