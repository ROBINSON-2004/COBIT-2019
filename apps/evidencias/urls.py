from django.urls import path

from . import views

app_name = "evidencias"
urlpatterns = [
    path("evidencias/", views.lista, name="lista"),
    path("evidencias/nueva/<int:auditoria_pk>/", views.crear, name="crear"),
    path("evidencias/<int:pk>/", views.detalle, name="detalle"),
    path("evidencias/<int:pk>/descargar/", views.descargar, name="descargar"),
]
