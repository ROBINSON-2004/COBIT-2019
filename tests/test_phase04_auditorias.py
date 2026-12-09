"""Pruebas de Fase 04: auditorías, transiciones, snapshots COBIT, integridad PROTECT e historial."""

from datetime import date

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from apps.auditores.models import Auditor
from apps.auditorias import services
from apps.auditorias.models import Auditoria, ObjetivoAuditoria, TipoAuditoria
from apps.cobit.models import ObjetivoCOBIT
from apps.cobit.services import sembrar_estructura_cobit
from apps.historial import services as historial
from apps.historial.models import Historial
from apps.instituciones.models import Institucion

User = get_user_model()
PASSWORD = "ClaveSegura#2026x"


class BaseFase04(TestCase):
    def setUp(self):
        sembrar_estructura_cobit()
        self.usuario = User.objects.create_user("aud_f4", password=PASSWORD)
        self.auditor = Auditor.objects.create(
            usuario=self.usuario,
            nombres="Carlos",
            apellidos="Auditor",
            identificacion="1710001234",
            profesion="Ingeniero en Sistemas",
        )
        self.institucion = Institucion.objects.create(
            tipo=Institucion.Tipo.PUBLICA,
            nombre="Entidad Pública Demo",
            ruc="1760009999001",
            representante="María Ficticia",
            cargo="Directora",
            email="entidad@example.invalid",
            direccion="Quito",
        )
        self.tipo = TipoAuditoria.objects.get(nombre="Seguridad")
        self.edm01 = ObjetivoCOBIT.objects.get(codigo="EDM01")
        self.apo01 = ObjetivoCOBIT.objects.get(codigo="APO01")

    def datos_auditoria(self, **extra):
        datos = {
            "institucion": self.institucion,
            "tipo": self.tipo,
            "area": "Dirección de TI",
            "fecha_inicio": date(2026, 5, 1),
            "fecha_fin": date(2026, 5, 31),
            "objetivo_general": "Evaluar controles generales de TI.",
            "objetivos_especificos": "Revisar gobierno y seguridad de la información.",
            "alcance": "Sistemas centrales y centro de datos.",
            "limitaciones": "Excluye sedes desconectadas.",
        }
        datos.update(extra)
        return datos

    def crear_auditoria_prueba(self, **extra):
        return services.crear_auditoria(self.datos_auditoria(**extra), self.usuario)


class AuditoriaCreacionYFechasTests(BaseFase04):
    def test_crear_auditoria_asigna_codigos_unicos_secuenciales_por_anio(self):
        a1 = self.crear_auditoria_prueba()
        a2 = self.crear_auditoria_prueba()
        a3 = self.crear_auditoria_prueba(
            fecha_inicio=date(2027, 1, 10), fecha_fin=date(2027, 2, 10)
        )
        self.assertEqual(a1.codigo, "AUD-2026-0001")
        self.assertEqual(a2.codigo, "AUD-2026-0002")
        self.assertEqual(a3.codigo, "AUD-2027-0001")
        self.assertEqual(a1.estado, Auditoria.Estado.PLANIFICACION)
        self.assertEqual(a1.institucion, self.institucion)
        self.assertEqual(a1.auditor, self.auditor)
        self.assertTrue(
            Historial.objects.filter(
                accion=historial.CREACION, entidad="Auditoria", identificador=str(a1.pk)
            ).exists()
        )

    def test_requiere_perfil_auditor_activo(self):
        otro_user = User.objects.create_user("sin_perfil", password=PASSWORD)
        with self.assertRaises(ValidationError):
            services.crear_auditoria(self.datos_auditoria(), otro_user)

        self.client.force_login(otro_user)
        resp = self.client.get(reverse("auditorias:crear"))
        self.assertRedirects(resp, reverse("auditores:perfil"))

    def test_rechaza_institucion_o_tipo_inactivos(self):
        self.institucion.activo = False
        self.institucion.save()
        with self.assertRaises(ValidationError):
            self.crear_auditoria_prueba()

        self.institucion.activo = True
        self.institucion.save()
        self.tipo.activo = False
        self.tipo.save()
        with self.assertRaises(ValidationError):
            self.crear_auditoria_prueba()

    def test_rechaza_fecha_fin_anterior_a_inicio_en_servicio_y_sql(self):
        with self.assertRaises(ValidationError):
            self.crear_auditoria_prueba(
                fecha_inicio=date(2026, 6, 15), fecha_fin=date(2026, 6, 10)
            )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Auditoria.objects.create(
                codigo="AUD-2026-9999",
                institucion=self.institucion,
                auditor=self.auditor,
                tipo=self.tipo,
                area="TI",
                objetivo_general="G",
                objetivos_especificos="E",
                alcance="A",
                fecha_inicio=date(2026, 6, 15),
                fecha_fin=date(2026, 6, 1),
            )

    def test_proteccion_referencial_protect(self):
        auditoria = self.crear_auditoria_prueba()
        services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)

        for objeto in (self.institucion, self.tipo, self.auditor, self.edm01):
            with self.assertRaises(ProtectedError):
                objeto.delete()

        self.assertFalse(admin.site._registry[Auditoria].has_delete_permission(None))
        self.assertFalse(admin.site._registry[ObjetivoAuditoria].has_delete_permission(None))


class TransicionesEstadoTests(BaseFase04):
    def test_flujo_completo_planificacion_ejecucion_revision_finalizada(self):
        auditoria = self.crear_auditoria_prueba()

        # No puede pasar a ejecución sin al menos 1 objetivo
        with self.assertRaises(ValidationError):
            services.cambiar_estado_auditoria(auditoria, Auditoria.Estado.EJECUCION, self.usuario)

        # Con 1 objetivo (sin exigir los 40) sí inicia ejecución
        services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        auditoria = services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.EJECUCION, self.usuario
        )
        self.assertEqual(auditoria.estado, Auditoria.Estado.EJECUCION)

        # Pasa a revisión
        auditoria = services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.REVISION, self.usuario
        )
        self.assertEqual(auditoria.estado, Auditoria.Estado.REVISION)

        # REVISION -> EJECUCION exige motivo
        with self.assertRaises(ValidationError):
            services.cambiar_estado_auditoria(
                auditoria, Auditoria.Estado.EJECUCION, self.usuario, motivo=""
            )
        auditoria = services.cambiar_estado_auditoria(
            auditoria,
            Auditoria.Estado.EJECUCION,
            self.usuario,
            motivo="Se requiere completar evidencia adicional en EDM01.",
        )
        self.assertEqual(auditoria.estado, Auditoria.Estado.EJECUCION)
        self.assertTrue(
            Historial.objects.filter(
                accion=historial.CAMBIO_ESTADO,
                entidad="Auditoria",
                detalle__motivo__icontains="evidencia adicional",
            ).exists()
        )

        # Vuelve a revisión, finaliza la evaluación del objetivo y cierra la auditoría
        from apps.evaluaciones.services import finalizar_evaluacion

        auditoria = services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.REVISION, self.usuario
        )
        finalizar_evaluacion(auditoria.objetivos_seleccionados.first().evaluacion, self.usuario)
        auditoria = services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.FINALIZADA, self.usuario
        )
        self.assertEqual(auditoria.estado, Auditoria.Estado.FINALIZADA)
        self.assertFalse(auditoria.es_editable)

        # No editable ni transicionable tras cierre
        with self.assertRaises(ValidationError):
            services.actualizar_auditoria(auditoria, self.datos_auditoria(area="Otra"), self.usuario)
        with self.assertRaises(ValidationError):
            services.cambiar_estado_auditoria(
                auditoria, Auditoria.Estado.EJECUCION, self.usuario, motivo="Reabrir"
            )
        with self.assertRaises(ValidationError):
            services.seleccionar_objetivo(
                auditoria, self.apo01, self.usuario, motivo="Tardío"
            )

    def test_cancelacion_exige_motivo_y_bloquea_transiciones_posteriores(self):
        auditoria = self.crear_auditoria_prueba()
        with self.assertRaises(ValidationError):
            services.cambiar_estado_auditoria(
                auditoria, Auditoria.Estado.CANCELADA, self.usuario, motivo="   "
            )

        auditoria = services.cambiar_estado_auditoria(
            auditoria,
            Auditoria.Estado.CANCELADA,
            self.usuario,
            motivo="Reprogramación institucional formal.",
        )
        self.assertEqual(auditoria.estado, Auditoria.Estado.CANCELADA)
        self.assertEqual(auditoria.motivo_cancelacion, "Reprogramación institucional formal.")
        self.assertFalse(auditoria.es_editable)

        with self.assertRaises(ValidationError):
            services.cambiar_estado_auditoria(auditoria, Auditoria.Estado.PLANIFICACION, self.usuario)

    def test_transiciones_invalidas_rechazadas(self):
        auditoria = self.crear_auditoria_prueba()
        for invalido in (Auditoria.Estado.REVISION, Auditoria.Estado.FINALIZADA, "OTRO"):
            with self.assertRaises(ValidationError):
                services.cambiar_estado_auditoria(auditoria, invalido, self.usuario)


class SeleccionObjetivosYSnapshotsTests(BaseFase04):
    def test_snapshots_preservados_aunque_cambie_catalogo_cobit(self):
        self.edm01.nombre = "Nombre original en catálogo"
        self.edm01.descripcion = "Descripción original en catálogo"
        self.edm01.save()

        auditoria = self.crear_auditoria_prueba()
        sel = services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        self.assertEqual(sel.codigo_snapshot, "EDM01")
        self.assertEqual(sel.nombre_snapshot, "Nombre original en catálogo")
        self.assertEqual(sel.descripcion_snapshot, "Descripción original en catálogo")

        # Cambiar el catálogo COBIT no debe alterar el snapshot de la auditoría
        self.edm01.nombre = "Nombre actualizado posteriormente"
        self.edm01.descripcion = "Descripción nueva"
        self.edm01.save()

        sel.refresh_from_db()
        self.assertEqual(sel.nombre_snapshot, "Nombre original en catálogo")
        self.assertEqual(sel.descripcion_snapshot, "Descripción original en catálogo")

    def test_duplicados_rechazados_en_servicio_y_sql(self):
        auditoria = self.crear_auditoria_prueba()
        services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)

        with self.assertRaises(ValidationError):
            services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)

        with self.assertRaises(IntegrityError), transaction.atomic():
            ObjetivoAuditoria.objects.create(
                auditoria=auditoria,
                objetivo=self.edm01,
                codigo_snapshot="EDM01",
                nombre_snapshot="Dup",
            )

    def test_cambios_de_seleccion_en_planificacion_y_ejecucion(self):
        auditoria = self.crear_auditoria_prueba()
        sel1 = services.seleccionar_objetivo(auditoria, self.edm01, self.usuario)
        sel2 = services.seleccionar_objetivo(auditoria, self.apo01, self.usuario)

        # En planificación se puede retirar sin motivo
        modo = services.quitar_objetivo(auditoria, sel2, self.usuario)
        self.assertEqual(modo, "retirado")
        self.assertEqual(auditoria.objetivos_seleccionados.count(), 1)

        # Pasar a ejecución
        auditoria = services.cambiar_estado_auditoria(
            auditoria, Auditoria.Estado.EJECUCION, self.usuario
        )

        # Agregar en ejecución exige motivo
        with self.assertRaises(ValidationError):
            services.seleccionar_objetivo(auditoria, self.apo01, self.usuario, motivo="")
        sel_apo = services.seleccionar_objetivo(
            auditoria, self.apo01, self.usuario, motivo="Ampliación de alcance aprobada"
        )

        # Excluir en ejecución exige motivo y NO elimina el registro (marca EXCLUIDO)
        with self.assertRaises(ValidationError):
            services.quitar_objetivo(auditoria, sel_apo, self.usuario, motivo="")
        modo_ex = services.quitar_objetivo(
            auditoria, sel_apo, self.usuario, motivo="Fuera de alcance por acta 02"
        )
        self.assertEqual(modo_ex, "excluido")
        sel_apo.refresh_from_db()
        self.assertEqual(sel_apo.estado, ObjetivoAuditoria.Estado.EXCLUIDO)

        # No permite dejar la auditoría en ejecución con 0 objetivos activos
        with self.assertRaises(ValidationError):
            services.quitar_objetivo(
                auditoria, sel1, self.usuario, motivo="Intentar dejar vacía"
            )

        # Reactivar un objetivo excluido reutiliza el mismo registro sin duplicar
        sel_reactivado = services.seleccionar_objetivo(
            auditoria, self.apo01, self.usuario, motivo="Reincorporado por acta 03"
        )
        self.assertEqual(sel_reactivado.pk, sel_apo.pk)
        self.assertEqual(sel_reactivado.estado, ObjetivoAuditoria.Estado.ACTIVO)


class VistasAuditoriasEHistorialTests(BaseFase04):
    def test_acceso_anonimo_redirigido(self):
        auditoria = self.crear_auditoria_prueba()
        rutas = [
            reverse("auditorias:lista"),
            reverse("auditorias:crear"),
            reverse("auditorias:detalle", args=[auditoria.pk]),
            reverse("auditorias:editar", args=[auditoria.pk]),
            reverse("auditorias:objetivos", args=[auditoria.pk]),
            reverse("historial:lista"),
        ]
        for ruta in rutas:
            resp = self.client.get(ruta)
            self.assertEqual(resp.status_code, 302, ruta)
            self.assertIn("/login/", resp["Location"], ruta)

    def test_flujo_web_crear_editar_seleccionar_transicionar_e_historial(self):
        self.client.force_login(self.usuario)

        # Crear vía formulario web
        resp = self.client.post(
            reverse("auditorias:crear"),
            {
                "institucion": self.institucion.pk,
                "tipo": self.tipo.pk,
                "area": "Infraestructura Crítica",
                "fecha_inicio": "2026-07-01",
                "fecha_fin": "2026-07-30",
                "objetivo_general": "Evaluar infraestructura.",
                "objetivos_especificos": "Revisar respaldos y accesos.",
                "alcance": "Centro de cómputo principal.",
                "limitaciones": "",
            },
        )
        auditoria = Auditoria.objects.get()
        self.assertRedirects(resp, reverse("auditorias:detalle", args=[auditoria.pk]))
        self.assertEqual(auditoria.codigo, "AUD-2026-0001")

        # Listado y filtros
        resp_lista = self.client.get(reverse("auditorias:lista"), {"q": "AUD-2026-0001"})
        self.assertContains(resp_lista, "AUD-2026-0001")
        resp_vacio = self.client.get(reverse("auditorias:lista"), {"q": "ZZZ-9999"})
        self.assertContains(resp_vacio, "No se encontraron auditorías")

        # Seleccionar objetivo vía web
        url_obj = reverse("auditorias:objetivos", args=[auditoria.pk])
        resp_sel = self.client.post(
            url_obj, {"accion": "agregar", "objetivo_id": self.edm01.pk}
        )
        self.assertEqual(resp_sel.status_code, 302)
        self.assertEqual(auditoria.objetivos_seleccionados.count(), 1)

        # Transición vía web (solo POST)
        url_est = reverse("auditorias:cambiar_estado", args=[auditoria.pk])
        self.assertEqual(self.client.get(url_est).status_code, 405)
        self.client.post(url_est, {"estado": Auditoria.Estado.EJECUCION})
        auditoria.refresh_from_db()
        self.assertEqual(auditoria.estado, Auditoria.Estado.EJECUCION)

        # Consulta /historial/
        resp_hist = self.client.get(reverse("historial:lista"), {"entidad": "Auditoria"})
        self.assertEqual(resp_hist.status_code, 200)
        self.assertContains(resp_hist, "AUD-2026-0001")
