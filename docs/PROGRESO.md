# Registro de progreso — AUDITPRO

## Estado global

| Fase | Nombre | Estado | Fecha |
| --- | --- | --- | --- |
| 00 | Entorno reproducible, settings, `Usuario` y estructura base | **Completada y verificada** | 2026-12-09 |
| 01 | Autenticación, recuperación segura y perfil de auditor | **Completada y verificada** | 2026-12-09 |
| 02 | Instituciones y tipos de auditoría | **Completada y verificada** | 2026-12-09 |
| 03 | Catálogo COBIT 2019 e importación | **Completada y verificada** | 2026-12-09 |
| 04 | Auditorías y selección de objetivos | **Completada y verificada** | 2026-12-09 |
| 05 | Criterios, evaluaciones, respuestas y evidencias | **Completada y verificada** | 2026-12-09 |
| 06 | Hallazgos y recomendaciones | Pendiente | — |
| 07 | Dashboard institucional | Pendiente | — |
| 08 | Informes PDF y versionado | Pendiente | — |
| 09 | Firma dibujada y firma electrónica verificable | Pendiente | — |
| 10 | Seguridad, pruebas integrales, respaldo y restauración | Pendiente | — |
| 11 | Documentación y entrega final | Pendiente | — |

---

## Fase 00 — Entorno reproducible y estructura base

### Estado
**Completada.** Todos los criterios de aceptación de la puerta de salida de Fase 00 fueron verificados con evidencia real en contenedores Linux sobre Windows 11.

### Archivos creados / modificados
- **Infraestructura y entorno:** `Dockerfile`, `compose.yaml`, `requirements.txt` (versiones exactas fijadas: `Django==5.2.20`, `psycopg[binary]==3.2.13`, `pillow==11.3.0`, `reportlab==4.5.1`, `gunicorn==23.0.0`), `.env.example`, `.env` (desarrollo local, excluido en `.gitignore` y `.dockerignore`), `.gitignore`, `.dockerignore`.
- **Proyecto Django:** `manage.py`, `config/__init__.py`, `config/urls.py` (con endpoint `/health/` y `/admin/`), `config/wsgi.py`, `config/asgi.py`, `config/settings/{__init__,base,dev,prod}.py`.
- **Aplicaciones modulares (`apps/`):**
  - `apps/usuarios/`: `apps.py`, `models.py` (`Usuario(AbstractUser)` con `actualizado_en`), `admin.py` (`UsuarioAdmin`), `forms.py`, `views.py`, `urls.py`, `tests.py`, `migrations/0001_initial.py`.
  - Esqueletos modulares con `AppConfig`, `models`, `forms`, `views`, `urls`, `admin`, `migrations`, `tests`: `auditores`, `instituciones`, `cobit`, `auditorias`, `evaluaciones`, `evidencias`, `hallazgos`, `informes`, `firmas`, `historial`.
- **Interfaz base y pruebas:** `templates/base.html`, `templates/registration/.gitkeep`, `static/css/auditpro.css`, `static/js/auditpro.js`, `static/img/.gitkeep`, `tests/__init__.py`, `tests/test_phase00_environment.py`.
- **Documentación:** `README.md`, `docs/plan_implementacion.md`, `docs/arquitectura.md`, `docs/modelo_datos.md`, `docs/decisiones.md`, `docs/PROGRESO.md`.
- **Archivos preservados intactos:** `AUDITPRO_ESPECIFICACION_MAESTRA.md`.

### Comandos ejecutados y resultados reales

| Comando | Resultado real |
| --- | --- |
| `docker --version` | `Docker version 29.6.2, build dfc4efb` (exit `0`) |
| `docker compose version` | `Docker Compose version v5.3.1` (exit `0`) |
| `docker compose config --quiet` | Válido sin errores (exit `0`) |
| `docker compose up -d --build` / `docker compose up -d --build web` | Imágenes construidas y contenedores iniciados; `cobit2019-db-1` `Healthy`, `cobit2019-web-1` `Started` (exit `0`) |
| `docker compose exec -T web id` | `uid=1000(auditpro) gid=1000(auditpro) groups=1000(auditpro)` (exit `0`) |
| `docker compose exec -T web python manage.py makemigrations usuarios` | Creada `apps/usuarios/migrations/0001_initial.py` (`+ Create model Usuario`, exit `0`) |
| `docker compose exec -T web python manage.py migrate` | 19 migraciones aplicadas (`contenttypes`, `auth`, `usuarios.0001_initial`, `admin`, `sessions` — todas `OK`, exit `0`) |
| `docker compose exec -T web python manage.py makemigrations --check --dry-run` | `No changes detected` (exit `0`) |
| `docker compose exec -T web python manage.py check` | `System check identified no issues (0 silenced).` (exit `0`) |
| `docker compose exec -T -e DJANGO_SETTINGS_MODULE=config.settings.prod -e DJANGO_ALLOWED_HOSTS=auditpro.example.invalid web python manage.py check --deploy` | `System check identified no issues (0 silenced).` (exit `0`) |
| `docker compose exec -T web python manage.py test --verbosity=2` (ejecución 1) | 11 ok, 1 fallo (`test_almacenamiento_privado_sin_media_publica`: Django 5.2 normaliza `MEDIA_URL=""` a `"/"`) |
| `docker compose exec -T web python manage.py test --verbosity=2` (ejecución 2 tras corrección) | **12 de 12 pruebas en verde (`Ran 12 tests in 0.583s — OK`, exit `0`)** sobre PostgreSQL `test_auditpro` |
| `docker compose ps` | `cobit2019-db-1` (`Up ... (healthy)`, solo `5432/tcp` interno) y `cobit2019-web-1` (`Up ... (healthy)`, `127.0.0.1:8000->8000/tcp`) |
| `Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health/` | HTTP `200`, `{"status": "ok", "database": "ok"}` |
| `docker compose logs --tail=30 web` | Servidor Django `5.2.20` activo con `config.settings.dev`, `0 issues`, respuestas `GET /health/ 200` sin errores |

### Errores encontrados y correcciones aplicadas
1. **Primer arranque de `web` antes de generar migración inicial:** `runserver` reportó `ValueError: Dependency on app with no migrations: usuarios`. Se generó `apps/usuarios/migrations/0001_initial.py`, se aplicó `migrate` y se recompiló `web` con las dependencias fijadas; ambos contenedores alcanzaron estado `healthy`.
2. **Normalización de `MEDIA_URL` en Django 5.2:** la prueba inicial verificaba `settings.MEDIA_URL == ""`, pero Django 5.2 aplica `add_script_prefix()` devolviendo `"/"`. Se corrigió la prueba para comprobar que `MEDIA_ROOT == ""`, que `PRIVATE_STORAGE_ROOT` sea distinto y escribible por el usuario no root `auditpro`, y que una petición HTTP a `/media/archivo_privado.pdf` retorne `404`.

### Riesgos y pendientes
- El workspace todavía no es un repositorio Git inicializado (`git status` indicó que no existe `.git`); si se desea control de versiones, conviene ejecutar `git init` verificando que `.env` esté ignorado por `.gitignore`.
- La cuenta inicial del auditor operativo (`createsuperuser` o provisión controlada) y las restricciones de acceso anónimo (RF-01 a RF-05, RF-12 a RF-16) corresponden a la **Fase 01**.
- Decisiones de negocio pendientes registradas en `docs/decisiones.md` (`PEND-01` a `PEND-06`); en particular, `PEND-01` (canal de recuperación de cuenta: SMTP institucional vs. procedimiento administrativo documentado) impacta la **Fase 01**.


---

## Fase 01 — Autenticación, recuperación segura y perfil de auditor

### Estado
**Completada** (2026-12-09). Requisitos cubiertos: RF-01 a RF-05, RF-12, RF-13, RF-14, RF-16 y base de RNF-01/RNF-06/RNF-07/RNF-10.

### Alcance implementado
- **Acceso anónimo restringido por defecto:** `LoginRequiredMiddleware` (Django 5.2); solo `/login/`, `/recuperar/...` y `/health/` usan `@login_not_required`.
- **Login / logout / cambio de contraseña** con vistas de Django. Logout solo por POST; error de login genérico; CSRF activo; no existe registro público.
- **Recuperación de cuenta (PEND-01):** enlace temporal por correo (`PASSWORD_RESET_TIMEOUT`=3600 s) con respuesta idéntica exista o no el correo. SMTP configurable por variables de entorno; en desarrollo el correo se imprime en consola (`docker compose logs web`).
  - *Procedimiento administrativo alternativo (si no hay SMTP):* `docker compose exec web python manage.py changepassword <usuario>`.
- **`historial.Historial`** append-only (guardado, `update` y `delete` bloqueados desde la aplicación) y servicio `registrar_historial` con depuración de secretos. Se registran login, login fallido (sin usuario ni contraseña), logout, cambio y recuperación de contraseña, creación/edición del perfil.
- **`auditores.Auditor`:** perfil único garantizado en SQL (`unico` + `UniqueConstraint`/`CheckConstraint`) y validado en formulario. Foto opcional en almacenamiento privado (nombre UUID, PNG/JPEG, contenido verificado con Pillow, límite `AUDITPRO_MAX_IMAGE_SIZE_MB`), servida solo por `/perfil/foto/` autenticada.
- **Comando `provisionar_auditor`:** crea la cuenta operativa; la contraseña se lee de `AUDITPRO_ADMIN_PASSWORD` o se pide por teclado (nunca por argumento) y se valida con los validadores de Django.

### Archivos creados/modificados
`config/settings/base.py`, `config/urls.py`, `compose.yaml`, `.env.example`; `apps/usuarios/{apps,views,urls,signals}.py`, `apps/usuarios/management/commands/provisionar_auditor.py`; `apps/historial/{models,services,admin}.py` + `migrations/0001_initial.py`; `apps/auditores/{models,storage,forms,views,urls,admin}.py` + `migrations/0001_initial.py`; `templates/{base,inicio}.html`, `templates/auditores/perfil.html`, `templates/registration/*` (login, cambio y recuperación de contraseña, correo); `static/css/auditpro.css`; `tests/test_phase01_auth.py`; `tests/test_phase00_environment.py` (ajuste).

### Comandos y resultados reales
| Comando | Resultado |
| --- | --- |
| `makemigrations historial auditores` | Creadas `auditores/0001_initial` y `historial/0001_initial` |
| `migrate` | `auditores.0001_initial... OK`, `historial.0001_initial... OK` |
| `test` (1.ª ejecución) | 40 pruebas, 2 fallos |
| `test` (tras corrección) | **`Ran 40 tests in 5.267s — OK`** (12 de Fase 00 + 28 de Fase 01) |
| `makemigrations --check --dry-run` | `No changes detected` |
| `check` / `check --deploy` (prod) | `no issues (0 silenced)` en ambos |
| `curl` anónimo a `/`, `/perfil/`, `/admin/` | `302` → `/login/` (admin → `/admin/login/`) |
| `curl` a `/login/` y `/health/` | `200` |

### Errores encontrados y corrección
Dos pruebas asumían que una ruta inexistente devolvería `302` para anónimos (`/media/...` y `/registro/`). El middleware solo actúa sobre rutas resueltas; las inexistentes devuelven `404`, lo cual es correcto y no expone nada. Se corrigieron las **expectativas de las pruebas**, no el comportamiento de la aplicación.

### Riesgos, limitaciones y pendientes
- **Sin SMTP real probado:** la entrega del correo se verificó con el backend de pruebas (`locmem`) y consola; falta configurar y probar un SMTP institucional (PEND-01 sigue abierto como decisión de negocio).
- **Sin limitación de intentos de login** (no exigida en la especificación); se recomienda evaluarla en la Fase 10.
- **Cuenta de admin técnica:** `provisionar_auditor` no concede `is_staff`/`is_superuser`; cualquier cuenta administrativa adicional requiere aprobación (regla 11).
- **Bootstrap 5:** aún no se incorpora (se usa CSS propio); queda para el rediseño de la interfaz en fases posteriores.
- **Firma dibujada (RF-15):** el campo `firma_dibujada` existe, pero el lienzo se implementa en la Fase 09 según el CU-09.
- Provisión inicial real del auditor pendiente de ejecutar por el usuario (ver README).

---

## Control de versiones (Git / GitHub)

### Estado inicial inspeccionado (2026-12-09)
- Existía un repositorio local sin commits (rama `master`, con archivos parcialmente en el índice) y **sin remoto**. Se vació el índice (`git reset`, sin tocar archivos) para organizar los commits.
- Remoto: `https://github.com/ROBINSON-2004/COBIT-2019.git`. Sin credenciales, `git ls-remote` respondió `Repository not found` y la API pública respondió `404`: el repositorio es privado o aún no existe. Ver el resultado de la publicación más abajo.
- `.env` está ignorado; la búsqueda de claves privadas y de la clave de desarrollo en los archivos a versionar no arrojó coincidencias.

### Acciones
- Rama `master` renombrada a `main` (estable); `develop` creada desde `main` (desarrollo).
- `.gitignore` ampliado: claves y certificados (`*.pem`, `*.key`, `*.p12`, `*.pfx`, `*.crt`…), bases de datos y respaldos (`*.sqlite3`, `*.sql`, `*.dump`, `*.bak`, `*.tar*`, `*.zip`), `private_storage/` y carpetas raíz de evidencias, informes y firmas (ancladas con `/` para no afectar `apps/evidencias`).
- Identidad de autor configurada solo en este repositorio: `ROBINSON-2004` con el correo `noreply` de GitHub (ID público 220284001).
- Pruebas previas al commit: `Ran 40 tests in 5.221s — OK`.

### Publicación
- **Pendiente (bloqueo de acceso):** git push -u origin develop falló con `Repository not found`. Los commits están solo en el repositorio local (main y develop). No se usó --force ni se modificó nada en el remoto.


---

## Fase 02 — Instituciones y tipos de auditoría

### Estado
**Completada** (2026-12-09). Requisitos cubiertos: RF-06, RF-07, RF-08, RF-09, RF-10 y el catálogo editable de tipos de auditoría. **RF-11 (asociar auditorías a instituciones) queda para la Fase 04**, cuando exista el modelo `Auditoria`.

### Alcance implementado
- **`instituciones.Institucion`:** tipo pública/privada, nombre, RUC único, representante legal y cargo, contacto, dirección, provincia, ciudad, logo y estado `activo`. El RUC se valida solo como formato de 13 dígitos (en formulario y con `CheckConstraint` SQL); no se afirma validación tributaria.
- **CRUD sin eliminación:** listado con búsqueda (nombre, RUC, representante, ciudad), filtros por tipo y estado, paginación de 10 y estado vacío; alta, detalle y edición; desactivación con página de confirmación (POST) y reactivación (POST). No existe ruta de borrado y el admin no permite eliminar.
- **Logo:** PNG/JPEG validado (tamaño, extensión y contenido con Pillow), nombre interno UUID, almacenamiento privado y descarga solo autenticada (`/instituciones/<id>/logo/`). Validación compartida en `config/archivos.py`, que ahora también usa el perfil del auditor.
- **`auditorias.TipoAuditoria`:** nombre único (también sin distinguir mayúsculas, a nivel de formulario y SQL), descripción y estado. Migración de datos `0002_tipos_iniciales` con los 9 tipos de la especificación, idempotente. Alta, edición, listado con filtros, y desactivación/reactivación (POST).
- **Historial:** altas, ediciones (con los campos cambiados), desactivaciones y reactivaciones. Desactivar dos veces no duplica el registro.
- Navegación: enlaces a Instituciones y Tipos de auditoría en la barra superior.

### Archivos creados/modificados
`apps/instituciones/{models,forms,services,views,urls,admin}.py` + `migrations/0001_initial.py`; `apps/auditorias/{models,forms,views,urls,admin}.py` + `migrations/0001_initial.py`, `0002_tipos_iniciales.py`; `config/archivos.py`, `config/urls.py`; `apps/auditores/forms.py` (usa la validación compartida); `apps/historial/services.py` (acciones nuevas); `templates/instituciones/*`, `templates/auditorias/*`, `templates/partials/paginacion.html`, `templates/base.html`; `static/css/auditpro.css`; `tests/test_phase02_catalogos.py`.

### Comandos y resultados reales
| Comando | Resultado |
| --- | --- |
| `makemigrations instituciones auditorias` | Creadas `instituciones/0001_initial` y `auditorias/0001_initial` |
| `migrate` | `auditorias.0001`, `auditorias.0002_tipos_iniciales`, `instituciones.0001` → `OK` |
| `test` | **`Ran 68 tests in 9.214s — OK`** (40 anteriores + 28 de Fase 02), a la primera ejecución |
| `makemigrations --check --dry-run` | `No changes detected` |
| `check --deploy` (prod) | `no issues (0 silenced)` |
| `curl` anónimo a `/instituciones/` y `/auditorias/tipos/` | `302` → `/login/` |

### Riesgos, limitaciones y pendientes
- **Referencias protegidas:** aún no existen auditorías que referencien instituciones o tipos. La protección actual es "no hay borrado" (rutas y admin). Las FK con `on_delete=PROTECT` y su prueba de integridad se añadirán con `Auditoria` en la Fase 04.
- Al reemplazar un logo, el archivo anterior permanece en el almacenamiento privado (no se borra automáticamente); se evaluará una política de limpieza en la Fase 10.
- El RUC solo se valida en formato (13 dígitos), según la especificación.
- Toda la interfaz sigue usando CSS propio (Bootstrap 5 pendiente).
- La publicación en GitHub sigue pendiente por el acceso al repositorio (ver sección de control de versiones).

---

## Fase 03 — Catálogo COBIT 2019 e importación

### Estado
**Completada** (2026-12-09). Requisitos cubiertos: RF-27, RF-28, RF-29, RF-31, RF-32 y RF-36 (catálogo estructural, consulta de contenido autorizado, prácticas autorizadas y gestión de criterios propios/oficiales). No se inventó contenido normativo oficial de ISACA.

### Alcance implementado
- **Modelos (`apps/cobit/models.py`):** `DominioCOBIT`, `ObjetivoCOBIT` (con `CheckConstraint` de formato `[A-Z]{3}[0-9]{2}`, metadatos `fuente`, `version`, `fecha_fuente` y bandera `pendiente_autorizacion`), `PracticaCOBIT` (única por objetivo + código) y `Criterio` (`PROPIO` vs. `OFICIAL`, validación de pertenencia de práctica al mismo objetivo en `clean()` y `full_clean()`).
- **Semilla idempotente (`seed_cobit`):** crea los 5 dominios (`EDM`=5, `APO`=14, `BAI`=11, `DSS`=6, `MEA`=4) y 40 objetivos únicos marcando descripciones como *Pendiente de fuente autorizada*, valida conteos exactos y preserva contenido previamente autorizado en reejecuciones.
- **Importador atómico CSV/JSON (`apps/cobit/services.py`, CLI `importar_cobit` y `/cobit/importar/`):** exige `fuente`, `version` y `fecha` (`AAAA-MM-DD`), valida códigos contra los 40 objetivos, impide duplicados internos y prácticas cruzadas, y revierte completamente ante cualquier error.
- **Gestión de criterios (`/cobit/objetivos/<codigo>/`):** creación, edición y desactivación/reactivación por POST (sin borrado en vistas ni en admin), identificando explícitamente los criterios propios como *Propio de AUDITPRO (no es texto oficial COBIT)* y filtrando prácticas al mismo objetivo.
- **Trazabilidad:** `SIEMBRA`, `IMPORTACION`, `CREACION`, `EDICION`, `DESACTIVACION` y `REACTIVACION` registrados en `Historial`.

### Archivos creados/modificados
`apps/cobit/{estructura,models,services,forms,views,urls,admin}.py`; `apps/cobit/migrations/0001_initial.py`; `apps/cobit/management/commands/{seed_cobit,importar_cobit}.py`; `apps/historial/services.py`; `config/urls.py`; `templates/base.html`; `templates/cobit/{lista,objetivo_detalle,criterio_form,importar}.html`; `tests/test_phase03_cobit.py`; `README.md`; `docs/modelo_datos.md`; `docs/PROGRESO.md`.

### Comandos y resultados reales
| Comando | Resultado |
| --- | --- |
| `makemigrations cobit` | Creada `apps/cobit/migrations/0001_initial.py` (4 modelos y 2 restricciones SQL) |
| `migrate` | `Applying cobit.0001_initial... OK` |
| `seed_cobit` (1.ª ejecución) | `5 dominios (5 creados), 40 objetivos (40 creados), 40 pendientes de fuente autorizada.` |
| `seed_cobit` (2.ª ejecución) | `5 dominios (0 creados), 40 objetivos (0 creados), 40 pendientes de fuente autorizada.` |
| `makemigrations --check --dry-run` | `No changes detected` |
| `check` y `check --deploy` (prod) | `System check identified no issues (0 silenced).` |
| `curl` anónimo a `/cobit/` y `/cobit/importar/` | `302` → `/login/` |
| `test` (1.ª ejecución) | 79 pruebas, 1 error (`argparse.ArgumentError` por conflicto con `--version` reservado por Django) |
| `test` (tras corrección) | **`Ran 79 tests in 10.612s — OK`** (68 anteriores + 11 de Fase 03) |

### Errores encontrados y corrección
En el comando `importar_cobit`, el argumento `--version` entró en conflicto con la opción integrada `--version` de `BaseCommand` de Django. Se renombró a `--version-fuente` (`dest="version_fuente"`), se añadió cobertura CLI para CSV con esa opción y la suite completa pasó en verde.

### Riesgos, limitaciones y pendientes
- **PEND-02 / PEND-03:** los 40 objetivos permanecen marcados como *Pendiente de fuente autorizada* hasta que el usuario disponga de material oficial autorizado para importarlo mediante `importar_cobit` o `/cobit/importar/`.
- Los snapshots históricos de objetivos y criterios de auditoría (regla 8) se implementarán en las **Fases 04 y 05** al crear `ObjetivoAuditoria` y `CriterioAuditoria`.

---

## Fase 04 — Auditorías y selección de objetivos

### Estado
**Completada** (2026-12-09). Requisitos cubiertos: RF-11, RF-17 a RF-26 y RF-30, además de la verificación real de protección referencial `PROTECT` sobre instituciones, tipos de auditoría, auditor y objetivos COBIT.

### Alcance implementado
- **Modelos (`apps/auditorias/models.py`):**
  - `Auditoria`: código único `AUD-AAAA-NNNN`, FK `PROTECT` a `Institucion`, `Auditor` y `TipoAuditoria`, área, objetivo general y específicos, alcance, limitaciones, fechas con `CheckConstraint` SQL (`fecha_fin >= fecha_inicio`), índice `(estado, fecha_inicio)`, estados (`PLANIFICACION`, `EJECUCION`, `REVISION`, `FINALIZADA`, `CANCELADA`) y `motivo_cancelacion`.
  - `ObjetivoAuditoria`: FK `PROTECT` a `Auditoria` y `ObjetivoCOBIT`, `codigo_snapshot`, `nombre_snapshot`, `descripcion_snapshot`, estado (`ACTIVO` / `EXCLUIDO`) y `UniqueConstraint(auditoria, objetivo)`.
- **Servicios transaccionales (`apps/auditorias/services.py`):**
  - `crear_auditoria`: valida perfil de auditor activo, institución y tipo activos, fechas válidas y genera código secuencial atómico `AUD-AAAA-NNNN` con bloqueo consultivo PostgreSQL (`pg_advisory_xact_lock`).
  - `actualizar_auditoria`: impide edición en estados `FINALIZADA` o `CANCELADA`.
  - `cambiar_estado_auditoria` y `cerrar_auditoria`: valida transiciones permitidas (`PLANIFICACION → EJECUCION` exigiendo ≥1 objetivo activo; `REVISION → EJECUCION` y `CANCELADA` exigiendo motivo registrado; `FINALIZADA` y `CANCELADA` inmutables).
  - `seleccionar_objetivo` y `quitar_objetivo`: congela snapshots inmutables frente a cambios futuros del catálogo COBIT, rechaza duplicados, retira borradores en `PLANIFICACION`, y en `EJECUCION`/`REVISION` exige motivo y marca `EXCLUIDO` sin destruir registros ni permitir dejar 0 objetivos activos.
- **Vistas, plantillas e historial:** `/auditorias/`, `/auditorias/nueva/`, `/auditorias/<id>/`, `/auditorias/<id>/editar/`, `/auditorias/<id>/estado/` (POST), `/auditorias/<id>/objetivos/` y `/historial/` (RF-26 con filtros por acción/entidad y paginación). Administración con eliminación deshabilitada.

### Archivos creados/modificados
`apps/auditorias/{models,services,forms,views,urls,admin}.py`; `apps/auditorias/migrations/0003_auditoria_objetivoauditoria_and_more.py`; `apps/historial/{services,views,urls}.py`; `config/urls.py`; `templates/base.html`; `templates/auditorias/{lista,form,detalle,objetivos}.html`; `templates/historial/lista.html`; `tests/test_phase04_auditorias.py`; `README.md`; `docs/modelo_datos.md`; `docs/PROGRESO.md`.

### Comandos y resultados reales
| Comando | Resultado |
| --- | --- |
| `makemigrations auditorias` | Creada `0003_auditoria_objetivoauditoria_and_more.py` (2 modelos, 1 índice, 2 restricciones SQL) |
| `migrate` | `Applying auditorias.0003_auditoria_objetivoauditoria_and_more... OK` |
| `makemigrations --check --dry-run` | `No changes detected` |
| `check` y `check --deploy` (prod) | `System check identified no issues (0 silenced).` |
| `curl` anónimo a `/auditorias/` y `/historial/` | `302` → `/login/` |
| `test` (1.ª ejecución) | `Ran 92 tests in 13.015s — OK` (con 1 `UnorderedObjectListWarning` en paginación) |
| `test` (tras corrección de `.order_by`) | **`Ran 92 tests — OK` sin advertencias** (79 anteriores + 13 de Fase 04) |

### Correcciones aplicadas
Se corrigió `UnorderedObjectListWarning` en el listado paginado `/auditorias/` añadiendo `.order_by("-creado_en", "-id")` explícito tras `.annotate(Count(...))`.

### Pendientes para fases siguientes
- En la **Fase 05**, `seleccionar_objetivo` creará además los `CriterioAuditoria` congelados, la `Evaluacion` y las `Respuesta` pendientes en la misma transacción, y `cerrar_auditoria` incorporará la validación de evaluaciones finalizadas y ausencia de criterios obligatorios pendientes.

---

## Fase 05 — Criterios, evaluaciones, respuestas y evidencias privadas

### Estado
**Completada** (2026-12-09). Requisitos cubiertos: RF-33 a RF-43 y RNF-10 (almacenamiento privado, límites configurables, validación real de contenido, hash SHA-256 y protección anti-cruce).

### Alcance implementado
- **Modelos (`apps/evaluaciones/models.py` y `apps/evidencias/models.py`):**
  - `CriterioAuditoria`: congela snapshots de criterios activos de COBIT y admite criterios `PERSONALIZADO` por objetivo de auditoría.
  - `Evaluacion`: OneToOne con `ObjetivoAuditoria`, estado `BORRADOR`/`FINAL`, `porcentaje` `DecimalField(max_digits=7, decimal_places=4, null=True)` (`None` = «Sin datos») y `observaciones`.
  - `Respuesta`: `UniqueConstraint(evaluacion, criterio_auditoria)`, estados `CUMPLE`/`PARCIAL`/`NO_CUMPLE`/`NO_APLICA`/`PENDIENTE`, `comentario` y validación cruzada de pertenencia al mismo objetivo.
  - `Evidencia`: almacenamiento privado con nombre interno UUID, `nombre_original`, `tipo_mime` verificado, `tamano`, `sha256`, `fecha_evidencia` y M2M `evaluaciones`.
- **Servicios de evaluación (`apps/evaluaciones/services.py`):**
  - Metodología propia `AUDITPRO-1.0`: `100 * (C + 0.5 * P) / (C + P + NC)`, excluyendo `NO_APLICA` y `PENDIENTE` del denominador; «Sin datos» cuando el denominador es cero; redondeo a 2 decimales solo en presentación; agregación por dominio y auditoría mediante conteo de respuestas aplicables (no promedio simple).
  - Exige justificación en `PARCIAL`, `NO_CUMPLE` y `NO_APLICA`.
  - `finalizar_evaluacion` bloquea si existen criterios obligatorios pendientes; `reabrir_evaluacion` exige motivo mientras la auditoría sea editable.
- **Integración con `apps/auditorias/services.py`:**
  - `seleccionar_objetivo` congela criterios activos y crea `Evaluacion` + `Respuesta` pendientes en la misma transacción.
  - `cerrar_auditoria` bloquea el cierre si alguna evaluación activa no está `FINAL` o tiene criterios obligatorios pendientes.
- **Servicios de evidencias (`apps/evidencias/services.py`):**
  - Validación de tamaño (`AUDITPRO_MAX_EVIDENCE_SIZE_MB`), nombre (anti path traversal), extensión permitida (`.pdf`, `.png`, `.jpg`, `.jpeg`, `.docx`, `.xlsx`, `.pptx`, `.txt`, `.csv`) y contenido real (firma `%PDF-`, Pillow, estructura ZIP Office, rechazo de HTML/SVG/scripts).
  - Cálculo exacto SHA-256, validación anti-cruce entre auditorías distintas y descarga protegida `/evidencias/<id>/descargar/` con `Content-Disposition: attachment` y `X-Content-Type-Options: nosniff`.

### Archivos creados/modificados
`apps/evaluaciones/{models,services,forms,views,urls,admin}.py` + `migrations/0001_initial.py`; `apps/evidencias/{models,services,forms,views,urls,admin}.py` + `migrations/0001_initial.py`; `apps/auditorias/{services,views}.py`; `apps/historial/services.py`; `config/urls.py`; `templates/base.html`; `templates/auditorias/detalle.html`; `templates/evaluaciones/{detalle,resultados}.html`; `templates/evidencias/{lista,form,detalle}.html`; `tests/test_phase04_auditorias.py` (actualizado para finalizar evaluación antes de cerrar auditoría); `tests/test_phase05_evaluaciones_evidencias.py`; `README.md`; `docs/modelo_datos.md`; `docs/PROGRESO.md`.

### Comandos y resultados reales
| Comando | Resultado |
| --- | --- |
| `makemigrations evaluaciones evidencias` | Creadas `evaluaciones/0001_initial.py` y `evidencias/0001_initial.py` |
| `migrate` | `Applying evaluaciones.0001_initial... OK` y `Applying evidencias.0001_initial... OK` |
| `makemigrations --check --dry-run` | `No changes detected` |
| `check` y `check --deploy` (prod) | `System check identified no issues (0 silenced).` |
| `curl` anónimo a `/evidencias/` | `302` → `/login/` |
| `test` (1.ª ejecución) | 101 pruebas, 1 fallo (`SimpleUploadedFile` normalizó `../../etc/passwd.pdf` a `passwd.pdf` antes de llamar al servicio) |
| `test` (tras ajustar prueba traversal) | **`Ran 101 tests in 14.808s — OK`** sin advertencias (92 anteriores + 9 de Fase 05) |

### Pendientes para fases siguientes
- En la **Fase 06** se añadirá la relación M2M `evidencias.Evidencia.hallazgos` con la misma protección anti-cruce entre auditorías.
