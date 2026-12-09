"""Servicios de dominio transaccionales para auditorías y selección de objetivos COBIT."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import connection, transaction

from apps.auditores.models import Auditor
from apps.cobit.models import ObjetivoCOBIT
from apps.historial import services as historial

from .models import Auditoria, ObjetivoAuditoria

TRANSICIONES = {
    Auditoria.Estado.PLANIFICACION: [
        (Auditoria.Estado.EJECUCION, "Iniciar ejecución", False),
        (Auditoria.Estado.CANCELADA, "Cancelar auditoría", True),
    ],
    Auditoria.Estado.EJECUCION: [
        (Auditoria.Estado.REVISION, "Pasar a revisión", False),
        (Auditoria.Estado.CANCELADA, "Cancelar auditoría", True),
    ],
    Auditoria.Estado.REVISION: [
        (Auditoria.Estado.EJECUCION, "Devolver a ejecución", True),
        (Auditoria.Estado.FINALIZADA, "Finalizar auditoría", False),
        (Auditoria.Estado.CANCELADA, "Cancelar auditoría", True),
    ],
    Auditoria.Estado.FINALIZADA: [],
    Auditoria.Estado.CANCELADA: [],
}


def transiciones_permitidas(auditoria: Auditoria) -> list[tuple[str, str, bool]]:
    """Devuelve lista de (estado_destino, etiqueta, requiere_motivo) permitidos."""
    return list(TRANSICIONES.get(auditoria.estado, []))


def _generar_codigo_auditoria(anio: int) -> str:
    """Genera un código único secuencial AUD-AAAA-NNNN dentro de una transacción."""
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_advisory_xact_lock(%s)", [400000 + anio])

    prefijo = f"AUD-{anio}-"
    ultimo = (
        Auditoria.objects.filter(codigo__startswith=prefijo)
        .order_by("-codigo")
        .values_list("codigo", flat=True)
        .first()
    )
    if ultimo:
        try:
            siguiente = int(ultimo.split("-")[-1]) + 1
        except ValueError:
            siguiente = Auditoria.objects.filter(codigo__startswith=prefijo).count() + 1
    else:
        siguiente = 1

    candidato = f"{prefijo}{siguiente:04d}"
    while Auditoria.objects.filter(codigo=candidato).exists():
        siguiente += 1
        candidato = f"{prefijo}{siguiente:04d}"
    return candidato


@transaction.atomic
def crear_auditoria(datos: dict, usuario) -> Auditoria:
    """Valida precondiciones, asigna código único transaccional y crea la auditoría."""
    auditor = Auditor.objects.filter(usuario=usuario).first()
    if auditor is None:
        raise ValidationError(
            "Debe completar primero el perfil profesional del auditor antes de crear una auditoría."
        )

    institucion = datos.get("institucion")
    tipo = datos.get("tipo")
    fecha_inicio = datos.get("fecha_inicio")
    fecha_fin = datos.get("fecha_fin")

    if institucion is None or not institucion.activo:
        raise ValidationError("Debe seleccionar una institución activa.")
    if tipo is None or not tipo.activo:
        raise ValidationError("Debe seleccionar un tipo de auditoría activo.")
    if not fecha_inicio or not fecha_fin:
        raise ValidationError("Las fechas de inicio y finalización son obligatorias.")
    if fecha_fin < fecha_inicio:
        raise ValidationError("La fecha de finalización no puede ser anterior a la fecha de inicio.")

    codigo = _generar_codigo_auditoria(fecha_inicio.year)
    auditoria = Auditoria(
        codigo=codigo,
        institucion=institucion,
        auditor=auditor,
        tipo=tipo,
        area=datos["area"].strip(),
        objetivo_general=datos["objetivo_general"].strip(),
        objetivos_especificos=datos["objetivos_especificos"].strip(),
        alcance=datos["alcance"].strip(),
        limitaciones=(datos.get("limitaciones") or "").strip(),
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        estado=Auditoria.Estado.PLANIFICACION,
    )
    auditoria.full_clean()
    auditoria.save()

    historial.registrar_historial(
        usuario,
        historial.CREACION,
        "Auditoria",
        auditoria.pk,
        {
            "codigo": auditoria.codigo,
            "institucion": institucion.nombre,
            "tipo": tipo.nombre,
        },
    )
    return auditoria


@transaction.atomic
def actualizar_auditoria(
    auditoria: Auditoria,
    datos: dict,
    usuario,
    campos_cambiados=None,
) -> Auditoria:
    """Actualiza datos de una auditoría editable respetando reglas de negocio."""
    auditoria = Auditoria.objects.select_for_update().get(pk=auditoria.pk)
    if not auditoria.es_editable:
        raise ValidationError("No se puede editar una auditoría finalizada o cancelada.")

    institucion = datos.get("institucion")
    tipo = datos.get("tipo")
    if institucion is None or (not institucion.activo and institucion.pk != auditoria.institucion_id):
        raise ValidationError("Debe seleccionar una institución activa.")
    if tipo is None or (not tipo.activo and tipo.pk != auditoria.tipo_id):
        raise ValidationError("Debe seleccionar un tipo de auditoría activo.")

    fecha_inicio = datos.get("fecha_inicio")
    fecha_fin = datos.get("fecha_fin")
    if fecha_fin < fecha_inicio:
        raise ValidationError("La fecha de finalización no puede ser anterior a la fecha de inicio.")

    auditoria.institucion = institucion
    auditoria.tipo = tipo
    auditoria.area = datos["area"].strip()
    auditoria.objetivo_general = datos["objetivo_general"].strip()
    auditoria.objetivos_especificos = datos["objetivos_especificos"].strip()
    auditoria.alcance = datos["alcance"].strip()
    auditoria.limitaciones = (datos.get("limitaciones") or "").strip()
    auditoria.fecha_inicio = fecha_inicio
    auditoria.fecha_fin = fecha_fin
    auditoria.full_clean()
    auditoria.save()

    historial.registrar_historial(
        usuario,
        historial.EDICION,
        "Auditoria",
        auditoria.pk,
        {
            "codigo": auditoria.codigo,
            "campos": sorted(campos_cambiados or []),
        },
    )
    return auditoria


@transaction.atomic
def cerrar_auditoria(auditoria: Auditoria, usuario) -> Auditoria:
    """Cierra la auditoría en estado REVISION exigiendo objetivos activos y congelando edición."""
    auditoria = Auditoria.objects.select_for_update().get(pk=auditoria.pk)
    if auditoria.estado != Auditoria.Estado.REVISION:
        raise ValidationError("Solo se puede finalizar una auditoría que esté en estado de revisión.")

    activos = list(
        auditoria.objetivos_seleccionados.filter(estado=ObjetivoAuditoria.Estado.ACTIVO)
    )
    if not activos:
        raise ValidationError("No se puede finalizar una auditoría sin objetivos seleccionados activos.")

    from apps.evaluaciones.models import CriterioAuditoria, Evaluacion, Respuesta

    for obj_aud in activos:
        evaluacion = Evaluacion.objects.filter(objetivo_auditoria=obj_aud).first()
        if evaluacion is None or evaluacion.estado != Evaluacion.Estado.FINAL:
            raise ValidationError(
                f"No se puede cerrar la auditoría: la evaluación de {obj_aud.codigo_snapshot} no está finalizada."
            )
        obligatorios_pendientes = CriterioAuditoria.objects.filter(
            objetivo_auditoria=obj_aud,
            activo=True,
            obligatorio=True,
        ).exclude(
            respuestas__evaluacion=evaluacion,
            respuestas__estado__in=[
                Respuesta.Estado.CUMPLE,
                Respuesta.Estado.PARCIAL,
                Respuesta.Estado.NO_CUMPLE,
                Respuesta.Estado.NO_APLICA,
            ],
        )
        if obligatorios_pendientes.exists():
            raise ValidationError(
                f"No se puede cerrar la auditoría: {obj_aud.codigo_snapshot} tiene criterios obligatorios pendientes."
            )

    estado_anterior = auditoria.estado
    auditoria.estado = Auditoria.Estado.FINALIZADA
    auditoria.save(update_fields=["estado", "actualizado_en"])

    historial.registrar_historial(
        usuario,
        historial.CIERRE,
        "Auditoria",
        auditoria.pk,
        {
            "codigo": auditoria.codigo,
            "desde": estado_anterior,
            "hacia": auditoria.estado,
        },
    )
    return auditoria


@transaction.atomic
def cambiar_estado_auditoria(
    auditoria: Auditoria,
    nuevo_estado: str,
    usuario,
    motivo: str = "",
) -> Auditoria:
    """Ejecuta una transición válida de estado con validación de precondiciones y registro."""
    auditoria = Auditoria.objects.select_for_update().get(pk=auditoria.pk)
    permitidas = {dest: req_motivo for dest, _, req_motivo in TRANSICIONES.get(auditoria.estado, [])}
    if nuevo_estado not in permitidas:
        raise ValidationError(
            f"Transición de estado no permitida: {auditoria.get_estado_display()} → {nuevo_estado}."
        )

    motivo_limpio = (motivo or "").strip()
    if permitidas[nuevo_estado] and not motivo_limpio:
        raise ValidationError("Debe registrar un motivo para realizar este cambio de estado.")

    if nuevo_estado == Auditoria.Estado.FINALIZADA:
        return cerrar_auditoria(auditoria, usuario)

    if (
        auditoria.estado == Auditoria.Estado.PLANIFICACION
        and nuevo_estado == Auditoria.Estado.EJECUCION
    ):
        if not auditoria.objetivos_seleccionados.filter(
            estado=ObjetivoAuditoria.Estado.ACTIVO
        ).exists():
            raise ValidationError(
                "Debe seleccionar al menos un objetivo COBIT antes de iniciar la ejecución."
            )

    estado_anterior = auditoria.estado
    auditoria.estado = nuevo_estado
    campos = ["estado", "actualizado_en"]
    if nuevo_estado == Auditoria.Estado.CANCELADA:
        auditoria.motivo_cancelacion = motivo_limpio
        campos.append("motivo_cancelacion")
    auditoria.save(update_fields=campos)

    accion = (
        historial.CANCELACION
        if nuevo_estado == Auditoria.Estado.CANCELADA
        else historial.CAMBIO_ESTADO
    )
    detalle = {
        "codigo": auditoria.codigo,
        "desde": estado_anterior,
        "hacia": nuevo_estado,
    }
    if motivo_limpio:
        detalle["motivo"] = motivo_limpio
    historial.registrar_historial(usuario, accion, "Auditoria", auditoria.pk, detalle)
    return auditoria


@transaction.atomic
def seleccionar_objetivo(
    auditoria: Auditoria,
    objetivo: ObjetivoCOBIT,
    usuario,
    motivo: str = "",
) -> ObjetivoAuditoria:
    """Selecciona un objetivo COBIT creando su snapshot histórico y evitando duplicados."""
    auditoria = Auditoria.objects.select_for_update().get(pk=auditoria.pk)
    if not auditoria.es_editable:
        raise ValidationError("No se pueden modificar objetivos de una auditoría cerrada o cancelada.")
    if not objetivo.activo:
        raise ValidationError("No se puede seleccionar un objetivo COBIT inactivo.")

    motivo_limpio = (motivo or "").strip()
    en_ejecucion = auditoria.estado in {Auditoria.Estado.EJECUCION, Auditoria.Estado.REVISION}
    if en_ejecucion and not motivo_limpio:
        raise ValidationError(
            "Los cambios de selección durante ejecución o revisión requieren registrar un motivo."
        )

    existente = ObjetivoAuditoria.objects.filter(auditoria=auditoria, objetivo=objetivo).first()
    if existente is not None:
        if existente.estado == ObjetivoAuditoria.Estado.ACTIVO:
            raise ValidationError(f"El objetivo {objetivo.codigo} ya está seleccionado en esta auditoría.")
        existente.estado = ObjetivoAuditoria.Estado.ACTIVO
        existente.save(update_fields=["estado", "actualizado_en"])
        detalle = {
            "codigo_auditoria": auditoria.codigo,
            "objetivo": existente.codigo_snapshot,
            "reactivado": True,
        }
        if motivo_limpio:
            detalle["motivo"] = motivo_limpio
        historial.registrar_historial(
            usuario, historial.SELECCION_OBJETIVO, "ObjetivoAuditoria", existente.pk, detalle
        )
        return existente

    seleccion = ObjetivoAuditoria(
        auditoria=auditoria,
        objetivo=objetivo,
        codigo_snapshot=objetivo.codigo,
        nombre_snapshot=objetivo.nombre,
        descripcion_snapshot=objetivo.descripcion,
        estado=ObjetivoAuditoria.Estado.ACTIVO,
    )
    seleccion.full_clean()
    seleccion.save()

    from apps.evaluaciones.services import inicializar_evaluacion_objetivo

    inicializar_evaluacion_objetivo(seleccion)

    detalle = {
        "codigo_auditoria": auditoria.codigo,
        "objetivo": seleccion.codigo_snapshot,
    }
    if motivo_limpio:
        detalle["motivo"] = motivo_limpio
    historial.registrar_historial(
        usuario, historial.SELECCION_OBJETIVO, "ObjetivoAuditoria", seleccion.pk, detalle
    )
    return seleccion


@transaction.atomic
def quitar_objetivo(
    auditoria: Auditoria,
    objetivo_auditoria: ObjetivoAuditoria,
    usuario,
    motivo: str = "",
) -> str:
    """Retira un objetivo en planificación o lo excluye con motivo en ejecución sin destruir datos."""
    auditoria = Auditoria.objects.select_for_update().get(pk=auditoria.pk)
    if not auditoria.es_editable:
        raise ValidationError("No se pueden modificar objetivos de una auditoría cerrada o cancelada.")
    if objetivo_auditoria.auditoria_id != auditoria.pk:
        raise ValidationError("El objetivo no pertenece a la auditoría indicada.")

    codigo_obj = objetivo_auditoria.codigo_snapshot
    if auditoria.estado == Auditoria.Estado.PLANIFICACION:
        from apps.evaluaciones.models import CriterioAuditoria, Evaluacion, Respuesta

        evaluacion = Evaluacion.objects.filter(objetivo_auditoria=objetivo_auditoria).first()
        if evaluacion is not None:
            tiene_respuestas = evaluacion.respuestas.exclude(
                estado=Respuesta.Estado.PENDIENTE
            ).exists()
            tiene_evidencias = evaluacion.evidencias.exists()
            if tiene_respuestas or tiene_evidencias:
                raise ValidationError(
                    "No se puede retirar el objetivo porque ya tiene respuestas o evidencias registradas."
                )
            evaluacion.respuestas.all().delete()
            evaluacion.delete()
        CriterioAuditoria.objects.filter(objetivo_auditoria=objetivo_auditoria).delete()

        pk_obj = objetivo_auditoria.pk
        objetivo_auditoria.delete()
        historial.registrar_historial(
            usuario,
            historial.EXCLUSION_OBJETIVO,
            "ObjetivoAuditoria",
            pk_obj,
            {
                "codigo_auditoria": auditoria.codigo,
                "objetivo": codigo_obj,
                "modo": "retirado_en_planificacion",
            },
        )
        return "retirado"

    motivo_limpio = (motivo or "").strip()
    if not motivo_limpio:
        raise ValidationError(
            "Para excluir un objetivo durante ejecución o revisión debe registrar un motivo."
        )
    if objetivo_auditoria.estado != ObjetivoAuditoria.Estado.ACTIVO:
        raise ValidationError("El objetivo ya se encuentra excluido.")

    otros_activos = (
        auditoria.objetivos_seleccionados.filter(estado=ObjetivoAuditoria.Estado.ACTIVO)
        .exclude(pk=objetivo_auditoria.pk)
        .exists()
    )
    if not otros_activos:
        raise ValidationError(
            "La auditoría en ejecución o revisión debe mantener al menos un objetivo activo."
        )

    objetivo_auditoria.estado = ObjetivoAuditoria.Estado.EXCLUIDO
    objetivo_auditoria.save(update_fields=["estado", "actualizado_en"])
    historial.registrar_historial(
        usuario,
        historial.EXCLUSION_OBJETIVO,
        "ObjetivoAuditoria",
        objetivo_auditoria.pk,
        {
            "codigo_auditoria": auditoria.codigo,
            "objetivo": codigo_obj,
            "modo": "excluido_en_ejecucion",
            "motivo": motivo_limpio,
        },
    )
    return "excluido"
