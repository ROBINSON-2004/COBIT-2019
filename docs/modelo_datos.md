# Modelo de datos — AUDITPRO

Versión: 1.0 (Fase 00 — esquema maestro y estado de implementación)

## 1. Convenciones globales Django ORM

- Clave primaria por defecto: `BigAutoField`.
- Catálogos cerrados implementados mediante `models.TextChoices`.
- Marcas de tiempo con zona horaria (`USE_TZ = True`, `America/Guayaquil`).
- Porcentajes almacenados con `DecimalField` (redondeo a 2 decimales solo en presentación).
- Referencias a usuario siempre mediante `settings.AUTH_USER_MODEL` (`usuarios.Usuario`).
- Relaciones históricas protegidas con `on_delete=models.PROTECT`; `CASCADE` reservado únicamente a hijos estrictamente dependientes permitidos en borrador.
- Validación en capas: formularios + servicios transaccionales + `full_clean()` + restricciones SQL (`UniqueConstraint`, `CheckConstraint`, índices en estados y claves foráneas consultadas).

## 2. Diagrama entidad-relación objetivo

```mermaid
erDiagram
 USUARIO ||--|| AUDITOR : perfil
 AUDITOR ||--o{ AUDITORIA : realiza
 INSTITUCION ||--o{ AUDITORIA : recibe
 TIPO_AUDITORIA ||--o{ AUDITORIA : clasifica
 DOMINIO_COBIT ||--o{ OBJETIVO_COBIT : agrupa
 OBJETIVO_COBIT ||--o{ PRACTICA_COBIT : contiene
 OBJETIVO_COBIT ||--o{ CRITERIO : define
 PRACTICA_COBIT o|--o{ CRITERIO : referencia
 AUDITORIA ||--o{ OBJETIVO_AUDITORIA : selecciona
 OBJETIVO_COBIT ||--o{ OBJETIVO_AUDITORIA : referencia
 OBJETIVO_AUDITORIA ||--o{ CRITERIO_AUDITORIA : congela
 CRITERIO o|--o{ CRITERIO_AUDITORIA : origina
 OBJETIVO_AUDITORIA ||--o| EVALUACION : evalua
 EVALUACION ||--o{ RESPUESTA : contiene
 CRITERIO_AUDITORIA ||--o| RESPUESTA : responde
 AUDITORIA ||--o{ EVIDENCIA : conserva
 EVALUACION }o--o{ EVIDENCIA : sustenta
 OBJETIVO_AUDITORIA ||--o{ HALLAZGO : identifica
 HALLAZGO }o--o{ EVIDENCIA : sustenta
 HALLAZGO ||--o{ RECOMENDACION : propone
 AUDITORIA ||--o{ INFORME : genera
 INFORME ||--o{ FIRMA : registra
 FIRMA ||--o{ VALIDACION_FIRMA : verifica
 USUARIO ||--o{ HISTORIAL : ejecuta
```

## 3. Mapa de modelos por aplicación y estado de implementación

| App | Modelo | Fase prevista | Estado actual |
| --- | --- | --- | --- |
| `usuarios` | `Usuario` (`AbstractUser`, cuenta operativa única, `actualizado_en`) | Fase 00 | Implementado en Fase 00 |
| `auditores` | `Auditor` (OneToOne a `Usuario`, datos profesionales, foto y firma dibujada) | Fase 01 | Implementado en Fase 01 |
| `instituciones` | `Institucion` (pública/privada, RUC 13 dígitos único, representante, logo, activo) | Fase 02 | Implementado en Fase 02 |
| `auditorias` | `TipoAuditoria` | Fase 02 | Implementado en Fase 02 |
| `cobit` | `DominioCOBIT`, `ObjetivoCOBIT`, `PracticaCOBIT`, `Criterio` | Fase 03 | Implementado en Fase 03 |
| `auditorias` | `Auditoria`, `ObjetivoAuditoria` | Fase 04 | Implementado en Fase 04 |
| `evaluaciones` | `CriterioAuditoria`, `Evaluacion`, `Respuesta` | Fase 05 | Implementado en Fase 05 |
| `evidencias` | `Evidencia` | Fase 05 | Implementado en Fase 05 (M2M `hallazgos` en Fase 06) |
| `hallazgos` | `Hallazgo`, `Recomendacion` | Fase 06 | Pendiente |
| `informes` | `Informe` | Fase 08 | Pendiente |
| `firmas` | `Firma`, `ValidacionFirma` | Fase 09 | Pendiente |
| `historial` | `Historial` (append-only desde la aplicación) | Fase 01 / transversal | Implementado en Fase 01 |


