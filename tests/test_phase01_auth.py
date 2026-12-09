"""Pruebas de Fase 01: autenticación, recuperación, historial y perfil único."""

import re
import shutil
import tempfile
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import ImproperlyConfigured  # noqa: F401
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import NoReverseMatch, reverse
from PIL import Image

from apps.auditores.models import Auditor
from apps.historial import services as historial
from apps.historial.models import Historial

User = get_user_model()
PASSWORD = "ClaveSegura#2026x"


def crear_usuario(username="auditor", email="auditor@example.invalid"):
    return User.objects.create_user(username=username, email=email, password=PASSWORD)


def datos_perfil(**extra):
    datos = {
        "nombres": "Ana",
        "apellidos": "Auditora",
        "email": "ana@example.invalid",
        "identificacion": "0999999999",
        "profesion": "Ingeniera en Sistemas",
        "especialidad": "Seguridad",
        "telefono": "0999999999",
        "direccion": "Quito",
    }
    datos.update(extra)
    return datos


def imagen(formato="PNG", nombre="foto.png"):
    buf = BytesIO()
    Image.new("RGB", (10, 10), "blue").save(buf, formato)
    return SimpleUploadedFile(nombre, buf.getvalue(), content_type="image/png")


class AccesoTests(TestCase):
    def test_anonimo_redirigido_al_login(self):
        for nombre in ("usuarios:inicio", "auditores:perfil", "auditores:foto",
                       "usuarios:password_change"):
            r = self.client.get(reverse(nombre))
            self.assertEqual(r.status_code, 302, nombre)
            self.assertTrue(r["Location"].startswith(reverse("usuarios:login")), nombre)

    def test_rutas_publicas_accesibles(self):
        for nombre in ("usuarios:login", "usuarios:password_reset", "usuarios:password_reset_done"):
            self.assertEqual(self.client.get(reverse(nombre)).status_code, 200, nombre)
        self.assertEqual(self.client.get(reverse("health_check")).status_code, 200)

    def test_no_existe_registro_publico(self):
        for nombre in ("registro", "signup", "register"):
            with self.assertRaises(NoReverseMatch):
                reverse(nombre)
        self.assertEqual(self.client.get("/registro/").status_code, 404)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.usuario = crear_usuario()

    def test_login_valido(self):
        r = self.client.post(reverse("usuarios:login"),
                             {"username": "auditor", "password": PASSWORD})
        self.assertRedirects(r, reverse("usuarios:inicio"), fetch_redirect_response=False)
        self.assertIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("usuarios:inicio")).status_code, 200)

    def test_login_invalido_error_generico_sin_sesion(self):
        r = self.client.post(reverse("usuarios:login"),
                             {"username": "auditor", "password": "incorrecta"})
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        r2 = self.client.post(reverse("usuarios:login"),
                              {"username": "noexiste", "password": "incorrecta"})
        msg1 = [str(e) for e in r.context["form"].non_field_errors()]
        msg2 = [str(e) for e in r2.context["form"].non_field_errors()]
        self.assertTrue(msg1)
        self.assertEqual(msg1, msg2)

    def test_logout_solo_post(self):
        self.client.force_login(self.usuario)
        self.assertEqual(self.client.get(reverse("usuarios:logout")).status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("usuarios:logout"))
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("usuarios:inicio")).status_code, 302)

    def test_csrf_obligatorio_en_login(self):
        c = Client(enforce_csrf_checks=True)
        r = c.post(reverse("usuarios:login"), {"username": "auditor", "password": PASSWORD})
        self.assertEqual(r.status_code, 403)

    def test_cookie_de_sesion_httponly(self):
        self.client.post(reverse("usuarios:login"), {"username": "auditor", "password": PASSWORD})
        self.assertTrue(self.client.cookies["sessionid"]["httponly"])


class CambioPasswordTests(TestCase):
    def test_cambio_de_password(self):
        usuario = crear_usuario()
        self.client.force_login(usuario)
        nueva = "OtraClaveSegura#2027y"
        r = self.client.post(reverse("usuarios:password_change"), {
            "old_password": PASSWORD, "new_password1": nueva, "new_password2": nueva})
        self.assertRedirects(r, reverse("usuarios:password_change_done"))
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password(nueva))
        # la sesión sigue activa tras el cambio
        self.assertEqual(self.client.get(reverse("usuarios:inicio")).status_code, 200)
        self.assertTrue(Historial.objects.filter(accion=historial.CAMBIO_PASSWORD).exists())

    def test_rechaza_password_actual_incorrecta_y_debil(self):
        usuario = crear_usuario()
        self.client.force_login(usuario)
        r = self.client.post(reverse("usuarios:password_change"), {
            "old_password": "mala", "new_password1": "corta", "new_password2": "corta"})
        self.assertEqual(r.status_code, 200)
        usuario.refresh_from_db()
        self.assertTrue(usuario.check_password(PASSWORD))


class RecuperacionTests(TestCase):
    def test_flujo_completo_de_recuperacion(self):
        crear_usuario()
        r = self.client.post(reverse("usuarios:password_reset"), {"email": "auditor@example.invalid"})
        self.assertRedirects(r, reverse("usuarios:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        enlace = re.search(r"https?://[^/\s]+(/recuperar/\S+)", mail.outbox[0].body).group(1)
        r = self.client.get(enlace, follow=True)
        self.assertEqual(r.status_code, 200)
        url_post = r.redirect_chain[-1][0]
        nueva = "ClaveRecuperada#2028z"
        r = self.client.post(url_post, {"new_password1": nueva, "new_password2": nueva})
        self.assertRedirects(r, reverse("usuarios:password_reset_complete"))
        self.assertTrue(User.objects.get(username="auditor").check_password(nueva))
        self.assertTrue(Historial.objects.filter(accion=historial.RECUPERACION_PASSWORD).exists())
        # el enlace no puede reutilizarse
        self.assertContains(Client().get(enlace, follow=True), "no es válido")

    def test_correo_desconocido_misma_respuesta_sin_envio(self):
        crear_usuario()
        r = self.client.post(reverse("usuarios:password_reset"), {"email": "nadie@example.invalid"})
        self.assertRedirects(r, reverse("usuarios:password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    def test_token_invalido(self):
        r = self.client.get(reverse("usuarios:password_reset_confirm",
                                    kwargs={"uidb64": "MQ", "token": "abc-123"}))
        self.assertContains(r, "no es válido")


class HistorialTests(TestCase):
    def test_login_logout_y_fallo_registrados_sin_credenciales(self):
        crear_usuario()
        self.client.post(reverse("usuarios:login"), {"username": "secreto_user", "password": "x"})
        fallo = Historial.objects.get(accion=historial.LOGIN_FALLIDO)
        self.assertIsNone(fallo.usuario)
        self.assertNotIn("secreto_user", str(fallo.detalle))
        self.client.post(reverse("usuarios:login"), {"username": "auditor", "password": PASSWORD})
        self.client.post(reverse("usuarios:logout"))
        acciones = set(Historial.objects.values_list("accion", flat=True))
        self.assertTrue({historial.LOGIN, historial.LOGOUT} <= acciones)

    def test_append_only(self):
        reg = historial.registrar_historial(None, "X", "Y", "1", {"a": 1})
        reg.accion = "Z"
        with self.assertRaises(PermissionError):
            reg.save()
        with self.assertRaises(PermissionError):
            reg.delete()
        with self.assertRaises(PermissionError):
            Historial.objects.all().delete()
        with self.assertRaises(PermissionError):
            Historial.objects.all().update(accion="Q")

    def test_detalle_depurado(self):
        reg = historial.registrar_historial(
            None, "X", "Y", "1", {"password": "abc", "anidado": {"token": "t", "ok": "v"}, "largo": "a" * 2000})
        self.assertEqual(reg.detalle["password"], "***")
        self.assertEqual(reg.detalle["anidado"], {"token": "***", "ok": "v"})
        self.assertLess(len(reg.detalle["largo"]), 600)


class PerfilTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.override = override_settings(PRIVATE_STORAGE_ROOT=Path(self.tmp))
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.usuario = crear_usuario()
        self.client.force_login(self.usuario)

    def test_crear_y_actualizar_perfil(self):
        r = self.client.post(reverse("auditores:perfil"), datos_perfil())
        self.assertRedirects(r, reverse("auditores:perfil"))
        auditor = Auditor.objects.get(usuario=self.usuario)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.email, "ana@example.invalid")
        self.assertEqual(self.usuario.first_name, "Ana")
        self.client.post(reverse("auditores:perfil"), datos_perfil(profesion="Auditora TI"))
        auditor.refresh_from_db()
        self.assertEqual(auditor.profesion, "Auditora TI")
        self.assertEqual(Auditor.objects.count(), 1)
        acciones = list(Historial.objects.filter(entidad="Auditor").values_list("accion", flat=True))
        self.assertEqual(sorted(acciones), [historial.CREACION, historial.EDICION])

    def test_campos_obligatorios(self):
        r = self.client.post(reverse("auditores:perfil"), datos_perfil(nombres="", profesion=""))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Auditor.objects.exists())

    def test_segundo_auditor_rechazado_en_formulario(self):
        self.client.post(reverse("auditores:perfil"), datos_perfil())
        otro = crear_usuario("otro", "otro@example.invalid")
        self.client.force_login(otro)
        r = self.client.post(reverse("auditores:perfil"),
                             datos_perfil(identificacion="0888888888", email="otro@example.invalid"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Auditor.objects.count(), 1)

    def test_segundo_auditor_rechazado_en_bd(self):
        base = dict(nombres="A", apellidos="B", profesion="P")
        Auditor.objects.create(usuario=self.usuario, identificacion="1", **base)
        otro = crear_usuario("otro2", "o2@example.invalid")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Auditor.objects.create(usuario=otro, identificacion="2", **base)

    def test_identificacion_unica_en_formulario(self):
        Auditor.objects.create(usuario=self.usuario, identificacion="0999999999",
                               nombres="A", apellidos="B", profesion="P")
        # mismo usuario edita sin conflicto
        r = self.client.post(reverse("auditores:perfil"), datos_perfil())
        self.assertRedirects(r, reverse("auditores:perfil"))

    def test_foto_valida_se_guarda_privada_y_se_descarga_autenticada(self):
        self.client.post(reverse("auditores:perfil"), datos_perfil(foto=imagen()))
        auditor = Auditor.objects.get(usuario=self.usuario)
        self.assertTrue(auditor.foto.name.startswith("auditores/fotos/"))
        self.assertNotIn("foto.png", auditor.foto.name)  # nombre interno UUID
        with self.assertRaises(ValueError):
            auditor.foto.url
        r = self.client.get(reverse("auditores:foto"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/png")
        self.assertTrue(b"".join(r.streaming_content).startswith(b"\x89PNG"))
        anonimo = Client().get(reverse("auditores:foto"))
        self.assertEqual(anonimo.status_code, 302)

    def test_foto_invalida_rechazada(self):
        casos = {
            "texto_como_png": SimpleUploadedFile("x.png", b"<html>no es imagen</html>", "image/png"),
            "extension_gif": imagen("GIF", "x.gif"),
            "jpeg_como_png": imagen("JPEG", "x.png"),
            "svg": SimpleUploadedFile("x.svg", b"<svg onload='alert(1)'/>", "image/svg+xml"),
        }
        for nombre, archivo in casos.items():
            r = self.client.post(reverse("auditores:perfil"), datos_perfil(foto=archivo))
            self.assertEqual(r.status_code, 200, nombre)
            self.assertFalse(Auditor.objects.exists(), nombre)

    @override_settings(AUDITPRO_MAX_IMAGE_SIZE_MB=0)
    def test_foto_sobre_el_limite_rechazada(self):
        r = self.client.post(reverse("auditores:perfil"), datos_perfil(foto=imagen()))
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Auditor.objects.exists())

    def test_foto_inexistente_404(self):
        self.assertEqual(self.client.get(reverse("auditores:foto")).status_code, 404)


class ProvisionarAuditorTests(TestCase):
    def test_provisiona_con_password_de_entorno(self):
        with self.settings(), override_env("AUDITPRO_ADMIN_PASSWORD", PASSWORD):
            call_command("provisionar_auditor", username="aud1", email="a@example.invalid")
        usuario = User.objects.get(username="aud1")
        self.assertTrue(usuario.check_password(PASSWORD))
        self.assertFalse(usuario.is_superuser)

    def test_rechaza_password_debil(self):
        with override_env("AUDITPRO_ADMIN_PASSWORD", "123"):
            with self.assertRaises(CommandError):
                call_command("provisionar_auditor", username="aud2", email="a@example.invalid")
        self.assertFalse(User.objects.filter(username="aud2").exists())

    def test_rechaza_si_ya_existe_auditor(self):
        u = crear_usuario()
        Auditor.objects.create(usuario=u, identificacion="1", nombres="A", apellidos="B", profesion="P")
        with override_env("AUDITPRO_ADMIN_PASSWORD", PASSWORD):
            with self.assertRaises(CommandError):
                call_command("provisionar_auditor", username="aud3", email="a@example.invalid")


class override_env:
    """Gestor de contexto mínimo para variables de entorno."""

    def __init__(self, clave, valor):
        self.clave, self.valor = clave, valor

    def __enter__(self):
        import os
        self.previo = os.environ.get(self.clave)
        os.environ[self.clave] = self.valor

    def __exit__(self, *exc):
        import os
        if self.previo is None:
            os.environ.pop(self.clave, None)
        else:
            os.environ[self.clave] = self.previo
