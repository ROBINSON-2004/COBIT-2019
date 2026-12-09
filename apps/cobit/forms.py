"""Formularios del catálogo COBIT 2019: criterios e importación validada."""

import os

from django import forms

from .models import Criterio, PracticaCOBIT
from .services import MAX_IMPORT_BYTES


class CriterioForm(forms.ModelForm):
    class Meta:
        model = Criterio
        fields = ["practica", "pregunta", "descripcion", "obligatorio", "origen", "version"]
        widgets = {
            "pregunta": forms.Textarea(attrs={"rows": 3}),
            "descripcion": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, objetivo, **kwargs):
        super().__init__(*args, **kwargs)
        self.objetivo = objetivo
        self.fields["practica"].queryset = PracticaCOBIT.objects.filter(objetivo=objetivo)
        self.fields["practica"].required = False
        self.fields["practica"].empty_label = "Sin práctica específica"
        self.fields["origen"].help_text = (
            "Los criterios elaborados por el auditor deben marcarse como propios de AUDITPRO."
        )

    def clean_pregunta(self):
        pregunta = " ".join(self.cleaned_data["pregunta"].split())
        if not pregunta:
            raise forms.ValidationError("La pregunta del criterio es obligatoria.")
        return pregunta

    def save(self, commit=True):
        criterio = super().save(commit=False)
        criterio.objetivo = self.objetivo
        if commit:
            criterio.full_clean()
            criterio.save()
        return criterio


class ImportacionCobitForm(forms.Form):
    FORMATO_CHOICES = [
        ("json", "JSON (objetivos y/o prácticas)"),
        ("csv_objetivos", "CSV — Objetivos"),
        ("csv_practicas", "CSV — Prácticas"),
    ]

    formato = forms.ChoiceField(label="Formato del archivo", choices=FORMATO_CHOICES)
    archivo = forms.FileField(label="Archivo autorizado (JSON o CSV, máx. 5 MiB)")
    fuente = forms.CharField(
        label="Fuente autorizada",
        max_length=200,
        required=False,
        help_text="Obligatorio para CSV; en JSON puede venir dentro del archivo o sobreescribirse aquí.",
    )
    version = forms.CharField(
        label="Versión",
        max_length=30,
        required=False,
        help_text="Obligatorio para CSV; en JSON puede venir dentro del archivo.",
    )
    fecha = forms.DateField(
        label="Fecha de la fuente",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Formato AAAA-MM-DD. Obligatorio para CSV; en JSON puede venir dentro del archivo.",
    )

    def clean(self):
        datos = super().clean()
        formato = datos.get("formato")
        archivo = datos.get("archivo")
        if archivo:
            if archivo.size > MAX_IMPORT_BYTES:
                self.add_error("archivo", "El archivo supera el límite máximo de 5 MiB.")
            ext = os.path.splitext(archivo.name)[1].lower()
            esperada = ".json" if formato == "json" else ".csv"
            if ext != esperada:
                self.add_error("archivo", f"La extensión del archivo debe ser {esperada}.")
        if formato in {"csv_objetivos", "csv_practicas"}:
            if not (datos.get("fuente") or "").strip():
                self.add_error("fuente", "La fuente autorizada es obligatoria para CSV.")
            if not (datos.get("version") or "").strip():
                self.add_error("version", "La versión es obligatoria para CSV.")
            if not datos.get("fecha"):
                self.add_error("fecha", "La fecha de la fuente es obligatoria para CSV.")
        return datos
