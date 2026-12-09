from django.urls import path

from . import views

app_name = "instituciones"
urlpatterns = [
    path("instituciones/", views.lista, name="lista"),
    path("instituciones/nueva/", views.crear, name="crear"),
    path("instituciones/<int:pk>/", views.detalle, name="detalle"),
    path("instituciones/<int:pk>/editar/", views.editar, name="editar"),
    path("instituciones/<int:pk>/desactivar/", views.desactivar, name="desactivar"),
    path("instituciones/<int:pk>/activar/", views.activar, name="activar"),
    path("instituciones/<int:pk>/logo/", views.logo, name="logo"),
]
