# Registro de decisiones arquitectónicas (ADR) — AUDITPRO

## ADR-001: Proyecto Django en raíz del workspace
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Ubicar `manage.py`, `config/`, `apps/`, `Dockerfile` y `compose.yaml` directamente en la raíz del workspace (`COBIT2019/`), preservando `AUDITPRO_ESPECIFICACION_MAESTRA.md`.
- **Justificación:** Permite ejecutar directamente los comandos estándar `docker compose ...` y mantiene la estructura solicitada en la sección 3 de la especificación sin anidamiento innecesario.

## ADR-002: Modelo de usuario personalizado desde la primera migración
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Definir `apps.usuarios.models.Usuario(AbstractUser)` y configurar `AUTH_USER_MODEL = "usuarios.Usuario"` antes de ejecutar la primera migración de Django.
- **Justificación:** Requisito explícito de la especificación (secciones 3 y 7) para sostener el modelo de auditor operativo único sin migraciones destructivas posteriores.

## ADR-003: Separación de configuración por entorno y validación fail-fast
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Dividir la configuración en `config/settings/base.py`, `dev.py` y `prod.py`. Validar de forma estricta (`ImproperlyConfigured`) variables críticas (`DJANGO_SECRET_KEY`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`) y exigir `ALLOWED_HOSTS` no vacío en `prod.py`.
- **Justificación:** Cumple RNF-01, RNF-07 y el contrato de entorno reproducible de la sección 3.

## ADR-004: Almacenamiento privado separado sin URL MEDIA pública
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Configurar `PRIVATE_STORAGE_ROOT = /var/lib/auditpro/private` respaldado por el volumen Docker dedicado `private_storage`, sin configurar ni exponer una ruta pública `MEDIA_URL` en `config/urls.py`.
- **Justificación:** Protege evidencias, informes PDF y firmas frente a accesos directos no autorizados (RNF-01 y RNF-10).

## ADR-005: Contenedor web sin privilegios y base de datos no expuesta al host
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Ejecutar el servicio `web` con usuario no root (`auditpro`, UID/GID `1000`), publicar únicamente `127.0.0.1:8000` y mantener PostgreSQL 16 (`db`) accesible solo dentro de la red interna de Docker Compose con healthcheck `pg_isready`.
- **Justificación:** Reduce superficie de exposición en el host Windows 11 y asegura arranque ordenado.

## ADR-006: Gestión y fijación de dependencias Python
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Instalar versiones compatibles y actualizadas dentro de las ramas aprobadas (`Django 5.2 LTS`, `psycopg[binary] 3.x`, `Pillow`, `ReportLab`) y fijar las versiones exactas verificadas en `requirements.txt`. Mantener `pyHanko` fuera de Fase 00 hasta las pruebas de compatibilidad de Fase 09.
- **Justificación:** Cumple la sección 3 de la especificación evitando dependencias innecesarias tempranas y asegurando reproducibilidad de builds.

## ADR-007: Endpoint de salud técnico `/health/`
- **Fecha:** 2026-12-09 (Fase 00)
- **Estado:** Aprobado
- **Decisión:** Exponer `/health/` en Fase 00 devolviendo únicamente estado binario de aplicación y conectividad básica con PostgreSQL (`{"status": "ok", "database": "ok"}`), sin versiones internas, credenciales ni datos de negocio.
- **Justificación:** Facilita el healthcheck del contenedor `web` y la verificación automatizada de Fase 00 sin filtrar información sensible (RNF-07).

## Decisiones pendientes de negocio (heredadas de Sección 15 — no bloqueantes en Fase 00)

| ID | Tema pendiente | Fase donde impacta |
| --- | --- | --- |
| PEND-01 | Canal de recuperación de cuenta (SMTP institucional vs. procedimiento administrativo documentado) | Fase 01 |
| PEND-02 | Fuente autorizada y verificada del catálogo COBIT 2019 (descripciones y prácticas oficiales) | Fase 03 |
| PEND-03 | Catálogo específico de criterios de evaluación propios | Fase 03 / 05 |
| PEND-04 | Plantilla institucional definitiva para informes PDF | Fase 08 |
| PEND-05 | Herramienta local de firma electrónica, certificados de prueba y almacén de confianza en Ecuador | Fase 09 |
| PEND-06 | Política definitiva de retención de backups | Fase 10 |
