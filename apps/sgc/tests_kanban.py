"""Testes do núcleo puro do Kanban SGC (T27, T28 e T32 unitário)."""
from datetime import date, datetime, timedelta

from django.test import TestCase
from django.utils import timezone

from apps.sgc.kanban import (
    COLUNAS,
    agrupar_kanban,
    coluna_de,
    divergente,
    normalizar,
    valores_da_coluna,
)
from apps.sgc.models import Chamado

HOJE = date(2026, 11, 30)


def dt(dia, hora=9):
    return timezone.make_aware(datetime(2026, 11, dia, hora, 0))


def criar(ocor_id, andamento, status=Chamado.Status.ABERTO, abertura=None, fim=None, cancelamento=None):
    return Chamado.objects.create(
        ocor_id=ocor_id,
        numero=f"SGC-{ocor_id:05d}",
        titulo=f"Chamado {ocor_id}",
        area="Infraestrutura",
        classificacao="Incidente",
        tecnico_nome="Ana",
        andamento=andamento,
        status=status,
        data_abertura=abertura or dt(1),
        data_fim=fim,
        data_cancelamento=cancelamento,
    )


class NormalizacaoTests(TestCase):
    def test_normaliza_acento_caixa_espacos_e_none(self):
        self.assertEqual(normalizar("  Concluído  "), "concluido")
        self.assertEqual(normalizar("Concluido"), "concluido")
        self.assertEqual(normalizar("  Em   Atendimento "), "em atendimento")
        self.assertEqual(normalizar("Em análise"), "em analise")
        self.assertEqual(normalizar(None), "")

    def test_coluna_de_mapeia_todos_os_valores_conhecidos(self):
        self.assertEqual(coluna_de("Backlog"), "fila")
        self.assertEqual(coluna_de("Em atendimento"), "andamento")
        self.assertEqual(coluna_de("Em análise"), "andamento")
        self.assertEqual(coluna_de("Aguardando solicitante"), "aguardando")
        self.assertEqual(coluna_de("Parado por questionamento"), "aguardando")
        self.assertEqual(coluna_de("Concluído"), "concluido")
        self.assertEqual(coluna_de("Concluido"), "concluido")
        self.assertEqual(coluna_de("Encerrado"), "concluido")
        self.assertEqual(coluna_de("Cancelado"), "cancelado")
        self.assertEqual(coluna_de("Status novo da API"), "outros")

    def test_colunas_tem_ordem_e_rotulos_canonicos(self):
        self.assertEqual(
            COLUNAS,
            (
                ("fila", "Fila"),
                ("andamento", "Em andamento"),
                ("aguardando", "Aguardando"),
                ("concluido", "Concluído"),
                ("cancelado", "Cancelado"),
                ("outros", "Outros"),
            ),
        )


class ValoresDaColunaTests(TestCase):
    def setUp(self):
        criar(1, "Backlog")
        criar(2, "Em atendimento")
        criar(3, "Em análise")
        criar(4, "Concluído")
        criar(5, "Concluido")
        criar(6, "Encerrado")
        criar(7, "Cancelado")
        criar(8, "Novo status")

    def test_retorna_valores_crus_da_base_por_coluna(self):
        self.assertEqual(valores_da_coluna("concluido"), ["Concluido", "Concluído", "Encerrado"])
        self.assertEqual(valores_da_coluna("andamento"), ["Em análise", "Em atendimento"])
        self.assertEqual(valores_da_coluna("outros"), ["Novo status"])

    def test_slug_inválido_retorna_vazio(self):
        self.assertEqual(valores_da_coluna("inexistente"), [])


class DivergenciaTests(TestCase):
    def test_terminal_aberto_e_ativo_nao_aberto_sao_divergentes(self):
        self.assertTrue(divergente("concluido", Chamado.Status.ABERTO))
        self.assertTrue(divergente("cancelado", Chamado.Status.ABERTO))
        self.assertFalse(divergente("concluido", Chamado.Status.ENCERRADO))
        self.assertFalse(divergente("cancelado", Chamado.Status.CANCELADO))

        self.assertTrue(divergente("fila", Chamado.Status.ENCERRADO))
        self.assertTrue(divergente("andamento", Chamado.Status.CANCELADO))
        self.assertTrue(divergente("aguardando", Chamado.Status.ENCERRADO))
        self.assertFalse(divergente("fila", Chamado.Status.ABERTO))

    def test_outros_nao_e_julgado(self):
        self.assertFalse(divergente("outros", Chamado.Status.ABERTO))
        self.assertFalse(divergente("outros", Chamado.Status.ENCERRADO))


class AgrupamentoTests(TestCase):
    def test_agrupa_totais_ordena_e_limita_cards(self):
        criar(1, "Backlog", abertura=dt(2))
        criar(2, "Backlog", abertura=dt(1))
        criar(3, "Em atendimento", abertura=dt(3))
        criar(4, "Concluído", status=Chamado.Status.ENCERRADO, fim=dt(10))
        criar(5, "Encerrado", status=Chamado.Status.ENCERRADO, fim=dt(20))
        criar(6, "Cancelado", status=Chamado.Status.CANCELADO, cancelamento=dt(15))
        criar(7, "Novo status", abertura=dt(4))

        grupos = agrupar_kanban(Chamado.objects.all(), hoje=HOJE, limite=1)
        por_slug = {grupo["slug"]: grupo for grupo in grupos}

        self.assertEqual([g["slug"] for g in grupos], [
            "fila", "andamento", "aguardando", "concluido", "cancelado", "outros",
        ])
        self.assertEqual(por_slug["fila"]["total"], 2)
        self.assertEqual(por_slug["fila"]["restante"], 1)
        self.assertEqual([c["ocor_id"] for c in por_slug["fila"]["cards"]], [2])
        self.assertFalse(por_slug["fila"]["terminal"])
        self.assertEqual(por_slug["concluido"]["total"], 2)
        self.assertEqual([c["ocor_id"] for c in por_slug["concluido"]["cards"]], [5])
        self.assertTrue(por_slug["concluido"]["terminal"])
        self.assertEqual(por_slug["cancelado"]["total"], 1)
        self.assertEqual(por_slug["outros"]["total"], 1)
        self.assertEqual(por_slug["aguardando"]["total"], 0)

    def test_cards_nao_expoem_pii_e_trazem_aging(self):
        criar(1, "Backlog", abertura=dt(20))
        grupo = agrupar_kanban(Chamado.objects.all(), hoje=HOJE, limite=12)[0]
        card = grupo["cards"][0]

        self.assertEqual(card["dias"], 10)
        self.assertEqual(
            set(card),
            {
                "ocor_id", "numero", "titulo", "area", "classificacao",
                "tecnico_nome", "dias", "data_fim", "data_cancelamento",
                "status", "divergente",
            },
        )
        self.assertNotIn("solicitante_email", card)

    def test_limite_de_doze_e_restante(self):
        for indice in range(15):
            criar(100 + indice, "Backlog", abertura=dt(1) + timedelta(days=indice))
        grupo = agrupar_kanban(Chamado.objects.all(), hoje=HOJE)[0]
        self.assertEqual(grupo["total"], 15)
        self.assertEqual(len(grupo["cards"]), 12)
        self.assertEqual(grupo["restante"], 3)

    def test_coluna_vazia_aparece_sem_outros_quando_nao_ha_desconhecido(self):
        criar(1, "Backlog")
        grupos = agrupar_kanban(Chamado.objects.all(), hoje=HOJE)
        self.assertEqual([g["slug"] for g in grupos], [
            "fila", "andamento", "aguardando", "concluido", "cancelado",
        ])
        self.assertTrue(all(g["total"] == 0 for g in grupos[1:]))

    def test_marca_divergencia_no_card(self):
        criar(1, "Concluído", status=Chamado.Status.ABERTO)
        grupo = next(
            g for g in agrupar_kanban(Chamado.objects.all(), hoje=HOJE)
            if g["slug"] == "concluido"
        )
        self.assertTrue(grupo["cards"][0]["divergente"])

    def test_usa_uma_unica_query_para_agrupar(self):
        criar(1, "Backlog")
        with self.assertNumQueries(1):
            agrupar_kanban(Chamado.objects.all(), hoje=HOJE)
