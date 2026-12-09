from django.urls import path

from . import views

app_name = "cobit"
urlpatterns = [
    path("cobit/", views.lista, name="lista"),
    path("cobit/importar/", views.importar, name="importar"),
    path("cobit/objetivos/<str:codigo>/", views.objetivo_detalle, name="objetivo_detalle"),
    path("cobit/objetivos/<str:codigo>/criterios/nuevo/", views.criterio_crear, name="criterio_crear"),
    path("cobit/criterios/<int:pk>/editar/", views.criterio_editar, name="criterio_editar"),
    path("cobit/criterios/<int:pk>/estado/", views.criterio_cambiar_estado, name="criterio_estado"),
]
