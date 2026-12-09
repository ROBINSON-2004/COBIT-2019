# Plan de implementación — AUDITPRO

Versión: 1.0  
Referencia: `AUDITPRO_ESPECIFICACION_MAESTRA.md`

## 1. Estrategia general

El desarrollo de **AUDITPRO** sigue un enfoque incremental por fases (00 a 11) con puertas de calidad verificables. No se avanza a la siguiente fase sin cumplir los criterios de salida de la fase activa ni sin evidencia real de pruebas ejecutadas.

En cada fase se sigue el ciclo:
1. Plan breve y revisión de supuestos.
2. Implementación modular (modelos, servicios de dominio, formularios, vistas, templates y rutas según alcance).
3. Migraciones reproducibles y comprobación `makemigrations --check --dry-run`.
4. Pruebas unitarias y de integración con PostgreSQL real.
5. Corrección automática de fallos encontrados dentro del alcance autorizado.
6. Verificación de criterios de salida y actualización de `README.md` y `docs/PROGRESO.md`.

## 2. Hallazgos de inspección inicial (Fase 00)

- **Workspace inicial:** contiene exclusivamente `AUDITPRO_ESPECIFICACION_MAESTRA.md` (se conserva intacto).
- **Sistema operativo:** Windows 11 con PowerShell.
- **Docker:** CLI `29.6.2` y Docker Compose `v5.3.1` instalados (contexto `desktop-linux`); motor de Docker Desktop detenido al momento de la inspección inicial.
- **Git:** `2.55.0.windows.3` instalado; el directorio aún no es un repositorio Git inicializado.
- **Puerto local `127.0.0.1:8000`:** disponible.

## 3. Supuestos técnicos de Fase 00

- El proyecto Django se aloja directamente en la raíz del workspace (`manage.py`, `config/`, `apps/`, `compose.yaml`, `Dockerfile`) para ejecutar los comandos estándar `docker compose ...` sin subdirectorios adicionales.
- `AUTH_USER_MODEL = "usuarios.Usuario"` se configura y migra antes de cualquier otra migración del sistema.
- El almacenamiento privado se monta en el volumen Docker independiente `private_storage` sobre `/var/lib/auditpro/private` y nunca se expone mediante `MEDIA_URL` pública.
- El archivo `.env` local de desarrollo no se versiona (excluido en `.gitignore` y `.dockerignore`); `.env.example` documenta únicamente marcadores sin secretos reales.
- Las decisiones pendientes de negocio listadas en la sección 15 de la especificación maestra (fuente autorizada COBIT, herramienta local de firma en Ecuador, canal de recuperación, retención de backups, plantilla institucional final) no bloquean la Fase 00 y quedan registradas en `docs/decisiones.md`.

## 4. Hoja de ruta por fases

| Fase | Alcance principal | Condición de salida |
| --- | --- | --- |
| **00** | Compose, settings divididos, `usuarios.Usuario`, estructura de apps, pruebas base, README y docs iniciales | Contenedores saludables, conexión PostgreSQL, `migrate`, `check` y pruebas exitosas |
| **01** | Login/logout, cambio de contraseña, recuperación segura y perfil único de auditor | Acceso anónimo rechazado, perfil único operativo, recuperación documentada/configurada |
| **02** | CRUD de instituciones y tipos de auditoría | Validación RUC (13 dígitos), búsqueda, desactivación y protección referencial |
| **03** | Catálogo COBIT 2019 e importación validada | `seed_cobit` idempotente, 5 dominios y 40 objetivos únicos, contenido no autorizado marcado pendiente |
| **04** | Auditorías y selección de objetivos | Transiciones de estado, validación de fechas, código único, snapshots sin duplicados |
| **05** | Criterios, evaluaciones, respuestas y evidencias privadas | Fórmula ponderada y casos límite probados, descargas privadas y validación anti-cruce |
| **06** | Hallazgos y recomendaciones | Múltiples hallazgos/recomendaciones por objetivo, riesgo obligatorio, responsables, fechas e historial |
| **07** | Dashboard institucional | Indicadores reconciliados con BD, filtros y distinción entre «Sin datos» y cero |
| **08** | Informes PDF con ReportLab y versionado | PDF legible, portada, índice, snapshot JSON, SHA-256, borrador/final y versiones inmutables |
| **09** | Firma dibujada y firma electrónica verificable | Pruebas con firma válida, alterada e indeterminada; documentar bloqueos si falta certificado real |
| **10** | Seguridad, pruebas integrales, respaldo y restauración | Suite completa en verde, revisión de permisos, restauración probada en volúmenes separados y check de producción |
| **11** | Documentación final y entrega | Instalación reproducible desde cero, manual técnico, guía de usuario y registro de limitaciones |

## 5. Detalle ejecutable — Fase 00

1. Crear documentación base en `docs/`: `plan_implementacion.md`, `arquitectura.md`, `modelo_datos.md`, `decisiones.md`, `PROGRESO.md`.
2. Configurar `.gitignore`, `.dockerignore`, `.env.example`, `.env` (desarrollo local), `requirements.txt`, `Dockerfile` (usuario no root `auditpro`, Python 3.12) y `compose.yaml` (`web` en `127.0.0.1:8000`, `db` PostgreSQL 16 sin exponer puerto 5432, volúmenes `postgres_data` y `private_storage`, healthcheck `pg_isready`).
3. Crear estructura modular Django: `manage.py`, `config/settings/{base,dev,prod}.py`, `config/{urls,wsgi,asgi}.py`, las 11 apps en `apps/`, `templates/`, `static/` y `tests/`.
4. Implementar `apps.usuarios.models.Usuario(AbstractUser)` y su primera migración.
5. Implementar endpoint interno `/health/` para verificación de conectividad con PostgreSQL (sin exponer secretos) y pruebas automatizadas en `tests/test_phase00_environment.py`.
6. Validar con `docker compose config`, levantar servicios con `docker compose up -d --build`, ejecutar `migrate`, `makemigrations --check --dry-run`, `check`, `test` y revisar `docker compose logs web`.
7. Registrar resultados reales en `docs/PROGRESO.md` y actualizar `README.md`.
