"""Pruebas de Fase 03: catálogo COBIT 2019, seed_cobit, importación validada y criterios."""

import json
import tempfile
from datetime import date
from io import StringIO
from pathlib import Path

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from apps.cobit.estructura import CONTEO_POR_DOMINIO, codigos_objetivos
from apps.cobit.models import Criterio, DominioCOBIT, ObjetivoCOBIT, PracticaCOBIT
from apps.cobit.services import (
    importar_catalogo_csv,
    importar_catalogo_json,
    sembrar_estructura_cobit,
    verificar_integridad_catalogo,
)
from apps.historial import services as historial
from apps.historial.models import Historial

User = get_user_model()
PASSWORD = "ClaveSegura#2026x"


class SeedCobitTests(TestCase):
    """Comprueba la estructura 5/14/11/6/4, 40 objetivos únicos e idempotencia."""

    def test_seed_cobit_crea_5_dominios_y_40_objetivos_pendientes(self):
        salida = StringIO()
        call_command("seed_cobit", stdout=salida)

        self.assertEqual(DominioCOBIT.objects.count(), 5)
        self.assertEqual(ObjetivoCOBIT.objects.count(), 40)
        self.assertEqual(
            set(ObjetivoCOBIT.objects.values_list("codigo", flat=True)),
            set(codigos_objetivos()),
        )

        resumen = verificar_integridad_catalogo()
        self.assertEqual(resumen["conteos"], CONTEO_POR_DOMINIO)
        self.assertEqual(resumen["pendientes"], 40)
        self.assertTrue(
            all(ObjetivoCOBIT.objects.values_list("pendiente_autorizacion", flat=True))
        )
        self.assertIn("40 objetivos", salida.getvalue())
        self.assertTrue(Historial.objects.filter(accion=historial.SIEMBRA).exists())

    def test_seed_cobit_repetido_es_idempotente_y_preserva_contenido_autorizado(self):
        call_command("seed_cobit", stdout=StringIO())
        objetivo = ObjetivoCOBIT.objects.get(codigo="EDM01")
        objetivo.nombre = "Nombre ficticio autorizado para prueba"
        objetivo.descripcion = "Descripción ficticia autorizada para prueba"
        objetivo.fuente = "Fuente de prueba autorizada"
        objetivo.version = "2019-test"
        objetivo.pendiente_autorizacion = False
        objetivo.save()

        conteo_hist_antes = Historial.objects.filter(accion=historial.SIEMBRA).count()
        call_command("seed_cobit", stdout=StringIO())

        self.assertEqual(DominioCOBIT.objects.count(), 5)
        self.assertEqual(ObjetivoCOBIT.objects.count(), 40)
        self.assertEqual(
            Historial.objects.filter(accion=historial.SIEMBRA).count(),
            conteo_hist_antes,
        )
        objetivo.refresh_from_db()
        self.assertFalse(objetivo.pendiente_autorizacion)
        self.assertEqual(objetivo.nombre, "Nombre ficticio autorizado para prueba")


class ImportacionCobitTests(TestCase):
    """Comprueba importación atómica JSON/CSV validada con fuente, versión y fecha."""

    def setUp(self):
        sembrar_estructura_cobit()
        self.usuario = User.objects.create_user("aud_cobit", password=PASSWORD)

    def test_importar_json_valido_objetivos_y_practicas(self):
        payload = {
            "fuente": "Material institucional autorizado de prueba",
            "version": "1.0-test",
            "fecha": "2026-01-15",
            "objetivos": [
                {
                    "codigo": "EDM01",
                    "nombre": "Objetivo EDM01 autorizado (prueba)",
                    "descripcion": "Descripción autorizada de prueba para EDM01.",
                },
                {
                    "codigo": "APO01",
                    "nombre": "Objetivo APO01 autorizado (prueba)",
                    "descripcion": "Descripción autorizada de prueba para APO01.",
                },
            ],
            "practicas": [
                {
                    "objetivo_codigo": "EDM01",
                    "codigo": "EDM01.01",
                    "nombre": "Práctica ficticia 01",
                    "descripcion": "Detalle de práctica ficticia 01.",
                },
                {
                    "objetivo_codigo": "APO01",
                    "codigo": "APO01.01",
                    "nombre": "Práctica ficticia APO",
                    "descripcion": "Detalle de práctica APO.",
                },
            ],
        }
        resumen = importar_catalogo_json(
            json.dumps(payload).encode("utf-8"),
            usuario=self.usuario,
        )
        self.assertEqual(resumen["objetivos_actualizados"], 2)
        self.assertEqual(resumen["practicas_creadas"], 2)
        self.assertEqual(resumen["practicas_actualizadas"], 0)

        edm01 = ObjetivoCOBIT.objects.get(codigo="EDM01")
        self.assertFalse(edm01.pendiente_autorizacion)
        self.assertEqual(edm01.fuente, "Material institucional autorizado de prueba")
        self.assertEqual(edm01.version, "1.0-test")
        self.assertEqual(edm01.fecha_fuente, date(2026, 1, 15))
        # El resto de objetivos continúa marcado como pendiente
        self.assertEqual(ObjetivoCOBIT.objects.filter(pendiente_autorizacion=True).count(), 38)
        self.assertTrue(Historial.objects.filter(accion=historial.IMPORTACION).exists())

        # Reimportar actualiza sin duplicar prácticas
        payload["practicas"][0]["nombre"] = "Práctica ficticia 01 actualizada"
        resumen2 = importar_catalogo_json(
            json.dumps(payload).encode("utf-8"),
            usuario=self.usuario,
        )
        self.assertEqual(resumen2["practicas_creadas"], 0)
        self.assertEqual(resumen2["practicas_actualizadas"], 2)
        self.assertEqual(PracticaCOBIT.objects.count(), 2)

    def test_importar_csv_objetivos_y_practicas_con_bom(self):
        csv_obj = (
            "\ufeffcodigo,nombre,descripcion\n"
            "MEA01,Objetivo MEA01 prueba,Descripción autorizada MEA01\n"
        ).encode("utf-8")
        res_obj = importar_catalogo_csv(
            csv_obj,
            tipo="objetivos",
            fuente="Fuente CSV de prueba",
            version="2.0",
            fecha_valor="2026-02-10",
            usuario=self.usuario,
        )
        self.assertEqual(res_obj["objetivos_actualizados"], 1)
        mea01 = ObjetivoCOBIT.objects.get(codigo="MEA01")
        self.assertFalse(mea01.pendiente_autorizacion)
        self.assertEqual(mea01.fecha_fuente, date(2026, 2, 10))

        csv_prac = (
            "objetivo_codigo,codigo,nombre,descripcion\n"
            "MEA01,MEA01.01,Práctica CSV prueba,Detalle CSV\n"
        ).encode("utf-8")
        res_prac = importar_catalogo_csv(
            csv_prac,
            tipo="practicas",
            fuente="Fuente CSV de prueba",
            version="2.0",
            fecha_valor="2026-02-10",
            usuario=self.usuario,
        )
        self.assertEqual(res_prac["practicas_creadas"], 1)
        self.assertTrue(PracticaCOBIT.objects.filter(codigo="MEA01.01").exists())

    def test_importacion_invalida_rechazada_de_forma_atomica(self):
        # 1. JSON malformado
        with self.assertRaises(ValidationError):
            importar_catalogo_json(b"{malformado", usuario=self.usuario)

        # 2. Falta metadatos obligatorios
        sin_fuente = {
            "version": "1.0",
            "fecha": "2026-01-01",
            "objetivos": [{"codigo": "EDM01", "nombre": "X", "descripcion": "Y"}],
        }
        with self.assertRaises(ValidationError):
            importar_catalogo_json(json.dumps(sin_fuente).encode("utf-8"), usuario=self.usuario)

        # 3. Segundo registro inválido provoca rollback del primero (atomicidad)
        parcial_invalido = {
            "fuente": "Fuente test",
            "version": "1.0",
            "fecha": "2026-01-01",
            "objetivos": [
                {"codigo": "EDM01", "nombre": "Válido", "descripcion": "Desc"},
                {"codigo": "XYZ99", "nombre": "Inválido", "descripcion": "Desc"},
            ],
        }
        with self.assertRaises(ValidationError):
            importar_catalogo_json(
                json.dumps(parcial_invalido).encode("utf-8"),
                usuario=self.usuario,
            )
        # EDM01 debe seguir pendiente tras rollback
        self.assertTrue(ObjetivoCOBIT.objects.get(codigo="EDM01").pendiente_autorizacion)

        # 4. Código duplicado en el archivo
        duplicado = {
            "fuente": "Fuente test",
            "version": "1.0",
            "fecha": "2026-01-01",
            "objetivos": [
                {"codigo": "EDM01", "nombre": "A", "descripcion": "B"},
                {"codigo": "EDM01", "nombre": "C", "descripcion": "D"},
            ],
        }
        with self.assertRaises(ValidationError):
            importar_catalogo_json(json.dumps(duplicado).encode("utf-8"))

        # 5. Práctica cuyo código no corresponde al objetivo
        practica_cruzada = {
            "fuente": "Fuente test",
            "version": "1.0",
            "fecha": "2026-01-01",
            "practicas": [
                {
                    "objetivo_codigo": "EDM01",
                    "codigo": "APO01.01",
                    "nombre": "Cruzada",
                    "descripcion": "No corresponde",
                }
            ],
        }
        with self.assertRaises(ValidationError):
            importar_catalogo_json(json.dumps(practica_cruzada).encode("utf-8"))

        # 6. CSV con columnas faltantes
        with self.assertRaises(ValidationError):
            importar_catalogo_csv(
                b"codigo,nombre\nEDM01,Sin descripcion\n",
                tipo="objetivos",
                fuente="F",
                version="1",
                fecha_valor="2026-01-01",
            )

    def test_comando_importar_cobit_cli(self):
        payload = {
            "fuente": "CLI autorizada prueba",
            "version": "1.2",
            "fecha": "2026-03-01",
            "objetivos": [
                {"codigo": "DSS01", "nombre": "DSS01 CLI", "descripcion": "Desc CLI"}
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            archivo = Path(tmp) / "catalogo.json"
            archivo.write_text(json.dumps(payload), encoding="utf-8")
            salida = StringIO()
            call_command("importar_cobit", str(archivo), stdout=salida)
            self.assertIn("1 objetivos actualizados", salida.getvalue())

            archivo_csv = Path(tmp) / "practicas.csv"
            archivo_csv.write_text(
                "objetivo_codigo,codigo,nombre,descripcion\nDSS01,DSS01.01,Práctica CLI,Desc\n",
                encoding="utf-8",
            )
            salida_csv = StringIO()
            call_command(
                "importar_cobit",
                str(archivo_csv),
                "--tipo",
                "practicas",
                "--fuente",
                "Fuente CLI CSV",
                "--version-fuente",
                "2.0",
                "--fecha",
                "2026-03-02",
                stdout=salida_csv,
            )
            self.assertIn("1 prácticas creadas", salida_csv.getvalue())

        self.assertFalse(ObjetivoCOBIT.objects.get(codigo="DSS01").pendiente_autorizacion)
        self.assertTrue(PracticaCOBIT.objects.filter(codigo="DSS01.01").exists())
        with self.assertRaises(CommandError):
            call_command("importar_cobit", "/ruta/inexistente.json")


class CriteriosYVistasCobitTests(TestCase):
    """Comprueba vistas protegidas, criterios propios, regla de práctica y no eliminación."""

    def setUp(self):
        sembrar_estructura_cobit()
        self.usuario = User.objects.create_user("aud_vistas", password=PASSWORD)
        self.edm01 = ObjetivoCOBIT.objects.get(codigo="EDM01")
        self.apo01 = ObjetivoCOBIT.objects.get(codigo="APO01")
        self.prac_edm = PracticaCOBIT.objects.create(
            objetivo=self.edm01, codigo="EDM01.01", nombre="Práctica EDM"
        )
        self.prac_apo = PracticaCOBIT.objects.create(
            objetivo=self.apo01, codigo="APO01.01", nombre="Práctica APO"
        )

    def test_acceso_anonimo_redirigido_en_rutas_cobit(self):
        criterio = Criterio.objects.create(
            objetivo=self.edm01, pregunta="Pregunta prueba", origen=Criterio.Origen.PROPIO
        )
        rutas = [
            reverse("cobit:lista"),
            reverse("cobit:importar"),
            reverse("cobit:objetivo_detalle", args=["EDM01"]),
            reverse("cobit:criterio_crear", args=["EDM01"]),
            reverse("cobit:criterio_editar", args=[criterio.pk]),
        ]
        for ruta in rutas:
            resp = self.client.get(ruta)
            self.assertEqual(resp.status_code, 302, ruta)
            self.assertIn("/login/", resp["Location"], ruta)
        self.assertEqual(
            self.client.post(reverse("cobit:criterio_estado", args=[criterio.pk])).status_code,
            302,
        )

    def test_listado_filtros_y_detalle(self):
        self.client.force_login(self.usuario)
        resp = self.client.get(reverse("cobit:lista"))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.context["dominios"]), 5)
        self.assertEqual(len(resp.context["objetivos"]), 40)
        self.assertContains(resp, "Pendiente de fuente autorizada")

        resp_edm = self.client.get(reverse("cobit:lista"), {"dominio": "EDM"})
        self.assertEqual(len(resp_edm.context["objetivos"]), 5)

        resp_q = self.client.get(reverse("cobit:lista"), {"q": "BAI11"})
        self.assertEqual(len(resp_q.context["objetivos"]), 1)

        resp_det = self.client.get(reverse("cobit:objetivo_detalle", args=["edm01"]))
        self.assertEqual(resp_det.status_code, 200)
        self.assertContains(resp_det, "EDM01.01")

    def test_gestion_criterios_propios_y_rechazo_practica_de_otro_objetivo(self):
        self.client.force_login(self.usuario)
        # Crear criterio propio válido
        url_crear = reverse("cobit:criterio_crear", args=["EDM01"])
        resp = self.client.post(
            url_crear,
            {
                "practica": self.prac_edm.pk,
                "pregunta": "¿Existe política aprobada para el marco de gobierno?",
                "descripcion": "Criterio propio para evaluación inicial.",
                "obligatorio": "on",
                "origen": Criterio.Origen.PROPIO,
                "version": "1.0",
            },
        )
        self.assertRedirects(resp, reverse("cobit:objetivo_detalle", args=["EDM01"]))
        criterio = Criterio.objects.get()
        self.assertEqual(criterio.origen, Criterio.Origen.PROPIO)
        self.assertTrue(criterio.obligatorio)

        # Rechazar práctica de APO01 en formulario de EDM01
        resp_cruzado = self.client.post(
            url_crear,
            {
                "practica": self.prac_apo.pk,
                "pregunta": "Criterio con práctica cruzada",
                "origen": Criterio.Origen.PROPIO,
                "version": "1.0",
            },
        )
        self.assertEqual(resp_cruzado.status_code, 200)
        self.assertEqual(Criterio.objects.count(), 1)

        # Rechazar práctica cruzada también a nivel de modelo (full_clean)
        invalido = Criterio(
            objetivo=self.edm01,
            practica=self.prac_apo,
            pregunta="Invalido en modelo",
        )
        with self.assertRaises(ValidationError):
            invalido.full_clean()

        # Editar criterio
        resp_edit = self.client.post(
            reverse("cobit:criterio_editar", args=[criterio.pk]),
            {
                "practica": self.prac_edm.pk,
                "pregunta": "¿Existe política formal y revisada?",
                "descripcion": "Actualizado",
                "obligatorio": "on",
                "origen": Criterio.Origen.PROPIO,
                "version": "1.1",
            },
        )
        self.assertRedirects(resp_edit, reverse("cobit:objetivo_detalle", args=["EDM01"]))
        criterio.refresh_from_db()
        self.assertEqual(criterio.version, "1.1")

        # Desactivar / reactivar solo por POST (sin borrar)
        url_estado = reverse("cobit:criterio_estado", args=[criterio.pk])
        self.assertEqual(self.client.get(url_estado).status_code, 405)
        self.client.post(url_estado)
        criterio.refresh_from_db()
        self.assertFalse(criterio.activo)
        self.client.post(url_estado)
        criterio.refresh_from_db()
        self.assertTrue(criterio.activo)
        self.assertEqual(Criterio.objects.count(), 1)

        # Ningún modelo de catálogo COBIT permite borrado en admin
        for modelo in (DominioCOBIT, ObjetivoCOBIT, PracticaCOBIT, Criterio):
            self.assertFalse(admin.site._registry[modelo].has_delete_permission(None))

    def test_vista_importacion_web_valida_e_invalida(self):
        self.client.force_login(self.usuario)
        url = reverse("cobit:importar")

        # Inválido: extensión incorrecta
        malo = SimpleUploadedFile("datos.txt", b"hola", content_type="text/plain")
        resp_malo = self.client.post(url, {"formato": "json", "archivo": malo})
        self.assertEqual(resp_malo.status_code, 200)
        self.assertContains(resp_malo, ".json")

        # Válido: JSON con 1 objetivo
        datos = {
            "fuente": "Fuente Web prueba",
            "version": "2026.1",
            "fecha": "2026-04-01",
            "objetivos": [
                {"codigo": "BAI01", "nombre": "BAI01 Web", "descripcion": "Desc BAI01"}
            ],
        }
        archivo = SimpleUploadedFile(
            "cobit.json", json.dumps(datos).encode("utf-8"), content_type="application/json"
        )
        resp_ok = self.client.post(url, {"formato": "json", "archivo": archivo})
        self.assertRedirects(resp_ok, reverse("cobit:lista"))
        self.assertFalse(ObjetivoCOBIT.objects.get(codigo="BAI01").pendiente_autorizacion)

    def test_restriccion_sql_codigo_objetivo_y_practica_unica(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            ObjetivoCOBIT.objects.create(
                dominio=self.edm01.dominio, codigo="bad", nombre="X"
            )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PracticaCOBIT.objects.create(
                objetivo=self.edm01, codigo="EDM01.01", nombre="Duplicada"
            )
