"""Vistas del catálogo de tipos de auditoría."""

from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.historial import services as historial

from .forms import TipoAuditoriaForm
from .models import TipoAuditoria


def tipos_lista(request):
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "")
    qs = TipoAuditoria.objects.all()
    if q:
        qs = qs.filter(nombre__icontains=q)
    if estado == "activos":
        qs = qs.filter(activo=True)
    elif estado == "inactivos":
        qs = qs.filter(activo=False)
    return render(request, "auditorias/tipos_lista.html", {"tipos": qs, "q": q, "estado": estado})


def tipos_crear(request):
    form = TipoAuditoriaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            tipo = form.save()
            historial.registrar_historial(
                request.user, historial.CREACION, "TipoAuditoria", tipo.pk, {"nombre": tipo.nombre}
            )
        messages.success(request, "Tipo de auditoría creado.")
        return redirect("auditorias:tipos_lista")
    return render(request, "auditorias/tipos_form.html", {"form": form, "titulo": "Nuevo tipo de auditoría"})


def tipos_editar(request, pk):
    tipo = get_object_or_404(TipoAuditoria, pk=pk)
    form = TipoAuditoriaForm(request.POST or None, instance=tipo)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            tipo = form.save()
            historial.registrar_historial(
                request.user, historial.EDICION, "TipoAuditoria", tipo.pk,
                {"campos": sorted(form.changed_data)},
            )
        messages.success(request, "Tipo de auditoría actualizado.")
        return redirect("auditorias:tipos_lista")
    return render(request, "auditorias/tipos_form.html", {"form": form, "titulo": f"Editar {tipo.nombre}"})


@require_POST
def tipos_cambiar_estado(request, pk):
    tipo = get_object_or_404(TipoAuditoria, pk=pk)
    with transaction.atomic():
        tipo.activo = not tipo.activo
        tipo.save(update_fields=["activo"])
        historial.registrar_historial(
            request.user,
            historial.REACTIVACION if tipo.activo else historial.DESACTIVACION,
            "TipoAuditoria", tipo.pk, {"nombre": tipo.nombre},
        )
    messages.success(request, "Tipo reactivado." if tipo.activo else "Tipo desactivado; las referencias históricas se conservan.")
    return redirect("auditorias:tipos_lista")
