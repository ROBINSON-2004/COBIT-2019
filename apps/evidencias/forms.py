"""Formularios de carga y vinculación de evidencias privadas."""

from django import forms

from apps.evaluaciones.models import Evaluacion


class EvidenciaForm(forms.Form):
    nombre = forms.CharField(label="Nombre descriptivo", max_length=200)
    descripcion = forms.CharField(
        label="Descripción de la evidencia",
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    fecha_evidencia = forms.DateField(
        label="Fecha de la evidencia",
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    archivo = forms.FileField(
        label="Archivo privado (PDF, PNG, JPEG, DOCX, XLSX, PPTX, TXT, CSV)",
    )
    evaluaciones = forms.ModelMultipleChoiceField(
        label="Evaluaciones vinculadas (de esta auditoría)",
        queryset=Evaluacion.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, auditoria, **kwargs):
        super().__init__(*args, **kwargs)
        self.auditoria = auditoria
        self.fields["evaluaciones"].queryset = Evaluacion.objects.filter(
            objetivo_auditoria__auditoria=auditoria
        ).select_related("objetivo_auditoria")


class VinculosEvidenciaForm(forms.Form):
    evaluaciones = forms.ModelMultipleChoiceField(
        label="Evaluaciones vinculadas",
        queryset=Evaluacion.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    def __init__(self, *args, auditoria, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["evaluaciones"].queryset = Evaluacion.objects.filter(
            objetivo_auditoria__auditoria=auditoria
        ).select_related("objetivo_auditoria")
