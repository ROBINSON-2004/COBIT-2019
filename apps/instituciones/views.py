"""Vistas de instituciones: listado con búsqueda, alta, edición, desactivación y logo privado."""

import mimetypes
import os

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.historial import services as historial

from . import services
from .forms import InstitucionForm
from .models import Institucion

POR_PAGINA = 10


def lista(request):
    q = request.GET.get("q", "").strip()
    tipo = request.GET.get("tipo", "")
    estado = request.GET.get("estado", "")
    qs = Institucion.objects.all()
    if q:
        qs = qs.filter(
            Q(nombre__icontains=q)
            | Q(ruc__icontains=q)
            | Q(representante__icontains=q)
            | Q(ciudad__icontains=q)
        )
    if tipo in Institucion.Tipo.values:
        qs = qs.filter(tipo=tipo)
    if estado == "activas":
        qs = qs.filter(activo=True)
    elif estado == "inactivas":
        qs = qs.filter(activo=False)
    pagina = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "instituciones/lista.html", {
        "page_obj": pagina,
        "q": q,
        "tipo": tipo,
        "estado": estado,
        "tipos": Institucion.Tipo.choices,
        "querystring": params.urlencode(),
    })


def crear(request):
    form = InstitucionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            inst = form.save()
            historial.registrar_historial(
                request.user, historial.CREACION, "Institucion", inst.pk, {"nombre": inst.nombre}
            )
        messages.success(request, "Institución registrada correctamente.")
        return redirect("instituciones:detalle", pk=inst.pk)
    return render(request, "instituciones/form.html", {"form": form, "titulo": "Nueva institución"})


def detalle(request, pk):
    return render(request, "instituciones/detalle.html",
                  {"inst": get_object_or_404(Institucion, pk=pk)})


def editar(request, pk):
    inst = get_object_or_404(Institucion, pk=pk)
    form = InstitucionForm(request.POST or None, request.FILES or None, instance=inst)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            inst = form.save()
            historial.registrar_historial(
                request.user, historial.EDICION, "Institucion", inst.pk,
                {"campos": sorted(form.changed_data)},
            )
        messages.success(request, "Institución actualizada correctamente.")
        return redirect("instituciones:detalle", pk=inst.pk)
    return render(request, "instituciones/form.html",
                  {"form": form, "titulo": f"Editar {inst.nombre}", "inst": inst})


def desactivar(request, pk):
    inst = get_object_or_404(Institucion, pk=pk)
    if request.method == "POST":
        if services.cambiar_estado(inst, False, request.user):
            messages.success(request, "Institución desactivada. Sus datos históricos se conservan.")
        return redirect("instituciones:detalle", pk=inst.pk)
    return render(request, "instituciones/confirmar_desactivar.html", {"inst": inst})


@require_POST
def activar(request, pk):
    inst = get_object_or_404(Institucion, pk=pk)
    if services.cambiar_estado(inst, True, request.user):
        messages.success(request, "Institución reactivada.")
    return redirect("instituciones:detalle", pk=inst.pk)


def logo(request, pk):
    inst = get_object_or_404(Institucion, pk=pk)
    if not inst.logo:
        raise Http404
    tipo = mimetypes.guess_type(os.path.basename(inst.logo.name))[0] or "application/octet-stream"
    return FileResponse(inst.logo.open("rb"), content_type=tipo)
