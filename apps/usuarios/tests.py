"""Pruebas unitarias de la aplicación usuarios (Fase 00)."""

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone


class UsuarioModelTests(TestCase):
    """Verifica el modelo de usuario personalizado configurado desde la fase 00."""

    def test_auth_user_model_es_usuario(self):
        User = get_user_model()
        self.assertEqual(User._meta.label, "usuarios.Usuario")

    def test_crear_usuario_y_timestamps_con_zona_horaria(self):
        User = get_user_model()
        usuario = User.objects.create_user(
            username="auditor_prueba",
            email="auditor.prueba@example.invalid",
            password="ClaveSeguraPrueba#2026",
            first_name="Ana",
            last_name="Auditora",
        )
        self.assertEqual(str(usuario), "Ana Auditora")
        self.assertTrue(usuario.check_password("ClaveSeguraPrueba#2026"))
        self.assertTrue(timezone.is_aware(usuario.date_joined))
        self.assertTrue(timezone.is_aware(usuario.actualizado_en))

    def test_str_usa_username_si_no_tiene_nombre(self):
        User = get_user_model()
        usuario = User.objects.create_user(
            username="auditor_sin_nombre",
            password="ClaveSeguraPrueba#2026",
        )
        self.assertEqual(str(usuario), "auditor_sin_nombre")

    def test_username_unico(self):
        User = get_user_model()
        User.objects.create_user(
            username="auditor_unico",
            password="ClaveSeguraPrueba#2026",
        )
        with self.assertRaises(IntegrityError):
            User.objects.create_user(
                username="auditor_unico",
                password="OtraClaveSegura#2026",
            )
