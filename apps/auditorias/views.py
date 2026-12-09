"""Vistas de auditorías, selección de objetivos COBIT y catálogo de tipos."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.auditores.models import Auditor
from apps.cobit.models import DominioCOBIT, ObjetivoCOBIT
from apps.evaluaciones.services import calcular_resultados_auditoria
from apps.historial import services as historial
from apps.historial.models import Historial
from apps.instituciones.models import Institucion

from . import services
from .forms import AuditoriaForm, TipoAuditoriaForm
from .models import Auditoria, ObjetivoAuditoria, TipoAuditoria

POR_PAGINA = 10


# ===== Tipos de auditoría (Fase 02) =====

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
                request.user,
                historial.EDICION,
                "TipoAuditoria",
                tipo.pk,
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
            "TipoAuditoria",
            tipo.pk,
            {"nombre": tipo.nombre},
        )
    messages.success(
        request,
        "Tipo reactivado." if tipo.activo else "Tipo desactivado; las referencias históricas se conservan.",
    )
    return redirect("auditorias:tipos_lista")


# ===== Auditorías (Fase 04) =====

def lista(request):
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "")
    institucion_id = request.GET.get("institucion", "")
    tipo_id = request.GET.get("tipo", "")

    qs = (
        Auditoria.objects.select_related("institucion", "tipo", "auditor")
        .annotate(
            total_objetivos=Count(
                "objetivos_seleccionados",
                filter=Q(objetivos_seleccionados__estado=ObjetivoAuditoria.Estado.ACTIVO),
            )
        )
        .order_by("-creado_en", "-id")
    )
    if q:
        qs = qs.filter(
            Q(codigo__icontains=q) | Q(area__icontains=q) | Q(institucion__nombre__icontains=q)
        )
    if estado in Auditoria.Estado.values:
        qs = qs.filter(estado=estado)
    if institucion_id.isdigit():
        qs = qs.filter(institucion_id=int(institucion_id))
    if tipo_id.isdigit():
        qs = qs.filter(tipo_id=int(tipo_id))

    pagina = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "auditorias/lista.html",
        {
            "page_obj": pagina,
            "q": q,
            "estado": estado,
            "institucion_id": institucion_id,
            "tipo_id": tipo_id,
            "estados": Auditoria.Estado.choices,
            "instituciones": Institucion.objects.order_by("nombre"),
            "tipos": TipoAuditoria.objects.order_by("nombre"),
            "querystring": params.urlencode(),
        },
    )


def crear(request):
    auditor = Auditor.objects.filter(usuario=request.user).first()
    if auditor is None:
        messages.warning(
            request,
            "Complete primero su perfil profesional de auditor antes de crear una auditoría.",
        )
        return redirect("auditores:perfil")

    form = AuditoriaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            auditoria = services.crear_auditoria(form.cleaned_data, request.user)
        except ValidationError as exc:
            for msg in exc.messages:
                form.add_error(None, msg)
        else:
            messages.success(request, f"Auditoría {auditoria.codigo} creada correctamente.")
            return redirect("auditorias:detalle", pk=auditoria.pk)

    return render(
        request,
        "auditorias/form.html",
        {"form": form, "titulo": "Nueva auditoría"},
    )


def detalle(request, pk):
    auditoria = get_object_or_404(
        Auditoria.objects.select_related("institucion", "auditor", "tipo"),
        pk=pk,
    )
    objetivos_sel = auditoria.objetivos_seleccionados.select_related(
        "objetivo__dominio", "evaluacion"
    ).all()
    ids_objetivos = [str(o.pk) for o in objetivos_sel]
    registros_historial = Historial.objects.filter(
        Q(entidad="Auditoria", identificador=str(auditoria.pk))
        | Q(entidad="ObjetivoAuditoria", identificador__in=ids_objetivos)
    )[:25]
    resultados = calcular_resultados_auditoria(auditoria)

    return render(
        request,
        "auditorias/detalle.html",
        {
            "auditoria": auditoria,
            "objetivos_activos": [o for o in objetivos_sel if o.estado == ObjetivoAuditoria.Estado.ACTIVO],
            "objetivos_excluidos": [o for o in objetivos_sel if o.estado == ObjetivoAuditoria.Estado.EXCLUIDO],
            "transiciones": services.transiciones_permitidas(auditoria),
            "registros_historial": registros_historial,
            "resultados": resultados,
        },
    )


def editar(request, pk):
    auditoria = get_object_or_404(Auditoria, pk=pk)
    if not auditoria.es_editable:
        messages.error(request, "No se puede editar una auditoría finalizada o cancelada.")
        return redirect("auditorias:detalle", pk=auditoria.pk)

    form = AuditoriaForm(request.POST or None, instance=auditoria)
    if request.method == "POST" and form.is_valid():
        try:
            services.actualizar_auditoria(
                auditoria,
                form.cleaned_data,
                request.user,
                campos_cambiados=form.changed_data,
            )
        except ValidationError as exc:
            for msg in exc.messages:
                form.add_error(None, msg)
        else:
            messages.success(request, f"Auditoría {auditoria.codigo} actualizada.")
            return redirect("auditorias:detalle", pk=auditoria.pk)

    return render(
        request,
        "auditorias/form.html",
        {"form": form, "titulo": f"Editar {auditoria.codigo}", "auditoria": auditoria},
    )


@require_POST
def cambiar_estado(request, pk):
    auditoria = get_object_or_404(Auditoria, pk=pk)
    nuevo_estado = request.POST.get("estado", "").strip()
    motivo = request.POST.get("motivo", "")
    try:
        actualizada = services.cambiar_estado_auditoria(
            auditoria, nuevo_estado, request.user, motivo=motivo
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    else:
        messages.success(
            request,
            f"Estado actualizado a {actualizada.get_estado_display()}.",
        )
    return redirect("auditorias:detalle", pk=auditoria.pk)


def objetivos(request, pk):
    auditoria = get_object_or_404(
        Auditoria.objects.select_related("institucion", "tipo"),
        pk=pk,
    )
    if request.method == "POST":
        accion = request.POST.get("accion", "")
        motivo = request.POST.get("motivo", "")
        if accion == "agregar":
            objetivo_id = request.POST.get("objetivo_id", "")
            objetivo = get_object_or_404(ObjetivoCOBIT, pk=objetivo_id)
            try:
                sel = services.seleccionar_objetivo(auditoria, objetivo, request.user, motivo=motivo)
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                messages.success(
                    request,
                    f"Objetivo {sel.codigo_snapshot} incorporado a la auditoría.",
                )
        elif accion == "quitar":
            sel_id = request.POST.get("objetivo_auditoria_id", "")
            seleccion = get_object_or_404(ObjetivoAuditoria, pk=sel_id, auditoria=auditoria)
            try:
                modo = services.quitar_objetivo(auditoria, seleccion, request.user, motivo=motivo)
            except ValidationError as exc:
                messages.error(request, " ".join(exc.messages))
            else:
                texto = (
                    "Objetivo retirado de la planificación."
                    if modo == "retirado"
                    else "Objetivo marcado como excluido conservando sus datos históricos."
                )
                messages.success(request, texto)
        return redirect(request.get_full_path())

    dominio_sel = request.GET.get("dominio", "").strip().upper()
    q = request.GET.get("q", "").strip()

    seleccionados = list(
        auditoria.objetivos_seleccionados.select_related("objetivo__dominio").all()
    )
    activos_ids = {
        s.objetivo_id for s in seleccionados if s.estado == ObjetivoAuditoria.Estado.ACTIVO
    }

    disponibles = ObjetivoCOBIT.objects.filter(activo=True).select_related("dominio")
    if dominio_sel:
        disponibles = disponibles.filter(dominio__codigo=dominio_sel)
    if q:
        disponibles = disponibles.filter(Q(codigo__icontains=q) | Q(nombre__icontains=q))

    return render(
        request,
        "auditorias/objetivos.html",
        {
            "auditoria": auditoria,
            "dominios": DominioCOBIT.objects.all(),
            "dominio_sel": dominio_sel,
            "q": q,
            "seleccionados_activos": [
                s for s in seleccionados if s.estado == ObjetivoAuditoria.Estado.ACTIVO
            ],
            "seleccionados_excluidos": [
                s for s in seleccionados if s.estado == ObjetivoAuditoria.Estado.EXCLUIDO
            ],
            "disponibles": disponibles,
            "activos_ids": activos_ids,
            "requiere_motivo": auditoria.estado
            in {Auditoria.Estado.EJECUCION, Auditoria.Estado.REVISION},
        },
    )
