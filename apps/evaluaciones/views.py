"""Vistas de evaluación por objetivo y resultados agregados por dominio y auditoría."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.auditorias.models import Auditoria

from . import services
from .forms import CriterioPersonalizadoForm, ObservacionesEvaluacionForm
from .models import CriterioAuditoria, Evaluacion, Respuesta


def detalle(request, pk):
    evaluacion = get_object_or_404(
        Evaluacion.objects.select_related(
            "objetivo_auditoria__auditoria__institucion",
            "objetivo_auditoria__objetivo__dominio",
        ),
        pk=pk,
    )
    respuestas = list(
        evaluacion.respuestas.filter(criterio_auditoria__activo=True)
        .select_related("criterio_auditoria")
        .order_by("criterio_auditoria__orden", "id")
    )
    metricas = services.calcular_metricas_respuestas(respuestas)
    evidencias = evaluacion.evidencias.all()

    return render(
        request,
        "evaluaciones/detalle.html",
        {
            "evaluacion": evaluacion,
            "auditoria": evaluacion.objetivo_auditoria.auditoria,
            "objetivo_auditoria": evaluacion.objetivo_auditoria,
            "respuestas": respuestas,
            "estados_respuesta": Respuesta.Estado.choices,
            "metricas": metricas,
            "evidencias": evidencias,
            "form_criterio": CriterioPersonalizadoForm(),
            "form_observaciones": ObservacionesEvaluacionForm(
                initial={"observaciones": evaluacion.observaciones}
            ),
        },
    )


@require_POST
def responder_criterio(request, pk):
    evaluacion = get_object_or_404(Evaluacion, pk=pk)
    criterio_id = request.POST.get("criterio_auditoria_id", "")
    criterio = get_object_or_404(CriterioAuditoria, pk=criterio_id)
    estado = request.POST.get("estado", "")
    comentario = request.POST.get("comentario", "")

    try:
        _, metricas = services.guardar_respuesta(
            evaluacion,
            criterio,
            estado,
            comentario=comentario,
            usuario=request.user,
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"Respuesta guardada. Cumplimiento del objetivo: {metricas['porcentaje_texto']}.",
        )
    return redirect("evaluaciones:detalle", pk=evaluacion.pk)


@require_POST
def agregar_criterio(request, pk):
    evaluacion = get_object_or_404(Evaluacion, pk=pk)
    form = CriterioPersonalizadoForm(request.POST)
    if form.is_valid():
        try:
            services.agregar_criterio_personalizado(
                evaluacion,
                pregunta=form.cleaned_data["pregunta"],
                descripcion=form.cleaned_data["descripcion"],
                obligatorio=form.cleaned_data["obligatorio"],
                usuario=request.user,
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(request, "Criterio personalizado agregado a la evaluación.")
    else:
        messages.error(request, "Complete los datos obligatorios del criterio.")
    return redirect("evaluaciones:detalle", pk=evaluacion.pk)


@require_POST
def guardar_observaciones(request, pk):
    evaluacion = get_object_or_404(Evaluacion, pk=pk)
    form = ObservacionesEvaluacionForm(request.POST)
    if form.is_valid():
        try:
            services.actualizar_observaciones(
                evaluacion,
                form.cleaned_data["observaciones"],
                usuario=request.user,
            )
        except ValidationError as exc:
            messages.error(request, " ".join(exc.messages))
        else:
            messages.success(request, "Observaciones actualizadas.")
    return redirect("evaluaciones:detalle", pk=evaluacion.pk)


@require_POST
def finalizar(request, pk):
    evaluacion = get_object_or_404(Evaluacion, pk=pk)
    try:
        _, metricas = services.finalizar_evaluacion(evaluacion, usuario=request.user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"Evaluación finalizada ({metricas['porcentaje_texto']}).",
        )
    return redirect("evaluaciones:detalle", pk=evaluacion.pk)


@require_POST
def reabrir(request, pk):
    evaluacion = get_object_or_404(Evaluacion, pk=pk)
    motivo = request.POST.get("motivo", "")
    try:
        services.reabrir_evaluacion(evaluacion, motivo=motivo, usuario=request.user)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(request, "Evaluación devuelta a borrador.")
    return redirect("evaluaciones:detalle", pk=evaluacion.pk)


def resultados_auditoria(request, auditoria_pk):
    auditoria = get_object_or_404(
        Auditoria.objects.select_related("institucion", "tipo", "auditor"),
        pk=auditoria_pk,
    )
    resultados = services.calcular_resultados_auditoria(auditoria)
    return render(
        request,
        "evaluaciones/resultados.html",
        {"auditoria": auditoria, "resultados": resultados},
    )
