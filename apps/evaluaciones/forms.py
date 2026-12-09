"""Formularios para criterios personalizados y observaciones de evaluación."""

from django import forms


class CriterioPersonalizadoForm(forms.Form):
    pregunta = forms.CharField(
        label="Pregunta de evaluación",
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    descripcion = forms.CharField(
        label="Descripción o guía",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )
    obligatorio = forms.BooleanField(
        label="Criterio obligatorio para finalizar evaluación",
        required=False,
    )


class ObservacionesEvaluacionForm(forms.Form):
    observaciones = forms.CharField(
        label="Observaciones generales del objetivo",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
