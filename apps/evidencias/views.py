"""Vistas protegidas para consulta, carga y descarga privada de evidencias."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from apps.auditorias.models import Auditoria
from apps.historial import services as historial

from . import services
from .forms import EvidenciaForm, VinculosEvidenciaForm
from .models import Evidencia

POR_PAGINA = 15


def lista(request):
    q = request.GET.get("q", "").strip()
    auditoria_id = request.GET.get("auditoria", "")

    qs = (
        Evidencia.objects.select_related("auditoria__institucion")
        .prefetch_related("evaluaciones__objetivo_auditoria")
        .order_by("-fecha_evidencia", "-id")
    )
    if q:
        qs = qs.filter(
            Q(nombre__icontains=q)
            | Q(descripcion__icontains=q)
            | Q(nombre_original__icontains=q)
            | Q(auditoria__codigo__icontains=q)
        )
    if auditoria_id.isdigit():
        qs = qs.filter(auditoria_id=int(auditoria_id))

    pagina = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "evidencias/lista.html",
        {
            "page_obj": pagina,
            "q": q,
            "auditoria_id": auditoria_id,
            "auditorias": Auditoria.objects.order_by("-codigo"),
            "querystring": params.urlencode(),
        },
    )


def crear(request, auditoria_pk):
    auditoria = get_object_or_404(Auditoria, pk=auditoria_pk)
    if not auditoria.es_editable:
        messages.error(request, "No se pueden adjuntar evidencias a una auditoría cerrada o cancelada.")
        return redirect("auditorias:detalle", pk=auditoria.pk)

    inicial = {}
    eval_pre = request.GET.get("evaluacion")
    if eval_pre and eval_pre.isdigit():
        inicial["evaluaciones"] = [int(eval_pre)]

    form = EvidenciaForm(
        request.POST or None,
        request.FILES or None,
        auditoria=auditoria,
        initial=inicial,
    )
    if request.method == "POST" and form.is_valid():
        try:
            evidencia = services.adjuntar_evidencia(
                auditoria,
                nombre=form.cleaned_data["nombre"],
                descripcion=form.cleaned_data["descripcion"],
                fecha_evidencia=form.cleaned_data["fecha_evidencia"],
                archivo=form.cleaned_data["archivo"],
                evaluaciones=form.cleaned_data["evaluaciones"],
                usuario=request.user,
            )
        except ValidationError as exc:
            for msg in exc.messages:
                form.add_error(None, msg)
        else:
            messages.success(request, f"Evidencia '{evidencia.nombre}' adjuntada con SHA-256 verificado.")
            return redirect("evidencias:detalle", pk=evidencia.pk)

    return render(
        request,
        "evidencias/form.html",
        {"form": form, "auditoria": auditoria},
    )


def detalle(request, pk):
    evidencia = get_object_or_404(
        Evidencia.objects.select_related("auditoria__institucion").prefetch_related(
            "evaluaciones__objetivo_auditoria"
        ),
        pk=pk,
    )
    form_vinculos = VinculosEvidenciaForm(
        request.POST or None,
        auditoria=evidencia.auditoria,
        initial={"evaluaciones": evidencia.evaluaciones.all()},
    )
    if request.method == "POST" and form_vinculos.is_valid():
        try:
            services.actualizar_vinculos_evidencia(
                evidencia,
                form_vinculos.cleaned_data["evaluaciones"],
                usuario=request.user,
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(request, "Vínculos de la evidencia actualizados.")
            return redirect("evidencias:detalle", pk=evidencia.pk)

    return render(
        request,
        "evidencias/detalle.html",
        {"evidencia": evidencia, "form_vinculos": form_vinculos},
    )


def descargar(request, pk):
    """Descarga protegida de evidencia privada con Content-Disposition: attachment y nosniff."""
    evidencia = get_object_or_404(Evidencia.objects.select_related("auditoria"), pk=pk)
    if not evidencia.archivo or not evidencia.archivo.storage.exists(evidencia.archivo.name):
        raise Http404("Archivo de evidencia no disponible.")

    historial.registrar_historial(
        request.user,
        historial.DESCARGA_EVIDENCIA,
        "Evidencia",
        evidencia.pk,
        {"codigo_auditoria": evidencia.auditoria.codigo, "sha256": evidencia.sha256},
    )
    respuesta = FileResponse(
        evidencia.archivo.open("rb"),
        content_type=evidencia.tipo_mime,
        as_attachment=True,
        filename=evidencia.nombre_original,
    )
    respuesta["X-Content-Type-Options"] = "nosniff"
    return respuesta
