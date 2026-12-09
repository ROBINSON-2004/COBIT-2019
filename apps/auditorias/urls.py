from django.urls import path

from . import views

app_name = "auditorias"
urlpatterns = [
    path("auditorias/", views.lista, name="lista"),
    path("auditorias/nueva/", views.crear, name="crear"),
    path("auditorias/<int:pk>/", views.detalle, name="detalle"),
    path("auditorias/<int:pk>/editar/", views.editar, name="editar"),
    path("auditorias/<int:pk>/estado/", views.cambiar_estado, name="cambiar_estado"),
    path("auditorias/<int:pk>/objetivos/", views.objetivos, name="objetivos"),
    path("auditorias/tipos/", views.tipos_lista, name="tipos_lista"),
    path("auditorias/tipos/nuevo/", views.tipos_crear, name="tipos_crear"),
    path("auditorias/tipos/<int:pk>/editar/", views.tipos_editar, name="tipos_editar"),
    path("auditorias/tipos/<int:pk>/estado/", views.tipos_cambiar_estado, name="tipos_estado"),
]
