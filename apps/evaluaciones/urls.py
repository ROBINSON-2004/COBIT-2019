from django.urls import path

from . import views

app_name = "evaluaciones"
urlpatterns = [
    path("evaluaciones/<int:pk>/", views.detalle, name="detalle"),
    path("evaluaciones/<int:pk>/responder/", views.responder_criterio, name="responder"),
    path("evaluaciones/<int:pk>/criterios/nuevo/", views.agregar_criterio, name="agregar_criterio"),
    path("evaluaciones/<int:pk>/observaciones/", views.guardar_observaciones, name="observaciones"),
    path("evaluaciones/<int:pk>/finalizar/", views.finalizar, name="finalizar"),
    path("evaluaciones/<int:pk>/reabrir/", views.reabrir, name="reabrir"),
    path("auditorias/<int:auditoria_pk>/resultados/", views.resultados_auditoria, name="resultados"),
]
