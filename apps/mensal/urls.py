"""Rotas da Prestação de Contas Mensal EMBRAPII."""
from django.urls import path

from . import views

app_name = "mensal"

urlpatterns = [
    path("abrir/", views.abrir_competencia_mensal, name="abrir_competencia"),
    path("<int:pk>/config/", views.atualizar_config_mensal, name="atualizar_config"),
    path("<int:pk>/previa/salvar/", views.salvar_previa_mensal, name="salvar_previa"),
    path("<int:pk>/previa/<str:codigo>/restaurar/", views.restaurar_indicador_previa, name="restaurar_indicador"),
    path("<int:pk>/kanban/novo/", views.kanban_criar, name="kanban_criar"),
    path("<int:pk>/kanban/<int:item_pk>/editar/", views.kanban_editar, name="kanban_editar"),
    path("<int:pk>/kanban/<int:item_pk>/status/", views.kanban_mover_status, name="kanban_mover_status"),
    path("<int:pk>/kanban/<int:item_pk>/excluir/", views.kanban_excluir, name="kanban_excluir"),
    path("<int:pk>/kanban/sincronizar/", views.kanban_sincronizar, name="kanban_sincronizar"),
    path("<int:pk>/exportar.xlsx", views.exportar_xlsx_mensal, name="exportar_xlsx"),
]
