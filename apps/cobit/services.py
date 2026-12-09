"""Servicios de dominio del catálogo COBIT 2019: siembra idempotente, importación y criterios."""

from __future__ import annotations

import csv
import io
import json
from datetime import date

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count

from apps.historial import services as historial

from .estructura import (
    CONTEO_POR_DOMINIO,
    DOMINIOS,
    FUENTE_ESTRUCTURA,
    TEXTO_PENDIENTE,
    TOTAL_OBJETIVOS,
    codigos_objetivos,
)
from .models import Criterio, DominioCOBIT, ObjetivoCOBIT, PracticaCOBIT

CODIGOS_VALIDOS = frozenset(codigos_objetivos())
MAX_IMPORT_BYTES = 5 * 1024 * 1024  # 5 MiB


def verificar_integridad_catalogo() -> dict:
    """Comprueba que existan los 5 dominios, 40 objetivos únicos y conteos 5/14/11/6/4."""
    dominios = list(DominioCOBIT.objects.all())
    if len(dominios) != len(DOMINIOS):
        raise ValidationError(
            f"Se esperaban {len(DOMINIOS)} dominios COBIT y existen {len(dominios)}."
        )

    codigos_dom = {d.codigo for d in dominios}
    if codigos_dom != set(CONTEO_POR_DOMINIO.keys()):
        raise ValidationError("Los códigos de dominio no coinciden con EDM, APO, BAI, DSS y MEA.")

    objetivos = list(ObjetivoCOBIT.objects.values_list("codigo", flat=True))
    if len(objetivos) != TOTAL_OBJETIVOS or set(objetivos) != CODIGOS_VALIDOS:
        raise ValidationError(
            f"El catálogo debe contener exactamente los {TOTAL_OBJETIVOS} objetivos estructurales COBIT 2019."
        )

    conteos = dict(
        DominioCOBIT.objects.annotate(total=Count("objetivos")).values_list("codigo", "total")
    )
    for codigo_dom, esperado in CONTEO_POR_DOMINIO.items():
        actual = conteos.get(codigo_dom, 0)
        if actual != esperado:
            raise ValidationError(
                f"El dominio {codigo_dom} tiene {actual} objetivos; se esperaban {esperado}."
            )

    return {
        "dominios": len(dominios),
        "objetivos": len(objetivos),
        "conteos": conteos,
        "pendientes": ObjetivoCOBIT.objects.filter(pendiente_autorizacion=True).count(),
    }


@transaction.atomic
def sembrar_estructura_cobit(usuario=None) -> dict:
    """Crea de forma idempotente los 5 dominios y 40 objetivos estructurales sin pisar contenido autorizado."""
    dominios_creados = 0
    objetivos_creados = 0

    for codigo_dom, nombre_dom, cantidad in DOMINIOS:
        dominio, creado = DominioCOBIT.objects.get_or_create(
            codigo=codigo_dom,
            defaults={
                "nombre": nombre_dom,
                "descripcion": TEXTO_PENDIENTE,
                "fuente": FUENTE_ESTRUCTURA,
            },
        )
        if creado:
            dominios_creados += 1

        for idx in range(1, cantidad + 1):
            codigo_obj = f"{codigo_dom}{idx:02d}"
            _, obj_creado = ObjetivoCOBIT.objects.get_or_create(
                codigo=codigo_obj,
                defaults={
                    "dominio": dominio,
                    "nombre": f"{codigo_obj} — {TEXTO_PENDIENTE}",
                    "descripcion": TEXTO_PENDIENTE,
                    "fuente": FUENTE_ESTRUCTURA,
                    "version": "",
                    "pendiente_autorizacion": True,
                    "activo": True,
                },
            )
            if obj_creado:
                objetivos_creados += 1

    resumen = verificar_integridad_catalogo()
    resumen["dominios_creados"] = dominios_creados
    resumen["objetivos_creados"] = objetivos_creados

    if dominios_creados or objetivos_creados:
        historial.registrar_historial(
            usuario,
            historial.SIEMBRA,
            "CatalogoCOBIT",
            "estructura",
            {
                "dominios_creados": dominios_creados,
                "objetivos_creados": objetivos_creados,
                "total_objetivos": resumen["objetivos"],
            },
        )

    return resumen


def _validar_metadatos(fuente: str, version: str, fecha_valor) -> tuple[str, str, date]:
    fuente_limpia = (fuente or "").strip()
    version_limpia = (version or "").strip()
    if not fuente_limpia:
        raise ValidationError("Debe especificar la fuente autorizada del contenido.")
    if not version_limpia:
        raise ValidationError("Debe especificar la versión del contenido autorizado.")
    if isinstance(fecha_valor, date):
        fecha_ok = fecha_valor
    else:
        texto_fecha = (str(fecha_valor or "")).strip()
        if not texto_fecha:
            raise ValidationError("Debe especificar la fecha de la fuente (AAAA-MM-DD).")
        try:
            fecha_ok = date.fromisoformat(texto_fecha)
        except ValueError as exc:
            raise ValidationError("La fecha de la fuente debe tener formato AAAA-MM-DD.") from exc
    return fuente_limpia, version_limpia, fecha_ok


def _decodificar_texto(contenido: bytes) -> str:
    if not contenido:
        raise ValidationError("El archivo de importación está vacío.")
    if len(contenido) > MAX_IMPORT_BYTES:
        raise ValidationError("El archivo supera el tamaño máximo permitido de 5 MiB.")
    try:
        return contenido.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValidationError("El archivo debe estar codificado en UTF-8.") from exc


def _aplicar_objetivos(filas_objetivos: list[dict], fuente: str, version: str, fecha_fuente: date) -> int:
    vistos: set[str] = set()
    existentes = {obj.codigo: obj for obj in ObjetivoCOBIT.objects.select_for_update()}
    if len(existentes) != TOTAL_OBJETIVOS:
        raise ValidationError(
            "Debe inicializar primero la estructura base COBIT (comando seed_cobit) antes de importar."
        )

    actualizados = 0
    for idx, item in enumerate(filas_objetivos, start=1):
        if not isinstance(item, dict):
            raise ValidationError(f"Objetivo #{idx}: se esperaba un objeto con codigo, nombre y descripcion.")
        codigo = str(item.get("codigo", "")).strip().upper()
        nombre = str(item.get("nombre", "")).strip()
        descripcion = str(item.get("descripcion", "")).strip()
        if codigo not in CODIGOS_VALIDOS:
            raise ValidationError(
                f"Objetivo #{idx}: el código '{codigo}' no pertenece a los 40 objetivos COBIT 2019."
            )
        if codigo in vistos:
            raise ValidationError(f"Objetivo #{idx}: el código '{codigo}' está duplicado en el archivo.")
        if not nombre:
            raise ValidationError(f"Objetivo {codigo}: el nombre es obligatorio.")
        if not descripcion:
            raise ValidationError(f"Objetivo {codigo}: la descripción es obligatoria.")
        vistos.add(codigo)

        obj = existentes[codigo]
        obj.nombre = nombre
        obj.descripcion = descripcion
        obj.fuente = fuente
        obj.version = version
        obj.fecha_fuente = fecha_fuente
        obj.pendiente_autorizacion = False
        obj.full_clean()
        obj.save()
        actualizados += 1

    return actualizados


def _aplicar_practicas(filas_practicas: list[dict], fuente: str, version: str, fecha_fuente: date) -> tuple[int, int]:
    vistos: set[tuple[str, str]] = set()
    objetivos = {obj.codigo: obj for obj in ObjetivoCOBIT.objects.all()}
    if len(objetivos) != TOTAL_OBJETIVOS:
        raise ValidationError(
            "Debe inicializar primero la estructura base COBIT (comando seed_cobit) antes de importar."
        )

    creadas = 0
    actualizadas = 0
    for idx, item in enumerate(filas_practicas, start=1):
        if not isinstance(item, dict):
            raise ValidationError(
                f"Práctica #{idx}: se esperaba un objeto con objetivo_codigo, codigo, nombre y descripcion."
            )
        obj_codigo = str(item.get("objetivo_codigo", "")).strip().upper()
        codigo = str(item.get("codigo", "")).strip().upper()
        nombre = str(item.get("nombre", "")).strip()
        descripcion = str(item.get("descripcion", "")).strip()
        if obj_codigo not in CODIGOS_VALIDOS:
            raise ValidationError(
                f"Práctica #{idx}: el objetivo '{obj_codigo}' no pertenece al catálogo COBIT 2019."
            )
        if not codigo or len(codigo) > 8:
            raise ValidationError(
                f"Práctica #{idx} ({obj_codigo}): código de práctica obligatorio (máx. 8 caracteres)."
            )
        if not codigo.startswith(obj_codigo):
            raise ValidationError(
                f"Práctica #{idx}: el código '{codigo}' debe corresponder al objetivo '{obj_codigo}'."
            )
        clave = (obj_codigo, codigo)
        if clave in vistos:
            raise ValidationError(
                f"Práctica #{idx}: la práctica '{codigo}' está duplicada para '{obj_codigo}'."
            )
        if not nombre:
            raise ValidationError(f"Práctica {codigo}: el nombre es obligatorio.")
        vistos.add(clave)

        objetivo = objetivos[obj_codigo]
        practica, creada = PracticaCOBIT.objects.get_or_create(
            objetivo=objetivo,
            codigo=codigo,
            defaults={
                "nombre": nombre,
                "descripcion": descripcion,
                "fuente": fuente,
                "version": version,
                "fecha_fuente": fecha_fuente,
            },
        )
        if not creada:
            practica.nombre = nombre
            practica.descripcion = descripcion
            practica.fuente = fuente
            practica.version = version
            practica.fecha_fuente = fecha_fuente
            practica.full_clean()
            practica.save()
            actualizadas += 1
        else:
            practica.full_clean()
            creadas += 1

    return creadas, actualizadas


@transaction.atomic
def importar_catalogo_json(
    contenido: bytes,
    *,
    usuario=None,
    fuente: str = "",
    version: str = "",
    fecha_valor=None,
) -> dict:
    """Importa objetivos y/o prácticas autorizadas desde JSON validado de forma atómica."""
    texto = _decodificar_texto(contenido)
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"El archivo JSON no es válido: {exc.msg}.") from exc

    if not isinstance(datos, dict):
        raise ValidationError("El archivo JSON debe contener un objeto raíz.")

    fuente_ok, version_ok, fecha_ok = _validar_metadatos(
        fuente or datos.get("fuente", ""),
        version or datos.get("version", ""),
        fecha_valor if fecha_valor else datos.get("fecha", ""),
    )

    objetivos = datos.get("objetivos", [])
    practicas = datos.get("practicas", [])
    if not isinstance(objetivos, list) or not isinstance(practicas, list):
        raise ValidationError("Las claves 'objetivos' y 'practicas' deben ser listas.")
    if not objetivos and not practicas:
        raise ValidationError("El archivo JSON no contiene objetivos ni prácticas para importar.")

    obj_actualizados = _aplicar_objetivos(objetivos, fuente_ok, version_ok, fecha_ok) if objetivos else 0
    prac_creadas, prac_actualizadas = (
        _aplicar_practicas(practicas, fuente_ok, version_ok, fecha_ok) if practicas else (0, 0)
    )

    resumen = {
        "formato": "JSON",
        "fuente": fuente_ok,
        "version": version_ok,
        "fecha": fecha_ok.isoformat(),
        "objetivos_actualizados": obj_actualizados,
        "practicas_creadas": prac_creadas,
        "practicas_actualizadas": prac_actualizadas,
    }
    historial.registrar_historial(usuario, historial.IMPORTACION, "CatalogoCOBIT", "json", resumen)
    return resumen


@transaction.atomic
def importar_catalogo_csv(
    contenido: bytes,
    *,
    tipo: str,
    fuente: str,
    version: str,
    fecha_valor,
    usuario=None,
) -> dict:
    """Importa objetivos o prácticas autorizadas desde CSV validado de forma atómica."""
    if tipo not in {"objetivos", "practicas"}:
        raise ValidationError("El tipo de importación CSV debe ser 'objetivos' o 'practicas'.")

    fuente_ok, version_ok, fecha_ok = _validar_metadatos(fuente, version, fecha_valor)
    texto = _decodificar_texto(contenido)
    lector = csv.DictReader(io.StringIO(texto))
    if not lector.fieldnames:
        raise ValidationError("El archivo CSV no contiene encabezados.")

    columnas = {c.strip() for c in lector.fieldnames if c}
    requeridas = (
        {"codigo", "nombre", "descripcion"}
        if tipo == "objetivos"
        else {"objetivo_codigo", "codigo", "nombre", "descripcion"}
    )
    faltantes = requeridas - columnas
    if faltantes:
        raise ValidationError(
            "Faltan columnas obligatorias en el CSV: " + ", ".join(sorted(faltantes)) + "."
        )

    filas = [
        {(k.strip() if k else ""): (v or "") for k, v in fila.items()}
        for fila in lector
        if any((v or "").strip() for v in fila.values())
    ]
    if not filas:
        raise ValidationError("El archivo CSV no contiene registros para importar.")

    if tipo == "objetivos":
        obj_actualizados = _aplicar_objetivos(filas, fuente_ok, version_ok, fecha_ok)
        prac_creadas, prac_actualizadas = 0, 0
    else:
        obj_actualizados = 0
        prac_creadas, prac_actualizadas = _aplicar_practicas(filas, fuente_ok, version_ok, fecha_ok)

    resumen = {
        "formato": f"CSV ({tipo})",
        "fuente": fuente_ok,
        "version": version_ok,
        "fecha": fecha_ok.isoformat(),
        "objetivos_actualizados": obj_actualizados,
        "practicas_creadas": prac_creadas,
        "practicas_actualizadas": prac_actualizadas,
    }
    historial.registrar_historial(usuario, historial.IMPORTACION, "CatalogoCOBIT", f"csv-{tipo}", resumen)
    return resumen


@transaction.atomic
def guardar_criterio(criterio: Criterio, *, usuario, creando: bool, campos_cambiados=None) -> Criterio:
    """Valida y guarda un criterio de evaluación registrando historial."""
    criterio.full_clean()
    criterio.save()
    historial.registrar_historial(
        usuario,
        historial.CREACION if creando else historial.EDICION,
        "Criterio",
        criterio.pk,
        {
            "objetivo": criterio.objetivo.codigo,
            "origen": criterio.origen,
            **({"campos": sorted(campos_cambiados)} if campos_cambiados else {}),
        },
    )
    return criterio


@transaction.atomic
def cambiar_estado_criterio(criterio: Criterio, activo: bool, usuario) -> bool:
    """Desactiva o reactiva un criterio sin eliminarlo."""
    if criterio.activo == activo:
        return False
    criterio.activo = activo
    criterio.save(update_fields=["activo", "actualizado_en"])
    historial.registrar_historial(
        usuario,
        historial.REACTIVACION if activo else historial.DESACTIVACION,
        "Criterio",
        criterio.pk,
        {"objetivo": criterio.objetivo.codigo},
    )
    return True
