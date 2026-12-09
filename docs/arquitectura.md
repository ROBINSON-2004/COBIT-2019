# Arquitectura del sistema — AUDITPRO

Versión: 1.0 (Fase 00)

## 1. Estilo arquitectónico

**AUDITPRO** es un **monolito modular** construido con **Python 3.12**, **Django 5.2 LTS** y **PostgreSQL 16**, servido con plantillas Django (HTML5, CSS3, Bootstrap 5 y JavaScript progresivo). No utiliza arquitectura SPA ni microservicios.

La lógica de negocio compleja y las operaciones transaccionales (creación de auditorías, snapshots de objetivos COBIT, cálculo de cumplimiento, adjunto seguro de evidencias, versionado de informes PDF y registro de firmas) se concentran en **servicios de dominio** con transacciones atómicas (`transaction.atomic`), evitando depender únicamente de validaciones en vistas o en `Model.clean()`.

## 2. Estructura del proyecto

```text
COBIT2019/
├── manage.py
├── config/
│   ├── settings/
│   │   ├── base.py       # Configuración común, variables requeridas y almacenamiento privado
│   │   ├── dev.py        # Desarrollo local (runserver, correo a consola)
│   │   └── prod.py       # Producción futura (DEBUG=False, HTTPS, HSTS, cookies seguras)
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
├── apps/
│   ├── usuarios/         # AUTH_USER_MODEL = "usuarios.Usuario" (cuenta operativa única)
│   ├── auditores/        # Perfil profesional y firma dibujada
│   ├── instituciones/    # Instituciones públicas y privadas (RUC, logo, estado)
│   ├── cobit/            # Dominios, 40 objetivos, prácticas y criterios COBIT 2019
│   ├── auditorias/       # Tipos de auditoría, auditorías y snapshots de objetivos
│   ├── evaluaciones/     # Criterios congelados, evaluaciones y respuestas
│   ├── evidencias/       # Archivos privados, hash SHA-256 y relaciones
│   ├── hallazgos/        # Hallazgos, riesgo cualitativo y recomendaciones
│   ├── informes/         # Generación PDF ReportLab, snapshots JSON y versionado
│   ├── firmas/           # Firma gráfica, importación/validación de PDF firmado
│   └── historial/        # Registro append-only de trazabilidad
├── templates/
│   ├── base.html
│   └── registration/
├── static/
│   ├── css/
│   ├── js/
│   └── img/
├── tests/
├── docs/
├── Dockerfile
├── compose.yaml
├── requirements.txt
├── .env.example
├── .gitignore
├── .dockerignore
└── README.md
```

## 3. Topología de contenedores (Docker Compose)

```mermaid
flowchart LR
    Host["Host Windows 11<br/>127.0.0.1:8000"] --> Web["Servicio web<br/>Python 3.12 + Django 5.2<br/>Usuario no root: auditpro"]
    Web -->|Red interna Docker<br/>db:5432| DB["Servicio db<br/>PostgreSQL 16 Alpine<br/>Healthcheck pg_isready"]
    Web --> PrivateVol[("Volumen private_storage<br/>/var/lib/auditpro/private")]
    DB --> PgVol[("Volumen postgres_data<br/>/var/lib/postgresql/data")]
```

### Controles de seguridad y reproducibilidad del entorno

- **Aislamiento de red:** `db` no expone el puerto `5432` al host por defecto; únicamente es accesible desde la red interna de Docker Compose.
- **Publicación local restringida:** `web` se publica exclusivamente en `127.0.0.1:8000`.
- **Usuario sin privilegios:** el contenedor `web` ejecuta la aplicación bajo el usuario `auditpro` (UID/GID `1000`), no `root`.
- **Dependencia saludable:** `web` inicia únicamente cuando `db` supera el healthcheck `pg_isready`.
- **Fallar temprano (fail-fast):** tanto `compose.yaml` como `config/settings/base.py` validan la presencia de `DJANGO_SECRET_KEY`, `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD`.
- **Almacenamiento privado:** los archivos privados (evidencias, informes PDF, firmas) se almacenan en `PRIVATE_STORAGE_ROOT=/var/lib/auditpro/private`, fuera de `static/` y sin exposición por `MEDIA_URL` pública. Todas las descargas pasarán por vistas autenticadas y autorizadas.

## 4. Configuración regional y estándares

- `LANGUAGE_CODE = "es-ec"`
- `TIME_ZONE = "America/Guayaquil"`
- `USE_TZ = True`
- `DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"`
- `AUTH_USER_MODEL = "usuarios.Usuario"`
- Registro de eventos (`logging`) sin contraseñas, claves ni contenido sensible (RNF-07).
