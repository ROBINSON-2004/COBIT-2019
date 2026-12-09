# AUDITPRO

Sistema web institucional para gestionar auditorías informáticas basadas en **COBIT 2019** (planificación, evaluación de cumplimiento, evidencias privadas, hallazgos, recomendaciones, informes PDF versionados y firmas).

> **Estado actual:** Fases 00 a 04 completadas y verificadas (92 pruebas aprobadas): entorno Docker + Django 5.2 LTS + PostgreSQL 16, autenticación, historial (`/historial/`), perfil único de auditor, instituciones, tipos de auditoría, catálogo COBIT 2019 (5/40) con importador validado, y módulo de auditorías con código único `AUD-AAAA-NNNN`, máquina de estados y snapshots de objetivos. Próxima fase: Fase 05 (criterios congelados, evaluaciones, respuestas y evidencias privadas).

## Stack tecnológico verificado

- **Entorno:** Windows 11 con Docker Desktop (contenedores Linux) y Docker Compose (`v5.3.1`)
- **Backend:** Python 3.12 (`python:3.12-slim`), Django `5.2.20` (5.2 LTS), PostgreSQL 16 (`postgres:16-alpine`), `psycopg[binary]==3.2.13`
- **Documentos e imágenes:** `reportlab==4.5.1`, `pillow==11.3.0`
- **Servidor WSGI (producción futura):** `gunicorn==23.0.0`
- **Interfaz:** Templates Django, HTML5, CSS3, Bootstrap 5, JavaScript progresivo
- **Configuración regional:** `LANGUAGE_CODE='es-ec'`, `TIME_ZONE='America/Guayaquil'`, `USE_TZ=True`

## Estructura del proyecto

```text
COBIT2019/
├── manage.py
├── config/
│   ├── settings/
│   │   ├── base.py
│   │   ├── dev.py
│   │   └── prod.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── apps/
│   ├── usuarios/          # AUTH_USER_MODEL = "usuarios.Usuario" + migración 0001_initial
│   ├── auditores/
│   ├── instituciones/
│   ├── cobit/
│   ├── auditorias/
│   ├── evaluaciones/
│   ├── evidencias/
│   ├── hallazgos/
│   ├── informes/
│   ├── firmas/
│   └── historial/
├── templates/
├── static/
├── tests/
├── docs/
│   ├── plan_implementacion.md
│   ├── arquitectura.md
│   ├── modelo_datos.md
│   ├── decisiones.md
│   └── PROGRESO.md
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── .env.example
├── .gitignore
└── .dockerignore
```

## Instalación y puesta en marcha (desarrollo local)

### 1. Requisitos previos
- Docker Desktop en ejecución con contenedores Linux (`desktop-linux`).
- Archivo `.env` creado a partir de `.env.example` con valores locales válidos.

### 2. Configurar variables de entorno

```powershell
Copy-Item .env.example .env
```

Edite `.env` y reemplace `DJANGO_SECRET_KEY` y `POSTGRES_PASSWORD` antes de iniciar los servicios. Nunca versione `.env` ni incluya credenciales reales en `.env.example`.

### 3. Validar configuración y levantar servicios

```powershell
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

- El servicio `web` se publica únicamente en `http://127.0.0.1:8000` y se ejecuta como usuario no root `auditpro` (`uid=1000`).
- El servicio `db` (PostgreSQL 16) permanece aislado en la red interna de Compose (sin exponer el puerto `5432` al host) con healthcheck `pg_isready` y volumen persistente `postgres_data`.
- Los archivos privados se almacenan en el volumen persistente `private_storage` (`/var/lib/auditpro/private`) y no se exponen mediante una URL `MEDIA` pública.

### 4. Migraciones, cuenta inicial y comprobaciones

```powershell
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py makemigrations --check --dry-run
docker compose exec web python manage.py check
docker compose exec web python manage.py test --verbosity=2
docker compose logs web
```

### 5. Crear la cuenta del auditor operativo

No hay registro público. Cree la cuenta única durante la instalación (la contraseña se pide por teclado o se toma de `AUDITPRO_ADMIN_PASSWORD`):

```powershell
docker compose exec web python manage.py provisionar_auditor --username SU_USUARIO --email su@correo.com
```

Inicie sesión en http://127.0.0.1:8000/login/ y complete su perfil en `/perfil/`.

**Recuperación de contraseña:** `/recuperar/` envía un enlace temporal al correo del perfil. En desarrollo el correo se imprime en `docker compose logs web`; en producción configure las variables `EMAIL_*` (ver `.env.example`). Alternativa administrativa: `docker compose exec web python manage.py changepassword SU_USUARIO`.

### 6. Inicializar catálogo estructural COBIT 2019 e importar contenido autorizado

Cargue de forma idempotente los 5 dominios (`EDM`, `APO`, `BAI`, `DSS`, `MEA`) y los 40 códigos de objetivos (marcados como pendientes hasta importar material autorizado):

```powershell
docker compose exec web python manage.py seed_cobit
```

Para importar descripciones y prácticas desde material autorizado y verificado (también disponible en `/cobit/importar/`):

```powershell
docker compose exec web python manage.py importar_cobit ruta/catalogo.json
docker compose exec web python manage.py importar_cobit ruta/objetivos.csv --tipo objetivos --fuente "Fuente autorizada" --version-fuente "2019" --fecha 2026-01-15
```

### 7. Comprobación de salud local

```powershell
Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8000/health/
```

Respuesta esperada: HTTP `200` con `{"status": "ok", "database": "ok"}`.

## Documentación del proyecto

- Especificación maestra: [AUDITPRO_ESPECIFICACION_MAESTRA.md](AUDITPRO_ESPECIFICACION_MAESTRA.md)
- Plan de implementación: [docs/plan_implementacion.md](docs/plan_implementacion.md)
- Arquitectura: [docs/arquitectura.md](docs/arquitectura.md)
- Modelo de datos: [docs/modelo_datos.md](docs/modelo_datos.md)
- Registro de decisiones: [docs/decisiones.md](docs/decisiones.md)
- Registro de progreso: [docs/PROGRESO.md](docs/PROGRESO.md)

## Control de versiones

- Repositorio: https://github.com/ROBINSON-2004/COBIT-2019
- `main`: rama estable (solo recibe código verificado). `develop`: rama de desarrollo; al cerrar cada fase se ejecutan las pruebas, se actualiza la documentación, se hacen commits y se publica en `develop`.
- Commits con [Conventional Commits](https://www.conventionalcommits.org/lang/es/) y descripción en español (`feat:`, `fix:`, `docs:`, `test:`, `chore:`, `build:`).
- Nunca se usa `git push --force`. Quedan fuera de Git (ver `.gitignore`): `.env`, claves y certificados, bases de datos y respaldos, y archivos privados (evidencias, informes, firmas).

## Seguridad y restricciones operativas

- No ejecute `docker compose down -v` sobre entornos con datos del usuario, ya que elimina los volúmenes persistentes `postgres_data` y `private_storage`.
- No exponga evidencias, firmas ni informes PDF mediante rutas públicas estáticas o `MEDIA_URL`.
- No registre secretos, contraseñas ni claves privadas en logs o archivos versionados.

