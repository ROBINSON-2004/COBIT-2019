from django.urls import path

from . import views

app_name = "auditores"
urlpatterns = [
    path("perfil/", views.perfil, name="perfil"),
    path("perfil/foto/", views.foto_perfil, name="foto"),
]
