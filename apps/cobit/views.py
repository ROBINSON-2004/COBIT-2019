"""Vistas del catálogo COBIT 2019: consulta, importación autorizada y gestión de criterios."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import services
from .forms import CriterioForm, ImportacionCobitForm
from .models import Criterio, DominioCOBIT, ObjetivoCOBIT


def lista(request):
    dominio_sel = request.GET.get("dominio", "").strip().upper()
    q = request.GET.get("q", "").strip()
    autorizacion = request.GET.get("autorizacion", "")

    dominios = DominioCOBIT.objects.annotate(
        total_objetivos=Count("objetivos"),
        pendientes=Count("objetivos", filter=Q(objetivos__pendiente_autorizacion=True)),
    )

    objetivos = ObjetivoCOBIT.objects.select_related("dominio").annotate(
        total_practicas=Count("practicas", distinct=True),
        total_criterios=Count("criterios", filter=Q(criterios__activo=True), distinct=True),
    )

    if dominio_sel:
        objetivos = objetivos.filter(dominio__codigo=dominio_sel)
    if q:
        objetivos = objetivos.filter(
            Q(codigo__icontains=q) | Q(nombre__icontains=q) | Q(descripcion__icontains=q)
        )
    if autorizacion == "autorizados":
        objetivos = objetivos.filter(pendiente_autorizacion=False)
    elif autorizacion == "pendientes":
        objetivos = objetivos.filter(pendiente_autorizacion=True)

    return render(
        request,
        "cobit/lista.html",
        {
            "dominios": dominios,
            "objetivos": objetivos,
            "dominio_sel": dominio_sel,
            "q": q,
            "autorizacion": autorizacion,
            "total_pendientes": ObjetivoCOBIT.objects.filter(pendiente_autorizacion=True).count(),
        },
    )


def objetivo_detalle(request, codigo):
    objetivo = get_object_or_404(
        ObjetivoCOBIT.objects.select_related("dominio"),
        codigo=codigo.upper(),
    )
    practicas = objetivo.practicas.all()
    criterios = objetivo.criterios.select_related("practica").all()
    return render(
        request,
        "cobit/objetivo_detalle.html",
        {
            "objetivo": objetivo,
            "practicas": practicas,
            "criterios": criterios,
        },
    )


def criterio_crear(request, codigo):
    objetivo = get_object_or_404(ObjetivoCOBIT, codigo=codigo.upper())
    form = CriterioForm(request.POST or None, objetivo=objetivo)
    if request.method == "POST" and form.is_valid():
        criterio = form.save(commit=False)
        services.guardar_criterio(criterio, usuario=request.user, creando=True)
        messages.success(request, "Criterio de evaluación registrado correctamente.")
        return redirect("cobit:objetivo_detalle", codigo=objetivo.codigo)
    return render(
        request,
        "cobit/criterio_form.html",
        {"form": form, "objetivo": objetivo, "titulo": f"Nuevo criterio — {objetivo.codigo}"},
    )


def criterio_editar(request, pk):
    criterio = get_object_or_404(Criterio.objects.select_related("objetivo"), pk=pk)
    form = CriterioForm(request.POST or None, instance=criterio, objetivo=criterio.objetivo)
    if request.method == "POST" and form.is_valid():
        actualizado = form.save(commit=False)
        services.guardar_criterio(
            actualizado,
            usuario=request.user,
            creando=False,
            campos_cambiados=form.changed_data,
        )
        messages.success(request, "Criterio de evaluación actualizado.")
        return redirect("cobit:objetivo_detalle", codigo=criterio.objetivo.codigo)
    return render(
        request,
        "cobit/criterio_form.html",
        {
            "form": form,
            "objetivo": criterio.objetivo,
            "titulo": f"Editar criterio — {criterio.objetivo.codigo}",
        },
    )


@require_POST
def criterio_cambiar_estado(request, pk):
    criterio = get_object_or_404(Criterio.objects.select_related("objetivo"), pk=pk)
    nuevo_estado = not criterio.activo
    if services.cambiar_estado_criterio(criterio, nuevo_estado, request.user):
        messages.success(
            request,
            "Criterio reactivado." if nuevo_estado else "Criterio desactivado; las evaluaciones históricas se conservan.",
        )
    return redirect("cobit:objetivo_detalle", codigo=criterio.objetivo.codigo)


def importar(request):
    form = ImportacionCobitForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        formato = form.cleaned_data["formato"]
        contenido = form.cleaned_data["archivo"].read()
        fuente = form.cleaned_data["fuente"]
        version = form.cleaned_data["version"]
        fecha = form.cleaned_data["fecha"]
        try:
            if formato == "json":
                resumen = services.importar_catalogo_json(
                    contenido,
                    usuario=request.user,
                    fuente=fuente,
                    version=version,
                    fecha_valor=fecha,
                )
            else:
                tipo_csv = "objetivos" if formato == "csv_objetivos" else "practicas"
                resumen = services.importar_catalogo_csv(
                    contenido,
                    tipo=tipo_csv,
                    fuente=fuente,
                    version=version,
                    fecha_valor=fecha,
                    usuario=request.user,
                )
        except ValidationError as exc:
            for msg in exc.messages:
                form.add_error(None, msg)
        else:
            messages.success(
                request,
                f"Importación {resumen['formato']} aplicada: "
                f"{resumen['objetivos_actualizados']} objetivos actualizados, "
                f"{resumen['practicas_creadas']} prácticas creadas, "
                f"{resumen['practicas_actualizadas']} prácticas actualizadas.",
            )
            return redirect("cobit:lista")
    return render(request, "cobit/importar.html", {"form": form})
