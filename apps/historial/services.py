"""Servicio de registro de historial sin secretos ni archivos completos."""

from .models import Historial

LOGIN = "LOGIN"
LOGIN_FALLIDO = "LOGIN_FALLIDO"
LOGOUT = "LOGOUT"
CAMBIO_PASSWORD = "CAMBIO_PASSWORD"
RECUPERACION_PASSWORD = "RECUPERACION_PASSWORD"
CREACION = "CREACION"
EDICION = "EDICION"
DESACTIVACION = "DESACTIVACION"
REACTIVACION = "REACTIVACION"
SIEMBRA = "SIEMBRA"
IMPORTACION = "IMPORTACION"
CAMBIO_ESTADO = "CAMBIO_ESTADO"
CIERRE = "CIERRE"
CANCELACION = "CANCELACION"
SELECCION_OBJETIVO = "SELECCION_OBJETIVO"
EXCLUSION_OBJETIVO = "EXCLUSION_OBJETIVO"
EVALUACION_RESPUESTA = "EVALUACION_RESPUESTA"
EVALUACION_FINALIZADA = "EVALUACION_FINALIZADA"
EVALUACION_REABIERTA = "EVALUACION_REABIERTA"
ADJUNTO_EVIDENCIA = "ADJUNTO_EVIDENCIA"
DESCARGA_EVIDENCIA = "DESCARGA_EVIDENCIA"

_CLAVES_SENSIBLES = ("password", "clave", "secret", "token", "contrasena", "contraseña", "key")
_MAX_VALOR = 500


def _depurar(valor):
    if isinstance(valor, dict):
        return {
            str(k): ("***" if any(s in str(k).lower() for s in _CLAVES_SENSIBLES) else _depurar(v))
            for k, v in valor.items()
        }
    if isinstance(valor, (list, tuple)):
        return [_depurar(v) for v in valor]
    if isinstance(valor, (int, float, bool)) or valor is None:
        return valor
    texto = str(valor)
    return texto if len(texto) <= _MAX_VALOR else texto[:_MAX_VALOR] + "…"


def registrar_historial(usuario, accion, entidad, identificador="", detalle=None):
    """Crea un registro de historial con detalle depurado."""
    if usuario is not None and not getattr(usuario, "pk", None):
        usuario = None
    return Historial.objects.create(
        usuario=usuario,
        accion=accion,
        entidad=entidad,
        identificador=str(identificador or ""),
        detalle=_depurar(detalle or {}),
    )
