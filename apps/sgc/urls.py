"""Rotas do BI de chamados SGC."""
from django.urls import path

from . import views

app_name = "sgc"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("tabela/", views.tabela, name="tabela"),
    path("solicitantes/", views.solicitantes, name="solicitantes"),
    path("chamado/<int:ocor_id>/", views.chamado, name="chamado"),
    path("exportar.csv", views.exportar, name="exportar"),
    path("sincronizar/", views.sincronizar_view, name="sincronizar"),
]
