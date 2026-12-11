from django.urls import path

from . import views

app_name = "campo"

urlpatterns = [
    path("catalogos/<slug:slug>/", views.catalogo, name="catalogo"),
    path("catalogos/<slug:slug>/nuevo/", views.catalogo_form, name="catalogo_nuevo"),
    path("catalogos/<slug:slug>/<int:pk>/", views.catalogo_form, name="catalogo_editar"),

    path("campo/visitas/", views.visitas, name="visitas"),
    path("campo/visitas/nueva/", views.visita_form, name="visita_nueva"),
    path("campo/visitas/<int:pk>/", views.visita_form, name="visita_editar"),
    path("campo/visitas/<int:pk>/descartar/", views.visita_descartar, name="visita_descartar"),

    path("campo/cortes/", views.cortes, name="cortes"),
    path("campo/cortes/nuevo/", views.corte_nuevo, name="corte_nuevo"),
    path("campo/cortes/<int:pk>/", views.corte_detalle, name="corte"),
    path("campo/cortes/<int:pk>/editar/", views.corte_editar, name="corte_editar"),
    path("campo/cortes/<int:pk>/resultados/", views.corte_resultados, name="corte_resultados"),
    path("campo/cortes/<int:pk>/cancelar/", views.corte_cancelar, name="corte_cancelar"),

    path("campo/cuadrillas-fletes/", views.cuadrillas_fletes, name="cuadrillas_fletes"),
    path("campo/semanas/cerrar/", views.semana_cerrar, name="semana_cerrar"),
    path("campo/semanas/abrir/", views.semana_abrir, name="semana_abrir"),

    path("configuracion/", views.configuracion, name="configuracion"),
]
