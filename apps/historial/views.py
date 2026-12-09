"""Consulta del historial append-only de AUDITPRO (RF-26)."""

from django.core.paginator import Paginator
from django.shortcuts import render

from .models import Historial

POR_PAGINA = 20


def lista(request):
    accion = request.GET.get("accion", "").strip()
    entidad = request.GET.get("entidad", "").strip()

    qs = Historial.objects.select_related("usuario").all()
    if accion:
        qs = qs.filter(accion=accion)
    if entidad:
        qs = qs.filter(entidad=entidad)

    pagina = Paginator(qs, POR_PAGINA).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)

    return render(
        request,
        "historial/lista.html",
        {
            "page_obj": pagina,
            "accion": accion,
            "entidad": entidad,
            "acciones": Historial.objects.order_by("accion").values_list("accion", flat=True).distinct(),
            "entidades": Historial.objects.order_by("entidad").values_list("entidad", flat=True).distinct(),
            "querystring": params.urlencode(),
        },
    )
