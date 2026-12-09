"""Estructura del catálogo COBIT 2019 que exige la especificación (solo identificadores).

No contiene nombres ni descripciones oficiales de objetivos o prácticas: ese contenido
debe provenir de material autorizado y se carga con el importador.
"""

# (código, nombre del dominio según la especificación maestra §6, cantidad de objetivos)
DOMINIOS = [
    ("EDM", "Evaluar, dirigir y monitorizar", 5),
    ("APO", "Alinear, planificar y organizar", 14),
    ("BAI", "Construir, adquirir e implementar", 11),
    ("DSS", "Entregar, dar servicio y soporte", 6),
    ("MEA", "Monitorizar, evaluar y valorar", 4),
]

FUENTE_ESTRUCTURA = "Estructura de AUDITPRO (especificación maestra, sección 6)"
TEXTO_PENDIENTE = "Pendiente de fuente autorizada"
TOTAL_OBJETIVOS = sum(n for _, _, n in DOMINIOS)


def codigos_objetivos():
    """Lista ordenada de los 40 códigos esperados: EDM01–05, APO01–14, BAI01–11, DSS01–06, MEA01–04."""
    return [f"{cod}{i:02d}" for cod, _, n in DOMINIOS for i in range(1, n + 1)]


CONTEO_POR_DOMINIO = {cod: n for cod, _, n in DOMINIOS}
