"""Pruebas de Fase 05: criterios congelados, fórmula ponderada, evaluaciones y evidencias privadas."""

import hashlib
import shutil
import tempfile
import zipfile
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.auditores.models import Auditor
from apps.auditorias import services as aud_services
from apps.auditorias.models import Auditoria, TipoAuditoria
from apps.cobit.models import Criterio, ObjetivoCOBIT
from apps.cobit.services import sembrar_estructura_cobit
from apps.evaluaciones import services as eval_services
from apps.evaluaciones.models import CriterioAuditoria, Evaluacion, Respuesta
from apps.evidencias import services as ev_services
from apps.evidencias.models import Evidencia
from apps.historial import services as historial
from apps.historial.models import Historial
from apps.instituciones.models import Institucion

User = get_user_model()
PASSWORD = "ClaveSegura#2026x"


def crear_pdf(contenido=b"%PDF-1.4\n%Prueba AUDITPRO\n%%EOF\n", nombre="soporte.pdf"):
    return SimpleUploadedFile(nombre, contenido, content_type="application/pdf")


def crear_png(nombre="captura.png"):
    buf = BytesIO()
    Image.new("RGB", (12, 12), "navy").save(buf, "PNG")
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")


def crear_docx(nombre="acta.docx"):
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", "<w:document/>")
    return SimpleUploadedFile(
        nombre,
        buf.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )


class BaseFase05(TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.override = override_settings(PRIVATE_STORAGE_ROOT=Path(self.tmp))
        self.override.enable()
        self.addCleanup(self.override.disable)

        sembrar_estructura_cobit()
        self.usuario = User.objects.create_user("aud_f5", password=PASSWORD)
        self.auditor = Auditor.objects.create(
            usuario=self.usuario,
            nombres="Laura",
            apellidos="Auditora",
            identificacion="1710005555",
            profesion="Ingeniera en Sistemas",
        )
        self.institucion = Institucion.objects.create(
            tipo=Institucion.Tipo.PRIVADA,
            nombre="Corporación Demo Fase 05",
            ruc="1790005555001",
            representante="Pedro Ficticio",
            cargo="Gerente",
            email="demo5@example.invalid",
            direccion="Quito",
        )
        self.tipo = TipoAuditoria.objects.get(nombre="Seguridad")
        self.edm01 = ObjetivoCOBIT.objects.get(codigo="EDM01")
        self.edm02 = ObjetivoCOBIT.objects.get(codigo="EDM02")
        self.apo01 = ObjetivoCOBIT.objects.get(codigo="APO01")

    def nueva_auditoria(self, area="Seguridad TI"):
        return aud_services.crear_auditoria(
            {
                "institucion": self.institucion,
                "tipo": self.tipo,
                "area": area,
                "fecha_inicio": date(2026, 8, 1),
                "fecha_fin": date(2026, 8, 31),
                "objetivo_general": "Evaluar cumplimiento COBIT.",
                "objetivos_especificos": "Verificar controles clave.",
                "alcance": "Sistemas críticos.",
                "limitaciones": "",
            },
            self.usuario,
        )


class FormulaYAgregacionTests(BaseFase05):
    """Cubre 100%, 0%, parcial exacto de la especificación, denominador cero y agregación por conteos."""

    def test_casos_formula_ponderada_auditpro(self):
        # 100%
        m100 = eval_services.calcular_metricas_desde_conteos(2, 0, 0, 0, 0)
        self.assertEqual(m100["porcentaje_exacto"], Decimal("100"))
        self.assertEqual(m100["porcentaje_texto"], "100.00%")

        # 0%
        m0 = eval_services.calcular_metricas_desde_conteos(0, 0, 2, 0, 0)
        self.assertEqual(m0["porcentaje_exacto"], Decimal("0"))
        self.assertEqual(m0["porcentaje_texto"], "0.00%")

        # Ejemplo exacto de Sección 6: 2 C, 1 P, 1 NC, 1 NA, 1 PEND = 62.50% y 1 pendiente visible
        mej = eval_services.calcular_metricas_desde_conteos(2, 1, 1, 1, 1)
        self.assertEqual(mej["porcentaje_exacto"], Decimal("62.5"))
        self.assertEqual(mej["porcentaje_texto"], "62.50%")
        self.assertEqual(mej["pendiente"], 1)
        self.assertEqual(mej["respondidas"], 5)
        self.assertEqual(mej["total"], 6)

        # Denominador cero (solo NA y PENDIENTE) -> Sin datos, nunca 0.00%
        mzero = eval_services.calcular_metricas_desde_conteos(0, 0, 0, 2, 3)
        self.assertIsNone(mzero["porcentaje_exacto"])
        self.assertEqual(mzero["porcentaje_texto"], "Sin datos")
        self.assertEqual(mzero["pendiente"], 3)

    def test_agregacion_dominio_por_conteo_de_respuestas_no_promedio_simple(self):
        # EDM01: 1 criterio (CUMPLE -> 100%)
        # EDM02: 3 criterios (NO_CUMPLE -> 0%)
        # Promedio simple daría 50.00%, pero por conteo de respuestas debe ser 1/4 = 25.00%!
        Criterio.objects.create(objetivo=self.edm01, pregunta="EDM01 P1", obligatorio=True)
        for i in range(1, 4):
            Criterio.objects.create(objetivo=self.edm02, pregunta=f"EDM02 P{i}", obligatorio=True)

        auditoria = self.nueva_auditoria()
        sel1 = aud_services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        sel2 = aud_services.seleccionar_objetivo(auditoria, self.edm02, self.usuario)

        c_edm01 = sel1.criterios_auditoria.get()
        eval_services.guardar_respuesta(
            sel1.evaluacion, c_edm01, Respuesta.Estado.CUMPLE, usuario=self.usuario
        )
        for c in sel2.criterios_auditoria.all():
            eval_services.guardar_respuesta(
                sel2.evaluacion,
                c,
                Respuesta.Estado.NO_CUMPLE,
                comentario="No existe control implementado.",
                usuario=self.usuario,
            )

        resultados = eval_services.calcular_resultados_auditoria(auditoria)
        self.assertEqual(len(resultados["dominios"]), 1)
        dom_edm = resultados["dominios"][0]
        self.assertEqual(dom_edm["codigo"], "EDM")
        self.assertEqual(dom_edm["metricas"]["porcentaje_texto"], "25.00%")
        self.assertEqual(resultados["global"]["porcentaje_texto"], "25.00%")


class EvaluacionesYReglasTests(BaseFase05):
    def test_seleccion_congela_criterios_y_protege_snapshots(self):
        crit = Criterio.objects.create(
            objetivo=self.edm01,
            pregunta="Pregunta original del catálogo",
            descripcion="Desc original",
            obligatorio=True,
        )
        auditoria = self.nueva_auditoria()
        sel = aud_services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)

        self.assertIsNotNone(sel.evaluacion)
        self.assertEqual(sel.evaluacion.estado, Evaluacion.Estado.BORRADOR)
        self.assertIsNone(sel.evaluacion.porcentaje)
        ca = sel.criterios_auditoria.get()
        self.assertEqual(ca.pregunta_snapshot, "Pregunta original del catálogo")
        self.assertEqual(sel.evaluacion.respuestas.get().estado, Respuesta.Estado.PENDIENTE)

        # Modificar el catálogo COBIT no altera el snapshot congelado
        crit.pregunta = "Pregunta editada luego en catálogo"
        crit.save()
        ca.refresh_from_db()
        self.assertEqual(ca.pregunta_snapshot, "Pregunta original del catálogo")

    def test_rechaza_criterio_de_otro_objetivo_y_exige_justificaciones(self):
        Criterio.objects.create(objetivo=self.edm01, pregunta="P EDM01", obligatorio=True)
        Criterio.objects.create(objetivo=self.apo01, pregunta="P APO01", obligatorio=True)

        auditoria = self.nueva_auditoria()
        sel_edm = aud_services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        sel_apo = aud_services.seleccionar_objetivo(auditoria, self.apo01, self.usuario)

        crit_edm = sel_edm.criterios_auditoria.get()
        crit_apo = sel_apo.criterios_auditoria.get()

        # Criterio de APO01 enviado a evaluación de EDM01 -> rechazado
        with self.assertRaises(ValidationError):
            eval_services.guardar_respuesta(
                sel_edm.evaluacion, crit_apo, Respuesta.Estado.CUMPLE, usuario=self.usuario
            )

        # Validación también a nivel modelo
        invalida = Respuesta(
            evaluacion=sel_edm.evaluacion,
            criterio_auditoria=crit_apo,
            estado=Respuesta.Estado.CUMPLE,
        )
        with self.assertRaises(ValidationError):
            invalida.full_clean()

        # Exigir justificación para PARCIAL, NO_CUMPLE y NO_APLICA
        for estado_req in (
            Respuesta.Estado.PARCIAL,
            Respuesta.Estado.NO_CUMPLE,
            Respuesta.Estado.NO_APLICA,
        ):
            with self.assertRaises(ValidationError):
                eval_services.guardar_respuesta(
                    sel_edm.evaluacion, crit_edm, estado_req, comentario="   ", usuario=self.usuario
                )

    def test_pendientes_obligatorios_bloquean_finalizacion_y_cierre_auditoria(self):
        Criterio.objects.create(objetivo=self.edm01, pregunta="Obligatoria", obligatorio=True)
        Criterio.objects.create(objetivo=self.edm01, pregunta="Opcional", obligatorio=False)

        auditoria = self.nueva_auditoria()
        sel = aud_services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        ev = sel.evaluacion
        crit_obl = sel.criterios_auditoria.get(obligatorio=True)

        # Bloquea finalizar evaluación si obligatorio sigue pendiente
        with self.assertRaises(ValidationError):
            eval_services.finalizar_evaluacion(ev, self.usuario)

        # Pasar a ejecución y revisión sin finalizar evaluación -> cierre bloqueado
        auditoria = aud_services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.EJECUCION, self.usuario
        )
        auditoria = aud_services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.REVISION, self.usuario
        )
        with self.assertRaises(ValidationError):
            aud_services.cerrar_auditoria(auditoria, self.usuario)

        # Responder el obligatorio (dejando el opcional pendiente visible)
        eval_services.guardar_respuesta(
            ev, crit_obl, Respuesta.Estado.CUMPLE, usuario=self.usuario
        )
        ev, metricas = eval_services.finalizar_evaluacion(ev, self.usuario)
        self.assertEqual(ev.estado, Evaluacion.Estado.FINAL)
        self.assertEqual(metricas["porcentaje_texto"], "100.00%")
        self.assertEqual(metricas["pendiente"], 1)

        # Ahora el cierre de auditoría se permite
        auditoria = aud_services.cerrar_auditoria(auditoria, self.usuario)
        self.assertEqual(auditoria.estado, Auditoria.Estado.FINALIZADA)

        # No se puede reabrir evaluación ni responder tras cierre de auditoría
        with self.assertRaises(ValidationError):
            eval_services.reabrir_evaluacion(ev, motivo="Reabrir", usuario=self.usuario)


class EvidenciasSeguridadTests(BaseFase05):
    def test_adjuntar_validar_sha256_y_descarga_protegida(self):
        auditoria = self.nueva_auditoria()
        sel = aud_services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)

        contenido = b"%PDF-1.4\n%Contenido evidencia real\n%%EOF\n"
        esperado_sha = hashlib.sha256(contenido).hexdigest()

        evidencia = ev_services.adjuntar_evidencia(
            auditoria,
            nombre="Política de Gobierno TI",
            descripcion="Documento oficial firmado de políticas.",
            fecha_evidencia=date(2026, 8, 5),
            archivo=crear_pdf(contenido, "politica.pdf"),
            evaluaciones=[sel.evaluacion],
            usuario=self.usuario,
        )

        self.assertEqual(evidencia.sha256, esperado_sha)
        self.assertEqual(evidencia.tipo_mime, "application/pdf")
        self.assertEqual(evidencia.nombre_original, "politica.pdf")
        self.assertNotIn("politica.pdf", evidencia.archivo.name)  # nombre UUID
        with self.assertRaises(ValueError):
            evidencia.archivo.url

        # Descarga anónima rechazada (302 al login)
        url_descarga = reverse("evidencias:descargar", args=[evidencia.pk])
        anon = Client().get(url_descarga)
        self.assertEqual(anon.status_code, 302)
        self.assertIn("/login/", anon["Location"])

        # Descarga autenticada con attachment, nosniff y bytes exactos
        self.client.force_login(self.usuario)
        resp = self.client.get(url_descarga)
        self.assertEqual(resp.status_code, 200)
        self.assertIn("attachment", resp["Content-Disposition"])
        self.assertEqual(resp["X-Content-Type-Options"], "nosniff")
        self.assertEqual(b"".join(resp.streaming_content), contenido)
        self.assertTrue(Historial.objects.filter(accion=historial.DESCARGA_EVIDENCIA).exists())

        # PNG y DOCX válidos también aceptados
        ev_png = ev_services.adjuntar_evidencia(
            auditoria,
            nombre="Captura pantalla",
            descripcion="Evidencia gráfica.",
            fecha_evidencia=date(2026, 8, 6),
            archivo=crear_png(),
            evaluaciones=[sel.evaluacion],
            usuario=self.usuario,
        )
        self.assertEqual(ev_png.tipo_mime, "image/png")

        ev_docx = ev_services.adjuntar_evidencia(
            auditoria,
            nombre="Acta reunión",
            descripcion="Minuta de apertura.",
            fecha_evidencia=date(2026, 8, 6),
            archivo=crear_docx(),
            evaluaciones=[sel.evaluacion],
            usuario=self.usuario,
        )
        self.assertIn("wordprocessingml", ev_docx.tipo_mime)

    def test_rechaza_archivos_maliciosos_invalidos_y_sobre_limite(self):
        auditoria = self.nueva_auditoria()

        archivo_traversal = crear_pdf(nombre="normal.pdf")
        archivo_traversal._name = "../../etc/passwd.pdf"

        archivos_malos = [
            SimpleUploadedFile("pagina.html", b"<html><script>alert(1)</script></html>", "text/html"),
            SimpleUploadedFile("vector.svg", b"<svg onload='alert(1)'/>", "image/svg+xml"),
            SimpleUploadedFile("falso.pdf", b"<html>no soy pdf</html>", "application/pdf"),
            SimpleUploadedFile("falso.png", b"texto plano", "image/png"),
            SimpleUploadedFile("falso.docx", b"no soy zip", "application/octet-stream"),
            SimpleUploadedFile("script.txt", b"<script>alert(1)</script>", "text/plain"),
            SimpleUploadedFile("vacio.pdf", b"", "application/pdf"),
            archivo_traversal,
            SimpleUploadedFile("carpeta\\mal.pdf", b"%PDF-1.4\n%%EOF\n", "application/pdf"),
        ]
        for malo in archivos_malos:
            with self.assertRaises(ValidationError, msg=f"Debió rechazar {malo.name}"):
                ev_services.adjuntar_evidencia(
                    auditoria,
                    nombre="Prueba mala",
                    descripcion="Desc",
                    fecha_evidencia=date(2026, 8, 5),
                    archivo=malo,
                    usuario=self.usuario,
                )

        # Tamaño sobre el límite configurado
        with override_settings(AUDITPRO_MAX_EVIDENCE_SIZE_MB=0):
            with self.assertRaises(ValidationError):
                ev_services.adjuntar_evidencia(
                    auditoria,
                    nombre="Grande",
                    descripcion="Desc",
                    fecha_evidencia=date(2026, 8, 5),
                    archivo=crear_pdf(),
                    usuario=self.usuario,
                )

        self.assertEqual(Evidencia.objects.count(), 0)

    def test_rechaza_vinculo_entre_auditorias_distintas(self):
        aud1 = self.nueva_auditoria(area="Aud 1")
        aud2 = self.nueva_auditoria(area="Aud 2")
        sel1 = aud_services.seleccionar_objetivo(aud1, self.edm01, self.usuario)
        sel2 = aud_services.seleccionar_objetivo(aud2, self.edm01, self.usuario)

        # Al adjuntar evidencia en aud1 vinculando evaluación de aud2 -> rechazado
        with self.assertRaises(ValidationError):
            ev_services.adjuntar_evidencia(
                aud1,
                nombre="Cruzada",
                descripcion="No debe permitirse",
                fecha_evidencia=date(2026, 8, 7),
                archivo=crear_pdf(),
                evaluaciones=[sel2.evaluacion],
                usuario=self.usuario,
            )

        # Al actualizar vínculos de evidencia existente en aud1 hacia aud2 -> rechazado
        evidencia = ev_services.adjuntar_evidencia(
            aud1,
            nombre="Válida Aud 1",
            descripcion="Soporte",
            fecha_evidencia=date(2026, 8, 7),
            archivo=crear_pdf(),
            evaluaciones=[sel1.evaluacion],
            usuario=self.usuario,
        )
        with self.assertRaises(ValidationError):
            ev_services.actualizar_vinculos_evidencia(
                evidencia, [sel2.evaluacion], usuario=self.usuario
            )

        # Admin no permite eliminar modelos de evaluación ni evidencias
        for modelo in (CriterioAuditoria, Evaluacion, Respuesta, Evidencia):
            self.assertFalse(admin.site._registry[modelo].has_delete_permission(None))

    def test_vistas_web_evaluacion_resultados_y_evidencias(self):
        Criterio.objects.create(objetivo=self.edm01, pregunta="Pregunta web", obligatorio=True)
        auditoria = self.nueva_auditoria()
        sel = aud_services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        ev = sel.evaluacion
        crit = sel.criterios_auditoria.get()

        # Rutas protegidas para anónimos
        for url in (
            reverse("evaluaciones:detalle", args=[ev.pk]),
            reverse("evaluaciones:resultados", args=[auditoria.pk]),
            reverse("evidencias:lista"),
            reverse("evidencias:crear", args=[auditoria.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 302, url)

        self.client.force_login(self.usuario)

        # Responder vía web y agregar criterio personalizado
        self.client.post(
            reverse("evaluaciones:responder", args=[ev.pk]),
            {"criterio_auditoria_id": crit.pk, "estado": Respuesta.Estado.CUMPLE, "comentario": ""},
        )
        self.client.post(
            reverse("evaluaciones:agregar_criterio", args=[ev.pk]),
            {"pregunta": "Criterio personalizado web", "descripcion": "", "obligatorio": ""},
        )
        self.assertEqual(sel.criterios_auditoria.count(), 2)

        # Resultados web muestran 100.00% y 1 pendiente
        resp_res = self.client.get(reverse("evaluaciones:resultados", args=[auditoria.pk]))
        self.assertContains(resp_res, "100.00%")
        self.assertContains(resp_res, "Pendientes: 1")

        # Subir evidencia vía web
        resp_ev = self.client.post(
            reverse("evidencias:crear", args=[auditoria.pk]),
            {
                "nombre": "Evidencia Web",
                "descripcion": "Cargada desde formulario.",
                "fecha_evidencia": "2026-08-10",
                "archivo": crear_pdf(),
                "evaluaciones": [ev.pk],
            },
        )
        evidencia = Evidencia.objects.get()
        self.assertRedirects(resp_ev, reverse("evidencias:detalle", args=[evidencia.pk]))
        self.assertContains(self.client.get(reverse("evidencias:lista")), "Evidencia Web")
