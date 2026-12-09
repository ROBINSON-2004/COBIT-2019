# AUDITPRO --- Especificación maestra para Antigravity

Versión 1.0 \| Estado: diseño aprobado, implementación pendiente \| Idioma: español (Ecuador)

## 1. Instrucción inicial al agente

Actúa como desarrollador full-stack y responsable de calidad de AUDITPRO. Lee este documento completo antes de escribir código. Inspecciona el workspace y conserva los archivos existentes. Crea un plan de implementación y un registro de decisiones. Implementa las fases en orden, ejecuta pruebas y corrige errores automáticamente dentro del alcance autorizado. No declares una fase terminada sin evidencia de pruebas. Si existe un bloqueo, una decisión de negocio no definida, una operación destructiva o un cambio de arquitectura, solicita aprobación. No borres bases de datos, volúmenes ni archivos del usuario. No publiques ni despliegues externamente sin autorización. Al finalizar cada fase registra archivos modificados, comandos, resultados reales, riesgos y pendientes. Mantén actualizado README.md y docs/PROGRESO.md. No inventes resultados de pruebas ni contenido normativo.

## 2. Objetivo y alcance

Sistema web para gestionar auditorías informáticas de instituciones públicas y privadas mediante COBIT 2019: planificación, evaluación de cumplimiento, evidencias, hallazgos, recomendaciones, informes PDF y firmas. Un único auditor operativo autenticado; los representantes institucionales son datos, no usuarios. No incluye auditorías multiusuario, otros marcos normativos, portal público, SaaS ni evaluación formal de niveles de capacidad COBIT. El porcentaje de cumplimiento es una metodología propia del sistema.

## 3. Stack y arquitectura aprobados

-   Windows 11 con Docker Desktop (contenedores Linux) y Docker Compose v2.
-   Python 3.12, Django 5.2 LTS, PostgreSQL 16, Bootstrap 5, HTML5, CSS3 y JavaScript.
-   Django ORM, psycopg, Pillow, ReportLab; pyHanko como candidato para validar firmas PDF, sujeto a pruebas de compatibilidad. Fijar versiones de dependencias compatibles y actualizadas dentro de las ramas aprobadas.
-   Monolito modular, templates Django, formularios Django, servicios de dominio para operaciones complejas; no SPA ni microservicios.
-   Desarrollo local con runserver; producción futura Linux con Gunicorn, Nginx, HTTPS y configuración separada.
-   LANGUAGE_CODE='es-ec', TIME_ZONE='America/Guayaquil', USE_TZ=True.
-   Almacenamiento privado persistente; no servir evidencias ni informes mediante una URL MEDIA pública.

``` text
AUDITPRO/
  manage.py
  config/ (settings/base.py, dev.py, prod.py, urls.py, wsgi.py, asgi.py)
  apps/
    usuarios/ auditores/ instituciones/ cobit/ auditorias/
    evaluaciones/ evidencias/ hallazgos/ informes/ firmas/ historial/
  templates/ (base.html, registration/, módulos/)
  static/ (css/, js/, img/)
  tests/
  docs/ (arquitectura.md, modelo_datos.md, PROGRESO.md, decisiones.md)
  Dockerfile
  compose.yaml
  requirements.txt
  .env.example
  .gitignore
  .dockerignore
  README.md
```

Cada app tendrá AppConfig, models, forms, views, urls, admin, migrations y tests según necesidad. Evitar modelos duplicados. Configurar AUTH_USER_MODEL='usuarios.Usuario' antes de la primera migración.

### Entorno reproducible

Servicios Compose: web y db. Volúmenes persistentes independientes para PostgreSQL y archivos privados; healthcheck de PostgreSQL con pg_isready y dependencia de web de db saludable. No exponer 5432 al host por defecto. Publicar web en 127.0.0.1:8000. Usar usuario no root en contenedor web cuando sea viable. Variables: DJANGO_SECRET_KEY, DJANGO_DEBUG, DJANGO_ALLOWED_HOSTS, POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, DB_HOST=db, DB_PORT=5432. .env.example contiene marcadores, nunca credenciales reales. Fallar claramente si faltan secretos necesarios. Excluir .env, archivos privados y backups de Git.

Comandos esperados (ajustar al Compose implementado):

``` bash
docker compose config
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py check
docker compose exec web python manage.py test
docker compose logs web
```

## 4. Requisitos funcionales trazables

  ID      Requisito
  ------- ----------------------------------------------------
  RF-01   Iniciar sesión con usuario y contraseña
  RF-02   Cerrar sesión
  RF-03   Cambiar contraseña
  RF-04   Restringir acceso no autenticado
  RF-05   Recuperar cuenta de forma segura
  RF-06   Registrar instituciones públicas y privadas
  RF-07   Registrar nombre, RUC, dirección y contacto
  RF-08   Registrar representante legal y cargo
  RF-09   Cargar logo
  RF-10   Consultar, editar y desactivar instituciones
  RF-11   Asociar auditorías a instituciones
  RF-12   Gestionar perfil profesional
  RF-13   Registrar profesión, especialidad y contacto
  RF-14   Cargar foto o logo opcional
  RF-15   Registrar firma dibujada
  RF-16   Actualizar perfil
  RF-17   Crear auditoría
  RF-18   Asignar código único
  RF-19   Seleccionar institución
  RF-20   Seleccionar tipo de auditoría
  RF-21   Registrar fechas
  RF-22   Registrar objetivos generales y específicos
  RF-23   Registrar alcance y limitaciones
  RF-24   Registrar área auditada
  RF-25   Gestionar estado
  RF-26   Consultar historial
  RF-27   Gestionar cinco dominios COBIT
  RF-28   Gestionar catálogo de 40 objetivos
  RF-29   Consultar descripciones autorizadas
  RF-30   Seleccionar objetivos por auditoría
  RF-31   Consultar prácticas autorizadas
  RF-32   Gestionar criterios
  RF-33   Evaluar objetivos seleccionados
  RF-34   Registrar observaciones
  RF-35   Mostrar resultados por dominio y objetivo
  RF-36   Gestionar preguntas por objetivo
  RF-37   Registrar respuestas
  RF-38   Clasificar cumplimiento
  RF-39   Registrar observaciones
  RF-40   Adjuntar evidencias
  RF-41   Consultar y descargar evidencias
  RF-42   Relacionar evidencias con evaluaciones y objetivos
  RF-43   Registrar fecha y descripción de evidencia
  RF-44   Registrar hallazgos
  RF-45   Vincular hallazgo a objetivo
  RF-46   Registrar criterio, condición, causa y efecto
  RF-47   Clasificar riesgo
  RF-48   Registrar recomendaciones
  RF-49   Asignar responsable y fecha límite
  RF-50   Permitir múltiples hallazgos por objetivo
  RF-51   Consultar historial de hallazgos
  RF-52   Generar PDF
  RF-53   Aplicar identidad institucional
  RF-54   Incluir perfil del auditor
  RF-55   Generar portada
  RF-56   Incluir índice y numeración
  RF-57   Presentar resultados por dominio y objetivo
  RF-58   Presentar hallazgos, riesgos y recomendaciones
  RF-59   Incluir evidencias y anexos
  RF-60   Previsualizar informe
  RF-61   Descargar informe
  RF-62   Conservar versiones
  RF-63   Dibujar firma
  RF-64   Previsualizar firma
  RF-65   Integrar firma electrónica verificable
  RF-66   Validar integridad
  RF-67   Conservar datos de validación
  RF-68   Preservar PDF firmado sin modificación
  RF-69   Consultar estado de validación

Tipos iniciales de auditoría: seguridad, infraestructura, bases de datos, sistemas y aplicaciones, redes, respaldo y continuidad, servicios TI, gobierno y gestión, integral informática. Catálogo editable sin eliminar referencias históricas.

## 5. Requisitos no funcionales

  -------------------------------------------------------------------------------------------------------------------------------------------------
  ID                                  Requisito y aceptación
  ----------------------------------- -------------------------------------------------------------------------------------------------------------
  RNF-01                              Autenticación, autorización en cada vista y descarga, CSRF, sesiones seguras, validación del lado servidor.

  RNF-02                              Integridad mediante claves foráneas, restricciones únicas, transacciones y validación de reglas cruzadas.

  RNF-03                              Meta de respuesta habitual ≤3 s y PDF ordinario ≤15 s; medir en entorno local y documentar condiciones.

  RNF-04                              Interfaz responsive en Chrome, Firefox y Edge modernos; navegación por teclado y contraste accesible.

  RNF-05                              Respaldo diario de BD y archivos privados; procedimiento de restauración probado; retención configurable.

  RNF-06                              Trazabilidad de creación, edición, desactivación, cierre, generación y firma.

  RNF-07                              No registrar secretos, claves privadas ni contenido sensible en logs.

  RNF-08                              Código modular, migraciones reproducibles, pruebas y documentación en español.

  RNF-09                              PDF consistente y legible, con integridad comprobable y versiones inmutables.

  RNF-10                              Validación de archivos, límites configurables y protección frente a accesos directos no autorizados.
  -------------------------------------------------------------------------------------------------------------------------------------------------

## 6. COBIT 2019 y metodología

  Dominio   Significado                           Objetivos esperados
  --------- ----------------------------------- ---------------------
  EDM       Evaluar, dirigir y monitorizar                          5
  APO       Alinear, planificar y organizar                        14
  BAI       Construir, adquirir e implementar                      11
  DSS       Entregar, dar servicio y soporte                        6
  MEA       Monitorizar, evaluar y valorar                          4
  Total                                                            40

Códigos esperados EDM01--05, APO01--14, BAI01--11, DSS01--06, MEA01--04. Crear comando idempotente `seed_cobit` que compruebe unicidad y conteos. Los nombres, descripciones y prácticas oficiales deben proceder de material autorizado y verificado; no inventar ni reproducir indiscriminadamente publicaciones de ISACA. Permitir importar CSV/JSON validado con fuente, versión y fecha. Si no se dispone de contenido autorizado, cargar únicamente identificadores estructurales y marcar descripciones pendientes. Los criterios de evaluación propios deben identificarse como tales, no como texto oficial. El catálogo completo de prácticas y criterios queda condicionado a disponibilidad de fuentes autorizadas.

Respuestas: CUMPLE, PARCIAL, NO_CUMPLE, NO_APLICA, PENDIENTE. Propuesta inicial de cálculo (no oficial COBIT):

`porcentaje = 100 * (C + 0.5 * P) / (C + P + NC)`

Excluir NO_APLICA y PENDIENTE del denominador; si es cero, mostrar «Sin datos». Mostrar avance de evaluación por separado, incluyendo pendientes. Exigir justificación para NO_APLICA y para incumplimientos como decisión de diseño inicial. Agregar dominios y auditoría por conteo de respuestas aplicables, no por promedio simple de porcentajes. Redondear solo al presentar (dos decimales). Ejemplo: 2 cumple, 1 parcial, 1 no cumple, 1 no aplica, 1 pendiente = 62.50% y un pendiente visible. Registrar versión de metodología en informe.

## 7. Modelo de datos y contrato para Django ORM

Este esquema reemplaza el borrador monolítico de models.py por modelos distribuidos en apps. Es una especificación implementable, no código ejecutado. Usar BigAutoField, TextChoices, timestamps timezone-aware, índices en estados y relaciones consultadas, DecimalField para porcentajes, constraints y servicios transaccionales. FK históricas con PROTECT; CASCADE únicamente en hijos dependientes cuya eliminación esté permitida en borrador. Usar settings.AUTH_USER_MODEL. No confiar únicamente en clean(): validar en formularios y servicios, ejecutar full_clean cuando corresponda y reforzar con restricciones SQL.

  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  App / Modelo                        Campos y relaciones principales
  ----------------------------------- -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  usuarios.Usuario                    AbstractUser; cuenta operativa única; sin registro público.

  auditores.Auditor                   usuario OneToOne; nombres, apellidos, identificación única, profesión, especialidad, teléfono, dirección, foto opcional, firma_dibujada opcional.

  instituciones.Institucion           tipo PUBLICA/PRIVADA, nombre, ruc CharField(13) único, representante, cargo, email, teléfono, dirección, provincia, ciudad, logo, activo, timestamps. Validar 13 dígitos como formato inicial, no afirmar validación tributaria completa.

  auditorias.TipoAuditoria            nombre único, descripción, activo.

  auditorias.Auditoria                código único, institución FK, auditor FK, tipo FK, área, objetivo_general, objetivos_especificos, alcance, limitaciones, fecha_inicio, fecha_fin, estado, timestamps.

  cobit.DominioCOBIT                  código único, nombre, descripción, fuente.

  cobit.ObjetivoCOBIT                 dominio FK, código único, nombre, descripción, fuente, versión, activo.

  cobit.PracticaCOBIT                 objetivo FK, código, nombre, descripción, fuente; único objetivo+código.

  cobit.Criterio                      objetivo FK, práctica FK opcional, pregunta, descripción, obligatorio, activo, origen, versión.

  auditorias.ObjetivoAuditoria        auditoría FK, objetivo FK, código_snapshot, nombre_snapshot, descripción_snapshot, estado; único auditoría+objetivo.

  evaluaciones.CriterioAuditoria      objetivo_auditoria FK, criterio_origen FK opcional, pregunta_snapshot, descripción_snapshot, obligatorio, orden, origen; admite criterios personalizados.

  evaluaciones.Evaluacion             objetivo_auditoria OneToOne, estado BORRADOR/FINAL, porcentaje nullable, observaciones, timestamps.

  evaluaciones.Respuesta              evaluación FK, criterio_auditoria FK, estado, comentario, timestamps; único evaluación+criterio_auditoria.

  evidencias.Evidencia                auditoría FK, nombre, descripción, archivo privado, tipo MIME, tamaño, SHA256, fecha evidencia, timestamps; M2M evaluaciones y hallazgos.

  hallazgos.Hallazgo                  objetivo_auditoria FK, código, título, criterio, condición, causa, efecto, riesgo CRITICO/ALTO/MEDIO/BAJO, estado; único objetivo_auditoria+código.

  hallazgos.Recomendacion             hallazgo FK, descripción, responsable, fecha_límite, estado, observaciones.

  informes.Informe                    auditoría FK, versión positiva, PDF privado, SHA256, estado, metodología_version, snapshot de datos JSON, fecha; único auditoría+versión.

  firmas.Firma                        informe FK, tipo DIBUJADA/ELECTRONICA, imagen opcional, documento_firmado opcional, SHA256, estado, fecha.

  firmas.ValidacionFirma              firma FK, resultado VALIDA/INVALIDA/INDETERMINADA, sujeto, emisor, serial, fecha, detalles JSON.

  historial.Historial                 usuario FK, acción, entidad, identificador, detalle JSON depurado, fecha; append-only desde la aplicación.
  -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

``` mermaid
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

### Contratos de servicios

-   `crear_auditoria(datos, usuario)`: valida fechas, institución activa, tipo y auditor; asigna código único transaccional (formato sugerido AUD-AAAA-NNNN).
-   `seleccionar_objetivo(auditoria, objetivo)`: crea relación, copia snapshots y criterios activos, crea evaluación y respuestas pendientes en una transacción; evita duplicados.
-   `guardar_respuesta(evaluacion, criterio, estado, comentario)`: comprueba pertenencia al mismo objetivo y estado editable; recalcula resultados.
-   `adjuntar_evidencia(auditoria, archivo, relaciones)`: valida tamaño, tipo real, permisos y pertenencia de todas las relaciones a la misma auditoría; calcula hash.
-   `finalizar_evaluacion(evaluacion)`: rechaza criterios obligatorios pendientes y aplica reglas de justificación.
-   `cerrar_auditoria(auditoria)`: exige objetivos seleccionados, evaluaciones finalizadas y ausencia de pendientes obligatorios; congela edición.
-   `generar_informe(auditoria)`: captura snapshot, asigna versión atómicamente, genera PDF y hash; no sobrescribe versiones.
-   `registrar_pdf_firmado(informe, archivo)`: conserva original, verifica firma y correspondencia con informe; registra resultado sin alterar bytes.
-   `registrar_historial(usuario, accion, entidad, id, detalle)`: no incluye secretos ni archivos completos.

## 8. Reglas de negocio

1.  Una auditoría pertenece a una institución, un auditor y un tipo. Fecha final no anterior a inicio.
2.  Estados: PLANIFICACION → EJECUCION → REVISION → FINALIZADA; CANCELADA como salida justificada antes del cierre. Permitir REVISION → EJECUCION con motivo registrado. No editar una auditoría finalizada; definir procedimiento de reapertura con aprobación antes de implementarlo.
3.  Seleccionar uno o más objetivos antes de ejecución; no exigir los 40. Cambios de selección en ejecución requieren registro y no pueden destruir respuestas o evidencias existentes.
4.  Una evaluación por objetivo seleccionado y una respuesta por criterio de auditoría. La práctica de un criterio debe pertenecer al mismo objetivo.
5.  Las evidencias pueden vincularse a varias evaluaciones y hallazgos de la misma auditoría; impedir relaciones cruzadas.
6.  Múltiples hallazgos y recomendaciones por objetivo. Riesgo inicialmente cualitativo asignado por auditor, con justificación; no inventar matriz numérica oficial.
7.  Desactivar catálogos e instituciones en lugar de eliminar registros referenciados.
8.  Mantener snapshots históricos aunque cambie el catálogo COBIT.
9.  Informes versionados; PDF firmado inmutable. Una corrección genera nueva versión y requiere nueva firma.
10. Firma dibujada no equivale a firma electrónica verificable. Mostrar claramente la diferencia.
11. El único auditor operativo se aprovisiona durante instalación. No habilitar altas públicas; cualquier cuenta administrativa técnica adicional requiere aprobación.

## 9. Casos de uso y criterios de aceptación

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  CU                     Precondición                  Flujo principal                                                     Alternativa / resultado
  ---------------------- ----------------------------- ------------------------------------------------------------------- ----------------------------------------------------------------------
  01 Login               Cuenta activa                 Introducir credenciales y acceder                                   Credenciales inválidas: error genérico; sesión no creada.

  02 Institución         Autenticado                   Completar formulario y guardar                                      RUC duplicado o inválido: rechazo; registro consultable.

  03 Auditoría           Perfil e institución activa   Elegir tipo, fechas, objetivos y alcance                            Fechas inválidas: rechazo; código único generado.

  04 Selección COBIT     Auditoría editable            Filtrar dominios, seleccionar objetivos                             Duplicados rechazados; snapshots y criterios creados.

  05 Evaluación          Objetivo seleccionado         Responder criterios y guardar                                       Pendientes obligatorios impiden finalizar; cálculo actualizado.

  06 Evidencia           Auditoría editable            Cargar archivo, describir y vincular                                Archivo inválido o relación cruzada: rechazo; descarga protegida.

  07 Hallazgo            Objetivo seleccionado         Registrar condición, criterio, causa, efecto y riesgo; recomendar   Datos obligatorios faltantes: rechazo; historial actualizado.

  08 Informe             Auditoría con datos           Previsualizar y generar versión PDF                                 Borrador identificado; informe final exige auditoría cerrada.

  09 Firma dibujada      Perfil activo                 Dibujar, revisar, guardar e incorporar al PDF                       Cancelar sin modificar; etiqueta de firma gráfica.

  10 Firma electrónica   PDF generado                  Exportar, firmar externamente, importar y verificar                 Inválida/indeterminada: no marcar verificada; conservar diagnóstico.
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 10. Diseño institucional y navegación

Paleta propuesta (ajustable): azul institucional #17365D, azul secundario #285A8E, fondo #F5F7FA, blanco #FFFFFF, texto #243447. Tipografía del sistema, alto contraste, tablas sobrias, encabezados claros y formularios con mensajes en español. No inventar logotipos institucionales; usar logo cargado o marca textual AUDITPRO. Sidebar responsive, barra superior con sesión, breadcrumbs, confirmación de acciones importantes. Estados mediante texto y color, nunca solo color.

Rutas sugeridas: `/login/`, `/perfil/`, `/instituciones/`, `/auditorias/`, `/auditorias/<id>/objetivos/`, `/evaluaciones/<id>/`, `/evidencias/`, `/hallazgos/`, `/informes/`, `/firmas/`, `/historial/`, `/cobit/`, `/` dashboard. Usar namespaces y reverse de Django. Listados con búsqueda, filtros, paginación y estados vacíos. Dashboard: auditorías por estado, avance, cumplimiento por dominio, hallazgos por riesgo y recomendaciones pendientes; distinguir ausencia de datos de cero.

## 11. Evidencias, informes y firma

Archivos privados con nombres internos UUID, nombre original como metadato, hash SHA-256 y descarga mediante vista autenticada. Límites iniciales propuestos: 20 MiB por evidencia, 5 MiB por imagen; configurables. Permitir PDF, PNG, JPEG y documentos de oficina según lista explícita; verificar tipo real y extensión, no ejecutar archivos, rechazar HTML/SVG activos por defecto. Usar Content-Disposition attachment para evidencias no seguras para vista previa. Evitar path traversal y acceso por identificador sin autorización. No incorporar archivos arbitrarios al PDF automáticamente.

Informe ReportLab: portada institucional, identificación de auditoría y auditor, antecedentes, objetivos, alcance, limitaciones, metodología, resultados por dominio y objetivo, hallazgos (criterio, condición, causa, efecto, riesgo), recomendaciones y responsables, conclusiones, anexos e índice de evidencias, firma y datos de validación cuando corresponda. Índice y numeración coherentes, encabezado/pie, saltos de página y tablas largas legibles. Previsualización protegida. Marcar borradores. Conservar snapshot y hash por versión.

Firma gráfica: canvas HTML con controles limpiar, previsualizar y guardar; exportar PNG validado. Aplicar antes de firma criptográfica. No insertar ni modificar contenido después de firmar.

Firma electrónica: flujo inicial exportar PDF → firmar con herramienta local compatible con certificado del auditor → importar PDF firmado → validar. Evaluar PAdES y pyHanko mediante pruebas con certificados y herramienta autorizados en Ecuador. No almacenar claves privadas, contraseñas de certificados ni pedir que se suban archivos de clave al servidor. Validar integridad, cobertura del documento, cadena de confianza, vigencia y revocación cuando haya información disponible. Comprobar correspondencia con la versión original mediante análisis de revisiones PDF y cambios permitidos; el hash del PDF firmado será distinto al original. Rechazar modificaciones no permitidas; no asumir que cualquier PDF con firma corresponde al informe. Si no puede comprobarse confianza o revocación, mostrar indeterminado, no válido. Guardar resultado, fecha y metadatos, no secretos. No afirmar cumplimiento legal ecuatoriano sin verificar normativa vigente y compatibilidad real. La elección de herramienta local, certificados y almacén de confianza es un pendiente explícito de fase 09.

## 12. Plan de implementación y puertas de calidad

  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
  Fase                    Implementación                                                         Condición de salida
  ----------------------- ---------------------------------------------------------------------- ------------------------------------------------------------------------------------------------------------------------
  00                      Compose, settings, usuario personalizado, estructura, README inicial   Contenedores saludables, conexión BD, migrate y check exitosos.

  01                      Login/logout, cambio contraseña, recuperación segura y perfil          Acceso anónimo rechazado; perfil único; recuperación por canal configurado o procedimiento administrativo documentado.

  02                      CRUD instituciones y tipos                                             Validación RUC, búsqueda, desactivación, referencias protegidas.

  03                      Catálogo COBIT e importación                                           Seed idempotente, cinco dominios y 40 códigos únicos; contenido no autorizado marcado pendiente.

  04                      Auditorías y selección de objetivos                                    Transiciones, fechas, códigos únicos, snapshots; sin duplicados.

  05                      Criterios, respuestas, evidencias                                      Fórmula y casos límite probados; descargas privadas y relaciones válidas.

  06                      Hallazgos y recomendaciones                                            Múltiples registros, riesgo, responsables, fechas e historial.

  07                      Dashboard institucional                                                Indicadores reconciliados con datos de prueba, filtros y estados vacíos.

  08                      PDF y versiones                                                        PDF legible, índice, snapshot, hash, borrador/final y versiones sin sobrescritura.

  09                      Firma dibujada y electrónica                                           Pruebas con firma válida, alterada e indeterminada; si falta certificado real, documentar bloqueo sin simular éxito.

  10                      Seguridad, pruebas integrales, respaldo                                Suite completa, revisión de permisos, restauración en entorno de prueba y check de producción.

  11                      Documentación y entrega                                                Instalación reproducible desde cero, manual técnico, guía de usuario, registro de pendientes.
  -----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

En cada fase: plan breve → implementación → migraciones → pruebas unitarias e integración → corrección → revisión de criterios → registro de resultados. No avanzar si hay fallos críticos; no ocultar fallos mediante desactivación de pruebas. Ejecutar `makemigrations --check --dry-run` al cerrar cada fase con modelos. No ejecutar `docker compose down -v` sobre datos del usuario.

## 13. Pruebas mínimas obligatorias

-   Autenticación: login válido/inválido, logout, CSRF, acceso anónimo y recuperación segura.
-   Datos: unicidad de RUC/código, fechas, integridad referencial, usuario auditor único, transiciones inválidas.
-   COBIT: conteos 5/14/11/6/4, seed repetido, importación inválida, snapshots preservados.
-   Evaluación: 100%, 0%, parcial, denominador cero, pendientes, no aplica, criterio de otro objetivo, cierre bloqueado.
-   Evidencia: tamaño, tipo, hash, nombre malicioso, descarga sin sesión, vínculo entre auditorías rechazado.
-   Hallazgos: múltiples, riesgo obligatorio, recomendaciones y fechas.
-   PDF: generación, texto y páginas, hash, versión concurrente, conservación del archivo anterior.
-   Firma: imagen antes de firma digital, documento alterado, certificado no confiable, PDF de otra auditoría, resultado indeterminado y conservación exacta de bytes.
-   Integración: crear institución → auditoría → objetivos → evaluación → evidencia → hallazgo → recomendación → cierre → informe → firma (si hay material de prueba autorizado).
-   Backup: restaurar BD y archivos en volúmenes separados de prueba, comparar registros y hashes.

Usar Django TestCase y TransactionTestCase cuando corresponda; PostgreSQL en integración. Datos ficticios claramente identificados, sin datos personales reales. Crear `seed_demo` separado de `seed_cobit`, idempotente y deshabilitado en producción salvo autorización explícita.

## 14. Entregables finales exigidos

Repositorio funcional, Dockerfile y compose.yaml, migraciones, catálogo estructural de 40 objetivos e importador de contenido autorizado, datos demo, diagrama ER actualizado, documentación de arquitectura y modelos, pruebas unitarias e integración, README con instalación y comandos, .env.example, guía de uso, guía de backup/restauración, registro de decisiones y progreso. Incluir evidencia real de pruebas y lista de limitaciones. No incluir credenciales ni claves privadas.

## 15. Decisiones propuestas y pendientes

Aprobado por usuario: fases, versiones base, diseño institucional, Windows 11 con Docker, autonomía de pruebas/corrección y todos los entregables; un auditor, COBIT 2019, almacenamiento privado, PDF institucional y dos tipos de firma. Propuestas técnicas sujetas a validación: paleta, código de auditoría, límites de archivos, fórmula ponderada, justificaciones, snapshots, rutas y transiciones detalladas. Pendientes: fuente autorizada del catálogo, criterios específicos, herramienta local de firma y confianza de certificados en Ecuador, canal de recuperación de cuenta, retención de backups, plantilla institucional definitiva. No son bloqueos para fase 00. Este archivo no contiene un proyecto Django ejecutado ni resultados de pruebas; Antigravity debe implementarlos.

## 16. Orden de inicio

Comienza exclusivamente con fase 00. Inspecciona el directorio, presenta plan y supuestos, crea la estructura y entorno reproducible, ejecuta comprobaciones reales y registra resultados. Continúa por fases según las puertas de calidad. Solicita intervención únicamente para bloqueos, secretos, decisiones pendientes que afecten la fase u operaciones fuera de alcance.
