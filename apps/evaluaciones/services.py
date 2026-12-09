"""Servicios de dominio para evaluaciones, fórmula ponderada y agregación por dominio/auditoría."""

from __future__ import annotations

from collections import OrderedDict
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.cobit.models import Criterio
from apps.historial import services as historial

from .models import CriterioAuditoria, Evaluacion, Respuesta

METODOLOGIA_VERSION = "AUDITPRO-1.0"
ESTADOS_CON_JUSTIFICACION = frozenset(
    {
        Respuesta.Estado.NO_APLICA,
        Respuesta.Estado.NO_CUMPLE,
        Respuesta.Estado.PARCIAL,
    }
)


def formatear_porcentaje(valor: Decimal | None) -> str:
    """Redondea a 2 decimales solo al presentar; None se muestra como «Sin datos»."""
    if valor is None:
        return "Sin datos"
    redondeado = valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{redondeado}%"


def calcular_metricas_desde_conteos(
    cumple: int,
    parcial: int,
    no_cumple: int,
    no_aplica: int,
    pendiente: int,
) -> dict:
    """Fórmula AUDITPRO: 100 * (C + 0.5 * P) / (C + P + NC). Excluye NA y PENDIENTE del denominador."""
    aplicables = cumple + parcial + no_cumple
    respondidas = aplicables + no_aplica
    total = respondidas + pendiente

    if aplicables == 0:
        porcentaje_exacto = None
    else:
        numerador = Decimal(cumple) + Decimal("0.5") * Decimal(parcial)
        porcentaje_exacto = (Decimal(100) * numerador) / Decimal(aplicables)

    if total == 0:
        avance = Decimal("0.00")
    else:
        avance = ((Decimal(100) * Decimal(respondidas)) / Decimal(total)).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )

    return {
        "metodologia_version": METODOLOGIA_VERSION,
        "cumple": cumple,
        "parcial": parcial,
        "no_cumple": no_cumple,
        "no_aplica": no_aplica,
        "pendiente": pendiente,
        "aplicables": aplicables,
        "respondidas": respondidas,
        "total": total,
        "porcentaje_exacto": porcentaje_exacto,
        "porcentaje_texto": formatear_porcentaje(porcentaje_exacto),
        "avance_porcentaje": avance,
    }


def calcular_metricas_respuestas(respuestas) -> dict:
    conteos = {
        Respuesta.Estado.CUMPLE: 0,
        Respuesta.Estado.PARCIAL: 0,
        Respuesta.Estado.NO_CUMPLE: 0,
        Respuesta.Estado.NO_APLICA: 0,
        Respuesta.Estado.PENDIENTE: 0,
    }
    for r in respuestas:
        if r.estado in conteos:
            conteos[r.estado] += 1
    return calcular_metricas_desde_conteos(
        cumple=conteos[Respuesta.Estado.CUMPLE],
        parcial=conteos[Respuesta.Estado.PARCIAL],
        no_cumple=conteos[Respuesta.Estado.NO_CUMPLE],
        no_aplica=conteos[Respuesta.Estado.NO_APLICA],
        pendiente=conteos[Respuesta.Estado.PENDIENTE],
    )


def recalcular_evaluacion(evaluacion: Evaluacion) -> dict:
    """Recalcula el porcentaje de una evaluación con sus respuestas activas y lo persiste."""
    respuestas = list(
        evaluacion.respuestas.filter(criterio_auditoria__activo=True).select_related(
            "criterio_auditoria"
        )
    )
    metricas = calcular_metricas_respuestas(respuestas)
    exacto = metricas["porcentaje_exacto"]
    evaluacion.porcentaje = (
        None if exacto is None else exacto.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    )
    evaluacion.save(update_fields=["porcentaje", "actualizado_en"])
    return metricas


@transaction.atomic
def inicializar_evaluacion_objetivo(objetivo_auditoria) -> Evaluacion:
    """Congela criterios activos del objetivo COBIT y crea evaluación + respuestas pendientes."""
    evaluacion, _ = Evaluacion.objects.get_or_create(
        objetivo_auditoria=objetivo_auditoria,
        defaults={"estado": Evaluacion.Estado.BORRADOR, "porcentaje": None},
    )

    criterios_activos = Criterio.objects.filter(
        objetivo=objetivo_auditoria.objetivo,
        activo=True,
    ).order_by("id")

    ya_congelados = set(
        CriterioAuditoria.objects.filter(
            objetivo_auditoria=objetivo_auditoria,
            criterio_origen__isnull=False,
        ).values_list("criterio_origen_id", flat=True)
    )

    orden = CriterioAuditoria.objects.filter(objetivo_auditoria=objetivo_auditoria).count()
    for crit in criterios_activos:
        if crit.pk in ya_congelados:
            continue
        orden += 1
        ca = CriterioAuditoria.objects.create(
            objetivo_auditoria=objetivo_auditoria,
            criterio_origen=crit,
            pregunta_snapshot=crit.pregunta,
            descripcion_snapshot=crit.descripcion,
            obligatorio=crit.obligatorio,
            orden=orden,
            origen=crit.origen,
            activo=True,
        )
        Respuesta.objects.create(
            evaluacion=evaluacion,
            criterio_auditoria=ca,
            estado=Respuesta.Estado.PENDIENTE,
        )

    return evaluacion


@transaction.atomic
def agregar_criterio_personalizado(
    evaluacion: Evaluacion,
    *,
    pregunta: str,
    descripcion: str = "",
    obligatorio: bool = False,
    usuario=None,
) -> CriterioAuditoria:
    """Agrega un criterio personalizado congelado a una evaluación editable."""
    evaluacion = Evaluacion.objects.select_for_update().select_related(
        "objetivo_auditoria__auditoria"
    ).get(pk=evaluacion.pk)
    if not evaluacion.es_editable:
        raise ValidationError("No se pueden agregar criterios a una evaluación cerrada o no editable.")

    pregunta_limpia = " ".join((pregunta or "").split())
    if not pregunta_limpia:
        raise ValidationError("La pregunta del criterio personalizado es obligatoria.")

    orden = CriterioAuditoria.objects.filter(
        objetivo_auditoria=evaluacion.objetivo_auditoria
    ).count() + 1

    criterio = CriterioAuditoria.objects.create(
        objetivo_auditoria=evaluacion.objetivo_auditoria,
        criterio_origen=None,
        pregunta_snapshot=pregunta_limpia,
        descripcion_snapshot=(descripcion or "").strip(),
        obligatorio=bool(obligatorio),
        orden=orden,
        origen=CriterioAuditoria.Origen.PERSONALIZADO,
        activo=True,
    )
    Respuesta.objects.create(
        evaluacion=evaluacion,
        criterio_auditoria=criterio,
        estado=Respuesta.Estado.PENDIENTE,
    )
    recalcular_evaluacion(evaluacion)

    historial.registrar_historial(
        usuario,
        historial.CREACION,
        "CriterioAuditoria",
        criterio.pk,
        {
            "codigo_auditoria": evaluacion.objetivo_auditoria.auditoria.codigo,
            "objetivo": evaluacion.objetivo_auditoria.codigo_snapshot,
            "obligatorio": criterio.obligatorio,
        },
    )
    return criterio


@transaction.atomic
def guardar_respuesta(
    evaluacion: Evaluacion,
    criterio_auditoria: CriterioAuditoria,
    estado: str,
    comentario: str = "",
    usuario=None,
) -> tuple[Respuesta, dict]:
    """Guarda la respuesta a un criterio verificando pertenencia, editabilidad y justificación."""
    evaluacion = Evaluacion.objects.select_for_update().select_related(
        "objetivo_auditoria__auditoria"
    ).get(pk=evaluacion.pk)

    if not evaluacion.es_editable:
        raise ValidationError("La evaluación no es editable (está finalizada o la auditoría está cerrada).")
    if criterio_auditoria.objetivo_auditoria_id != evaluacion.objetivo_auditoria_id:
        raise ValidationError("El criterio indicado no pertenece al objetivo de esta evaluación.")
    if not criterio_auditoria.activo:
        raise ValidationError("No se puede responder un criterio inactivo.")
    if estado not in Respuesta.Estado.values:
        raise ValidationError("Estado de respuesta inválido.")

    comentario_limpio = (comentario or "").strip()
    if estado in ESTADOS_CON_JUSTIFICACION and not comentario_limpio:
        raise ValidationError(
            "Debe registrar una justificación cuando la respuesta es Parcial, No cumple o No aplica."
        )

    respuesta, _ = Respuesta.objects.get_or_create(
        evaluacion=evaluacion,
        criterio_auditoria=criterio_auditoria,
        defaults={"estado": estado, "comentario": comentario_limpio},
    )
    respuesta.estado = estado
    respuesta.comentario = comentario_limpio
    respuesta.full_clean()
    respuesta.save()

    metricas = recalcular_evaluacion(evaluacion)
    historial.registrar_historial(
        usuario,
        historial.EVALUACION_RESPUESTA,
        "Evaluacion",
        evaluacion.pk,
        {
            "codigo_auditoria": evaluacion.objetivo_auditoria.auditoria.codigo,
            "objetivo": evaluacion.objetivo_auditoria.codigo_snapshot,
            "criterio_id": criterio_auditoria.pk,
            "estado": estado,
            "porcentaje": metricas["porcentaje_texto"],
        },
    )
    return respuesta, metricas


@transaction.atomic
def actualizar_observaciones(evaluacion: Evaluacion, observaciones: str, usuario=None) -> Evaluacion:
    evaluacion = Evaluacion.objects.select_for_update().select_related(
        "objetivo_auditoria__auditoria"
    ).get(pk=evaluacion.pk)
    if not evaluacion.es_editable:
        raise ValidationError("No se pueden editar observaciones de una evaluación no editable.")
    evaluacion.observaciones = (observaciones or "").strip()
    evaluacion.save(update_fields=["observaciones", "actualizado_en"])
    historial.registrar_historial(
        usuario,
        historial.EDICION,
        "Evaluacion",
        evaluacion.pk,
        {
            "codigo_auditoria": evaluacion.objetivo_auditoria.auditoria.codigo,
            "objetivo": evaluacion.objetivo_auditoria.codigo_snapshot,
            "campo": "observaciones",
        },
    )
    return evaluacion


@transaction.atomic
def finalizar_evaluacion(evaluacion: Evaluacion, usuario=None) -> tuple[Evaluacion, dict]:
    """Finaliza una evaluación rechazando criterios obligatorios pendientes y validando justificaciones."""
    evaluacion = Evaluacion.objects.select_for_update().select_related(
        "objetivo_auditoria__auditoria"
    ).get(pk=evaluacion.pk)
    if not evaluacion.es_editable:
        raise ValidationError("La evaluación ya está finalizada o la auditoría no es editable.")

    criterios_activos = list(
        CriterioAuditoria.objects.filter(
            objetivo_auditoria=evaluacion.objetivo_auditoria,
            activo=True,
        )
    )
    respuestas_por_criterio = {
        r.criterio_auditoria_id: r for r in evaluacion.respuestas.select_related("criterio_auditoria")
    }

    for crit in criterios_activos:
        resp = respuestas_por_criterio.get(crit.pk)
        if crit.obligatorio and (resp is None or resp.estado == Respuesta.Estado.PENDIENTE):
            raise ValidationError(
                "No se puede finalizar la evaluación mientras existan criterios obligatorios pendientes."
            )
        if resp is not None and resp.estado in ESTADOS_CON_JUSTIFICACION and not resp.comentario.strip():
            raise ValidationError(
                "Todas las respuestas Parcial, No cumple o No aplica deben contar con justificación."
            )

    metricas = recalcular_evaluacion(evaluacion)
    evaluacion.estado = Evaluacion.Estado.FINAL
    evaluacion.save(update_fields=["estado", "actualizado_en"])

    historial.registrar_historial(
        usuario,
        historial.EVALUACION_FINALIZADA,
        "Evaluacion",
        evaluacion.pk,
        {
            "codigo_auditoria": evaluacion.objetivo_auditoria.auditoria.codigo,
            "objetivo": evaluacion.objetivo_auditoria.codigo_snapshot,
            "porcentaje": metricas["porcentaje_texto"],
            "pendientes": metricas["pendiente"],
        },
    )
    return evaluacion, metricas


@transaction.atomic
def reabrir_evaluacion(evaluacion: Evaluacion, motivo: str, usuario=None) -> Evaluacion:
    """Devuelve una evaluación FINAL a BORRADOR mientras la auditoría siga editable."""
    evaluacion = Evaluacion.objects.select_for_update().select_related(
        "objetivo_auditoria__auditoria"
    ).get(pk=evaluacion.pk)
    if not evaluacion.objetivo_auditoria.auditoria.es_editable:
        raise ValidationError("No se puede reabrir una evaluación de una auditoría cerrada o cancelada.")
    if evaluacion.estado != Evaluacion.Estado.FINAL:
        raise ValidationError("La evaluación ya se encuentra en borrador.")
    motivo_limpio = (motivo or "").strip()
    if not motivo_limpio:
        raise ValidationError("Debe registrar un motivo para reabrir la evaluación.")

    evaluacion.estado = Evaluacion.Estado.BORRADOR
    evaluacion.save(update_fields=["estado", "actualizado_en"])
    historial.registrar_historial(
        usuario,
        historial.EVALUACION_REABIERTA,
        "Evaluacion",
        evaluacion.pk,
        {
            "codigo_auditoria": evaluacion.objetivo_auditoria.auditoria.codigo,
            "objetivo": evaluacion.objetivo_auditoria.codigo_snapshot,
            "motivo": motivo_limpio,
        },
    )
    return evaluacion


def calcular_resultados_auditoria(auditoria) -> dict:
    """Calcula resultados por objetivo, por dominio y global agregando conteos de respuestas."""
    objetivos_activos = list(
        auditoria.objetivos_seleccionados.filter(estado="ACTIVO")
        .select_related("objetivo__dominio")
        .order_by("codigo_snapshot")
    )

    resultados_objetivos = []
    acum_dominios: OrderedDict[str, dict] = OrderedDict()
    totales = {"cumple": 0, "parcial": 0, "no_cumple": 0, "no_aplica": 0, "pendiente": 0}

    for obj_aud in objetivos_activos:
        evaluacion = getattr(obj_aud, "evaluacion", None)
        if evaluacion is None:
            respuestas = []
        else:
            respuestas = list(
                evaluacion.respuestas.filter(criterio_auditoria__activo=True)
            )
        metricas = calcular_metricas_respuestas(respuestas)
        dom = obj_aud.objetivo.dominio

        resultados_objetivos.append(
            {
                "objetivo_auditoria": obj_aud,
                "evaluacion": evaluacion,
                "dominio_codigo": dom.codigo,
                "dominio_nombre": dom.nombre,
                "metricas": metricas,
            }
        )

        if dom.codigo not in acum_dominios:
            acum_dominios[dom.codigo] = {
                "codigo": dom.codigo,
                "nombre": dom.nombre,
                "objetivos_count": 0,
                "cumple": 0,
                "parcial": 0,
                "no_cumple": 0,
                "no_aplica": 0,
                "pendiente": 0,
            }
        d = acum_dominios[dom.codigo]
        d["objetivos_count"] += 1
        for k in totales:
            d[k] += metricas[k]
            totales[k] += metricas[k]

    resultados_dominios = []
    for dom_data in acum_dominios.values():
        m_dom = calcular_metricas_desde_conteos(
            cumple=dom_data["cumple"],
            parcial=dom_data["parcial"],
            no_cumple=dom_data["no_cumple"],
            no_aplica=dom_data["no_aplica"],
            pendiente=dom_data["pendiente"],
        )
        resultados_dominios.append(
            {
                "codigo": dom_data["codigo"],
                "nombre": dom_data["nombre"],
                "objetivos_count": dom_data["objetivos_count"],
                "metricas": m_dom,
            }
        )

    global_metricas = calcular_metricas_desde_conteos(**totales)
    return {
        "metodologia_version": METODOLOGIA_VERSION,
        "objetivos": resultados_objetivos,
        "dominios": resultados_dominios,
        "global": global_metricas,
    }
