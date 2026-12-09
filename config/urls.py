"""Enrutamiento principal de AUDITPRO."""

from django.contrib import admin
from django.contrib.auth.decorators import login_not_required
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import include, path


@login_not_required
def health_check(request):
    """Comprueba estado mínimo de la aplicación y conectividad con PostgreSQL sin exponer secretos."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except DatabaseError:
        return JsonResponse(
            {"status": "error", "database": "unavailable"},
            status=503,
        )
    return JsonResponse({"status": "ok", "database": "ok"}, status=200)


urlpatterns = [
    path("health/", health_check, name="health_check"),
    path("admin/", admin.site.urls),
    path("", include("apps.usuarios.urls")),
    path("", include("apps.auditores.urls")),
    path("", include("apps.instituciones.urls")),
    path("", include("apps.auditorias.urls")),
    path("", include("apps.cobit.urls")),
    path("", include("apps.evaluaciones.urls")),
    path("", include("apps.evidencias.urls")),
    path("", include("apps.historial.urls")),
]
