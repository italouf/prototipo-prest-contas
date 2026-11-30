from django.contrib import admin

from .models import AcompanhamentoMensalEmbrapii, IndicadorMensalEmbrapii, ItemKanbanMensal


@admin.register(AcompanhamentoMensalEmbrapii)
class AcompanhamentoMensalAdmin(admin.ModelAdmin):
    list_display = ("competencia", "centro_competencia", "mes_reuniao", "atualizado_em")
    ordering = ("-competencia",)


@admin.register(IndicadorMensalEmbrapii)
class IndicadorMensalAdmin(admin.ModelAdmin):
    list_display = ("acompanhamento", "codigo", "usar_valor_manual", "valor_manual", "atualizado_em")
    list_filter = ("usar_valor_manual", "codigo")


@admin.register(ItemKanbanMensal)
class ItemKanbanAdmin(admin.ModelAdmin):
    list_display = ("acompanhamento", "eixo", "status", "prioridade", "origem_tipo", "descricao")
    list_filter = ("eixo", "status", "prioridade", "origem_tipo")
    search_fields = ("descricao", "observacoes")
