from django.urls import path

from . import views

app_name = "auditorias"
urlpatterns = [
    path("auditorias/tipos/", views.tipos_lista, name="tipos_lista"),
    path("auditorias/tipos/nuevo/", views.tipos_crear, name="tipos_crear"),
    path("auditorias/tipos/<int:pk>/editar/", views.tipos_editar, name="tipos_editar"),
    path("auditorias/tipos/<int:pk>/estado/", views.tipos_cambiar_estado, name="tipos_estado"),
]
