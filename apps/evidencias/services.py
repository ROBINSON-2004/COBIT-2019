"""Servicios seguros de carga, validación, hash SHA-256 y vinculación de evidencias privadas."""

from __future__ import annotations

import hashlib
import io
import os
import re
import zipfile

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from PIL import Image, UnidentifiedImageError

from apps.historial import services as historial

from .models import Evidencia

EXTENSIONES_PERMITIDAS = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".txt": "text/plain",
    ".csv": "text/csv",
}

ESTRUCTURA_OFFICE = {
    ".docx": "word/document.xml",
    ".xlsx": "xl/workbook.xml",
    ".pptx": "ppt/presentation.xml",
}

PATRON_HTML_ACTIVO = re.compile(rb"<\s*(script|html|svg|iframe|object|embed)\b", re.IGNORECASE)


def _validar_nombre_archivo(nombre_raw: str) -> tuple[str, str]:
    if not nombre_raw or not nombre_raw.strip():
        raise ValidationError("El archivo debe tener un nombre válido.")
    if ".." in nombre_raw or "/" in nombre_raw or "\\" in nombre_raw or "\x00" in nombre_raw:
        raise ValidationError("El nombre del archivo contiene caracteres o rutas no permitidas.")
    nombre_seguro = os.path.basename(nombre_raw.strip())
    if not nombre_seguro or nombre_seguro.startswith("."):
        raise ValidationError("El nombre del archivo no es válido.")
    ext = os.path.splitext(nombre_seguro)[1].lower()
    if ext not in EXTENSIONES_PERMITIDAS:
        permitidas = ", ".join(sorted(EXTENSIONES_PERMITIDAS.keys()))
        raise ValidationError(
            f"Tipo de archivo no permitido ('{ext or 'sin extensión'}'). Formatos aceptados: {permitidas}."
        )
    return nombre_seguro, ext


def validar_archivo_evidencia(archivo) -> tuple[str, str, int, str]:
    """Valida nombre, tamaño, extensión y contenido real del archivo; devuelve metadatos y SHA-256."""
    if archivo is None:
        raise ValidationError("Debe adjuntar un archivo de evidencia.")

    nombre_seguro, ext = _validar_nombre_archivo(getattr(archivo, "name", ""))

    limite_bytes = settings.AUDITPRO_MAX_EVIDENCE_SIZE_MB * 1024 * 1024
    if archivo.size <= 0:
        raise ValidationError("El archivo de evidencia está vacío.")
    if archivo.size > limite_bytes:
        raise ValidationError(
            f"El archivo supera el límite máximo permitido de {settings.AUDITPRO_MAX_EVIDENCE_SIZE_MB} MiB."
        )

    archivo.seek(0)
    contenido = archivo.read()
    archivo.seek(0)

    if len(contenido) != archivo.size:
        raise ValidationError("No se pudo verificar el tamaño real del archivo.")

    # Verificación del contenido real según extensión declarada
    if ext == ".pdf":
        if not contenido.startswith(b"%PDF-"):
            raise ValidationError("El contenido del archivo no corresponde a un documento PDF válido.")
    elif ext in {".png", ".jpg", ".jpeg"}:
        esperado = "PNG" if ext == ".png" else "JPEG"
        try:
            with Image.open(io.BytesIO(contenido)) as img:
                formato = img.format
                img.verify()
        except (UnidentifiedImageError, OSError, SyntaxError) as exc:
            raise ValidationError("El archivo no es una imagen válida.") from exc
        if formato != esperado:
            raise ValidationError("El contenido real de la imagen no coincide con su extensión.")
    elif ext in ESTRUCTURA_OFFICE:
        requerido = ESTRUCTURA_OFFICE[ext]
        try:
            with zipfile.ZipFile(io.BytesIO(contenido)) as zf:
                nombres = set(zf.namelist())
        except zipfile.BadZipFile as exc:
            raise ValidationError(f"El archivo {ext} no es un documento de oficina válido.") from exc
        if requerido not in nombres:
            raise ValidationError(f"El contenido real no corresponde a un archivo {ext} válido.")
    elif ext in {".txt", ".csv"}:
        if b"\x00" in contenido:
            raise ValidationError("El archivo de texto contiene datos binarios no permitidos.")
        try:
            contenido.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValidationError("El archivo de texto/CSV debe estar codificado en UTF-8.") from exc
        if PATRON_HTML_ACTIVO.search(contenido):
            raise ValidationError("Se rechaza contenido HTML o scripts activos en archivos de texto.")

    digest = hashlib.sha256(contenido).hexdigest()
    return nombre_seguro, EXTENSIONES_PERMITIDAS[ext], len(contenido), digest


def _validar_evaluaciones_misma_auditoria(auditoria, evaluaciones) -> list:
    lista = list(evaluaciones or [])
    for ev in lista:
        if ev.objetivo_auditoria.auditoria_id != auditoria.pk:
            raise ValidationError(
                "No se puede vincular una evidencia con evaluaciones de otra auditoría."
            )
    return lista


@transaction.atomic
def adjuntar_evidencia(
    auditoria,
    *,
    nombre: str,
    descripcion: str,
    fecha_evidencia,
    archivo,
    evaluaciones=None,
    usuario=None,
) -> Evidencia:
    """Valida archivo, relaciones anti-cruce y guarda la evidencia en almacenamiento privado."""
    if not auditoria.es_editable:
        raise ValidationError("No se pueden adjuntar evidencias a una auditoría finalizada o cancelada.")

    nombre_limpio = " ".join((nombre or "").split())
    desc_limpia = (descripcion or "").strip()
    if not nombre_limpio:
        raise ValidationError("El nombre de la evidencia es obligatorio.")
    if not desc_limpia:
        raise ValidationError("La descripción de la evidencia es obligatoria.")
    if not fecha_evidencia:
        raise ValidationError("La fecha de la evidencia es obligatoria.")

    evaluaciones_ok = _validar_evaluaciones_misma_auditoria(auditoria, evaluaciones)
    nombre_original, tipo_mime, tamano, sha256 = validar_archivo_evidencia(archivo)

    evidencia = Evidencia(
        auditoria=auditoria,
        nombre=nombre_limpio,
        nombre_original=nombre_original,
        descripcion=desc_limpia,
        archivo=archivo,
        tipo_mime=tipo_mime,
        tamano=tamano,
        sha256=sha256,
        fecha_evidencia=fecha_evidencia,
    )
    evidencia.full_clean()
    evidencia.save()
    if evaluaciones_ok:
        evidencia.evaluaciones.set(evaluaciones_ok)

    historial.registrar_historial(
        usuario,
        historial.ADJUNTO_EVIDENCIA,
        "Evidencia",
        evidencia.pk,
        {
            "codigo_auditoria": auditoria.codigo,
            "nombre": evidencia.nombre,
            "tipo_mime": tipo_mime,
            "tamano": tamano,
            "sha256": sha256,
            "evaluaciones_ids": [e.pk for e in evaluaciones_ok],
        },
    )
    return evidencia


@transaction.atomic
def actualizar_vinculos_evidencia(evidencia: Evidencia, evaluaciones, usuario=None) -> Evidencia:
    """Actualiza las evaluaciones vinculadas a una evidencia impidiendo vínculos entre auditorías."""
    if not evidencia.auditoria.es_editable:
        raise ValidationError("No se pueden modificar evidencias de una auditoría cerrada o cancelada.")
    evaluaciones_ok = _validar_evaluaciones_misma_auditoria(evidencia.auditoria, evaluaciones)
    evidencia.evaluaciones.set(evaluaciones_ok)
    historial.registrar_historial(
        usuario,
        historial.EDICION,
        "Evidencia",
        evidencia.pk,
        {
            "codigo_auditoria": evidencia.auditoria.codigo,
            "evaluaciones_ids": [e.pk for e in evaluaciones_ok],
        },
    )
    return evidencia
