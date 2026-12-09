"""Pruebas de Fase 02: instituciones y tipos de auditoría."""

import shutil
import tempfile
from io import BytesIO
from pathlib import Path

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import NoReverseMatch, reverse
from PIL import Image

from apps.auditorias.models import TipoAuditoria
from apps.historial import services as historial
from apps.historial.models import Historial
from apps.instituciones.models import Institucion

User = get_user_model()
PASSWORD = "ClaveSegura#2026x"


def datos_inst(**extra):
    datos = {
        "tipo": "PUBLICA",
        "nombre": "Ministerio de Prueba",
        "ruc": "1760001234001",
        "representante": "Juan Ficticio",
        "cargo": "Director",
        "email": "contacto@example.invalid",
        "telefono": "022222222",
        "direccion": "Av. Ficticia 123",
        "provincia": "Pichincha",
        "ciudad": "Quito",
    }
    datos.update(extra)
    return datos


def crear_inst(n=1, **extra):
    base = datos_inst(**extra)
    base["ruc"] = extra.get("ruc", f"{1700000000000 + n}")
    base["nombre"] = extra.get("nombre", f"Institución {n:02d}")
    base.pop("email", None)
    return Institucion.objects.create(**base)


def png(nombre="logo.png"):
    buf = BytesIO()
    Image.new("RGB", (8, 8), "red").save(buf, "PNG")
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")


class Base(TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        ov = override_settings(PRIVATE_STORAGE_ROOT=Path(self.tmp))
        ov.enable()
        self.addCleanup(ov.disable)
        self.usuario = User.objects.create_user("aud", password=PASSWORD)
        self.client.force_login(self.usuario)


class AccesoTests(TestCase):
    def test_anonimo_redirigido(self):
        i = crear_inst()
        t = TipoAuditoria.objects.first()
        rutas = [
            reverse("instituciones:lista"), reverse("instituciones:crear"),
            reverse("instituciones:detalle", args=[i.pk]), reverse("instituciones:editar", args=[i.pk]),
            reverse("instituciones:desactivar", args=[i.pk]), reverse("instituciones:logo", args=[i.pk]),
            reverse("auditorias:tipos_lista"), reverse("auditorias:tipos_crear"),
            reverse("auditorias:tipos_editar", args=[t.pk]),
        ]
        for ruta in rutas:
            r = self.client.get(ruta)
            self.assertEqual(r.status_code, 302, ruta)
            self.assertIn("/login/", r["Location"], ruta)
        for ruta in (reverse("instituciones:activar", args=[i.pk]),
                     reverse("auditorias:tipos_estado", args=[t.pk])):
            self.assertEqual(self.client.post(ruta).status_code, 302, ruta)
        i.refresh_from_db()
        self.assertTrue(i.activo)


class InstitucionCrudTests(Base):
    def test_crear_institucion_valida(self):
        r = self.client.post(reverse("instituciones:crear"), datos_inst())
        inst = Institucion.objects.get(ruc="1760001234001")
        self.assertRedirects(r, reverse("instituciones:detalle", args=[inst.pk]))
        self.assertTrue(inst.activo)
        self.assertTrue(Historial.objects.filter(
            accion=historial.CREACION, entidad="Institucion", identificador=str(inst.pk)).exists())

    def test_ruc_invalido_rechazado(self):
        for ruc in ("123456789012", "12345678901234", "17600012340AB", "1760001234 01", ""):
            r = self.client.post(reverse("instituciones:crear"), datos_inst(ruc=ruc))
            self.assertEqual(r.status_code, 200, repr(ruc))
        self.assertFalse(Institucion.objects.exists())

    def test_ruc_duplicado_rechazado(self):
        self.client.post(reverse("instituciones:crear"), datos_inst())
        r = self.client.post(reverse("instituciones:crear"), datos_inst(nombre="Otra"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Institucion.objects.count(), 1)

    def test_restriccion_sql_de_ruc(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Institucion.objects.create(**{**datos_inst(ruc="ABC"), "email": ""})

    def test_campos_obligatorios_y_contacto(self):
        for campo in ("tipo", "nombre", "representante", "cargo", "direccion"):
            r = self.client.post(reverse("instituciones:crear"), datos_inst(**{campo: ""}))
            self.assertEqual(r.status_code, 200, campo)
        r = self.client.post(reverse("instituciones:crear"), datos_inst(email="", telefono=""))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "medio de contacto")
        r = self.client.post(reverse("instituciones:crear"), datos_inst(tipo="OTRA"))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Institucion.objects.exists())

    def test_editar_y_historial(self):
        inst = crear_inst()
        datos = datos_inst(ruc=inst.ruc, nombre="Nombre Nuevo")
        r = self.client.post(reverse("instituciones:editar", args=[inst.pk]), datos)
        self.assertRedirects(r, reverse("instituciones:detalle", args=[inst.pk]))
        inst.refresh_from_db()
        self.assertEqual(inst.nombre, "Nombre Nuevo")
        reg = Historial.objects.get(accion=historial.EDICION, entidad="Institucion")
        self.assertIn("nombre", reg.detalle["campos"])

    def test_editar_no_permite_ruc_de_otra(self):
        a, b = crear_inst(1), crear_inst(2)
        r = self.client.post(reverse("instituciones:editar", args=[b.pk]),
                             datos_inst(ruc=a.ruc, nombre=b.nombre))
        self.assertEqual(r.status_code, 200)
        b.refresh_from_db()
        self.assertNotEqual(b.ruc, a.ruc)

    def test_detalle_y_404(self):
        inst = crear_inst()
        self.assertContains(self.client.get(reverse("instituciones:detalle", args=[inst.pk])), inst.ruc)
        self.assertEqual(self.client.get(reverse("instituciones:detalle", args=[99999])).status_code, 404)

    def test_desactivar_requiere_confirmacion_y_reactivar(self):
        inst = crear_inst()
        url = reverse("instituciones:desactivar", args=[inst.pk])
        r = self.client.get(url)
        self.assertContains(r, "Confirmar desactivación")
        inst.refresh_from_db()
        self.assertTrue(inst.activo)
        self.client.post(url)
        inst.refresh_from_db()
        self.assertFalse(inst.activo)
        self.assertEqual(self.client.get(reverse("instituciones:activar", args=[inst.pk])).status_code, 405)
        self.client.post(reverse("instituciones:activar", args=[inst.pk]))
        inst.refresh_from_db()
        self.assertTrue(inst.activo)
        acciones = list(Historial.objects.filter(entidad="Institucion").values_list("accion", flat=True))
        self.assertEqual(sorted(acciones), sorted([historial.DESACTIVACION, historial.REACTIVACION]))

    def test_desactivar_dos_veces_no_duplica_historial(self):
        inst = crear_inst()
        url = reverse("instituciones:desactivar", args=[inst.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(Historial.objects.filter(accion=historial.DESACTIVACION).count(), 1)

    def test_no_se_puede_eliminar(self):
        inst = crear_inst()
        with self.assertRaises(NoReverseMatch):
            reverse("instituciones:eliminar", args=[inst.pk])
        self.assertEqual(self.client.post(f"/instituciones/{inst.pk}/eliminar/").status_code, 404)
        modelo_admin = admin.site._registry[Institucion]
        self.assertFalse(modelo_admin.has_delete_permission(None))
        self.assertFalse(admin.site._registry[TipoAuditoria].has_delete_permission(None))
        self.assertTrue(Institucion.objects.filter(pk=inst.pk).exists())


class InstitucionBusquedaTests(Base):
    def setUp(self):
        super().setUp()
        for n in range(1, 26):
            crear_inst(n)
        crear_inst(30, nombre="Banco Andino", tipo="PRIVADA", ruc="1790000000001", ciudad="Cuenca")
        inactiva = crear_inst(31, nombre="Empresa Cerrada", ruc="1790000000002")
        inactiva.activo = False
        inactiva.save()

    def test_paginacion(self):
        r = self.client.get(reverse("instituciones:lista"))
        self.assertEqual(len(r.context["page_obj"]), 10)
        self.assertEqual(r.context["page_obj"].paginator.num_pages, 3)
        r = self.client.get(reverse("instituciones:lista"), {"page": 3})
        self.assertEqual(len(r.context["page_obj"]), 7)

    def test_busqueda_por_nombre_ruc_y_ciudad(self):
        url = reverse("instituciones:lista")
        self.assertEqual(self.client.get(url, {"q": "andino"}).context["page_obj"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"q": "1790000000001"}).context["page_obj"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"q": "cuenca"}).context["page_obj"].paginator.count, 1)

    def test_filtros_tipo_y_estado(self):
        url = reverse("instituciones:lista")
        self.assertEqual(self.client.get(url, {"tipo": "PRIVADA"}).context["page_obj"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"estado": "inactivas"}).context["page_obj"].paginator.count, 1)
        self.assertEqual(self.client.get(url, {"estado": "activas"}).context["page_obj"].paginator.count, 26)

    def test_estado_vacio(self):
        r = self.client.get(reverse("instituciones:lista"), {"q": "zzzz-inexistente"})
        self.assertContains(r, "No se encontraron instituciones")

    def test_paginacion_conserva_filtros(self):
        r = self.client.get(reverse("instituciones:lista"), {"q": "Institución"})
        self.assertContains(r, "q=Instituci")
        self.assertContains(r, "page=2")

    def test_parametros_invalidos_no_fallan(self):
        r = self.client.get(reverse("instituciones:lista"), {"tipo": "X", "estado": "Y", "page": "abc"})
        self.assertEqual(r.status_code, 200)


class LogoTests(Base):
    def test_logo_privado_y_descarga_autenticada(self):
        self.client.post(reverse("instituciones:crear"), datos_inst(logo=png()))
        inst = Institucion.objects.get()
        self.assertTrue(inst.logo.name.startswith("instituciones/logos/"))
        self.assertNotIn("logo.png", inst.logo.name)
        with self.assertRaises(ValueError):
            inst.logo.url
        r = self.client.get(reverse("instituciones:logo", args=[inst.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertTrue(b"".join(r.streaming_content).startswith(b"\x89PNG"))
        self.assertEqual(Client().get(reverse("instituciones:logo", args=[inst.pk])).status_code, 302)

    def test_logo_invalido_rechazado(self):
        malos = [
            SimpleUploadedFile("x.png", b"<html></html>", "image/png"),
            SimpleUploadedFile("x.svg", b"<svg onload='x'/>", "image/svg+xml"),
            SimpleUploadedFile("x.gif", b"GIF89a", "image/gif"),
        ]
        for archivo in malos:
            r = self.client.post(reverse("instituciones:crear"), datos_inst(logo=archivo))
            self.assertEqual(r.status_code, 200)
        self.assertFalse(Institucion.objects.exists())

    def test_sin_logo_404(self):
        inst = crear_inst()
        self.assertEqual(self.client.get(reverse("instituciones:logo", args=[inst.pk])).status_code, 404)


class TipoAuditoriaTests(Base):
    NOMBRES = {
        "Seguridad", "Infraestructura", "Bases de datos", "Sistemas y aplicaciones", "Redes",
        "Respaldo y continuidad", "Servicios TI", "Gobierno y gestión", "Integral informática",
    }

    def test_tipos_iniciales_cargados_sin_duplicados(self):
        self.assertEqual(set(TipoAuditoria.objects.values_list("nombre", flat=True)), self.NOMBRES)
        self.assertEqual(TipoAuditoria.objects.count(), 9)

    def test_semilla_idempotente(self):
        import importlib
        from django.apps import apps as dj_apps
        mod = importlib.import_module("apps.auditorias.migrations.0002_tipos_iniciales")
        mod.cargar(dj_apps, None)
        mod.cargar(dj_apps, None)
        self.assertEqual(TipoAuditoria.objects.count(), 9)

    def test_crear_y_duplicado_insensible_a_mayusculas(self):
        url = reverse("auditorias:tipos_crear")
        r = self.client.post(url, {"nombre": "Cumplimiento normativo", "descripcion": "x"})
        self.assertRedirects(r, reverse("auditorias:tipos_lista"))
        for dup in ("cumplimiento NORMATIVO", "SEGURIDAD", "  Seguridad  "):
            r = self.client.post(url, {"nombre": dup})
            self.assertEqual(r.status_code, 200, dup)
        self.assertEqual(TipoAuditoria.objects.count(), 10)
        self.assertEqual(self.client.post(url, {"nombre": ""}).status_code, 200)

    def test_restriccion_sql_insensible(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            TipoAuditoria.objects.create(nombre="SEGURIDAD")

    def test_editar_permite_conservar_su_nombre(self):
        t = TipoAuditoria.objects.get(nombre="Redes")
        r = self.client.post(reverse("auditorias:tipos_editar", args=[t.pk]),
                             {"nombre": "Redes", "descripcion": "Redes y comunicaciones"})
        self.assertRedirects(r, reverse("auditorias:tipos_lista"))
        t.refresh_from_db()
        self.assertEqual(t.descripcion, "Redes y comunicaciones")
        otro = TipoAuditoria.objects.get(nombre="Servicios TI")
        r = self.client.post(reverse("auditorias:tipos_editar", args=[otro.pk]), {"nombre": "redes"})
        self.assertEqual(r.status_code, 200)

    def test_desactivar_y_reactivar_conserva_registro(self):
        t = TipoAuditoria.objects.get(nombre="Redes")
        url = reverse("auditorias:tipos_estado", args=[t.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        t.refresh_from_db()
        self.assertFalse(t.activo)
        self.client.post(url)
        t.refresh_from_db()
        self.assertTrue(t.activo)
        self.assertEqual(TipoAuditoria.objects.count(), 9)
        acciones = set(Historial.objects.filter(entidad="TipoAuditoria").values_list("accion", flat=True))
        self.assertEqual(acciones, {historial.DESACTIVACION, historial.REACTIVACION})

    def test_listado_filtros(self):
        TipoAuditoria.objects.filter(nombre="Redes").update(activo=False)
        url = reverse("auditorias:tipos_lista")
        self.assertEqual(len(self.client.get(url).context["tipos"]), 9)
        self.assertEqual(len(self.client.get(url, {"estado": "inactivos"}).context["tipos"]), 1)
        self.assertEqual(len(self.client.get(url, {"estado": "activos"}).context["tipos"]), 8)
        self.assertEqual(len(self.client.get(url, {"q": "datos"}).context["tipos"]), 1)
        self.assertContains(self.client.get(url, {"q": "zzz"}), "No se encontraron tipos")
