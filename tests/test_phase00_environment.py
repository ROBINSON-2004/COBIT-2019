"""Pruebas de verificación del entorno reproducible y configuración base (Fase 00)."""

import os
from pathlib import Path
from unittest import mock

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured
from django.db import connection
from django.test import TestCase
from django.urls import reverse

from config.settings.base import get_env


class ConfiguracionBaseTests(TestCase):
    """Comprueba los requisitos técnicos y no funcionales configurados en Fase 00."""

    def test_idioma_y_zona_horaria_ecuador(self):
        self.assertEqual(settings.LANGUAGE_CODE, "es-ec")
        self.assertEqual(settings.TIME_ZONE, "America/Guayaquil")
        self.assertTrue(settings.USE_I18N)
        self.assertTrue(settings.USE_TZ)

    def test_modelo_usuario_y_clave_primaria_por_defecto(self):
        self.assertEqual(settings.AUTH_USER_MODEL, "usuarios.Usuario")
        self.assertEqual(settings.DEFAULT_AUTO_FIELD, "django.db.models.BigAutoField")

    def test_apps_modulares_registradas(self):
        esperadas = {
            "usuarios",
            "auditores",
            "instituciones",
            "cobit",
            "auditorias",
            "evaluaciones",
            "evidencias",
            "hallazgos",
            "informes",
            "firmas",
            "historial",
        }
        registradas = {app_config.label for app_config in apps.get_app_configs()}
        self.assertTrue(esperadas.issubset(registradas))

    def test_almacenamiento_privado_sin_media_publica(self):
        self.assertIsInstance(settings.PRIVATE_STORAGE_ROOT, Path)
        self.assertTrue(settings.PRIVATE_STORAGE_ROOT.is_absolute())
        self.assertTrue(settings.PRIVATE_STORAGE_ROOT.exists())
        self.assertTrue(os.access(settings.PRIVATE_STORAGE_ROOT, os.W_OK))
        # MEDIA_ROOT no debe apuntar al almacenamiento privado ni exponer rutas /media/
        self.assertEqual(str(settings.MEDIA_ROOT), "")
        self.assertNotEqual(str(settings.PRIVATE_STORAGE_ROOT), str(settings.MEDIA_ROOT))
        # Ruta inexistente: 404 también para anónimos (nada se sirve desde /media/).
        anonimo = self.client.get("/media/archivo_privado.pdf")
        self.assertEqual(anonimo.status_code, 404)
        usuario = get_user_model().objects.create_user("u_media", password="ClaveSegura#2026x")
        self.client.force_login(usuario)
        self.assertEqual(self.client.get("/media/archivo_privado.pdf").status_code, 404)

    def test_get_env_falla_claramente_si_falta_variable_obligatoria(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("AUDITPRO_VARIABLE_INEXISTENTE_TEST", None)
            with self.assertRaises(ImproperlyConfigured) as ctx:
                get_env("AUDITPRO_VARIABLE_INEXISTENTE_TEST", required=True)
            self.assertIn("AUDITPRO_VARIABLE_INEXISTENTE_TEST", str(ctx.exception))

    def test_base_de_datos_es_postgresql(self):
        self.assertEqual(connection.vendor, "postgresql")
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            fila = cursor.fetchone()
        self.assertEqual(fila, (1,))

    def test_endpoint_health_responde_ok_sin_exponer_secretos(self):
        respuesta = self.client.get(reverse("health_check"))
        self.assertEqual(respuesta.status_code, 200)
        datos = respuesta.json()
        self.assertEqual(datos, {"status": "ok", "database": "ok"})
        self.assertNotIn(settings.SECRET_KEY, respuesta.content.decode("utf-8"))

    def test_usuario_no_root_en_contenedor(self):
        if hasattr(os, "geteuid"):
            self.assertNotEqual(os.geteuid(), 0)
