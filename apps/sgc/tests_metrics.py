"""Testes das métricas do painel SGC (T16-T20)."""
from datetime import date, datetime, timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from apps.sgc.metrics import filtrar_chamados, opcoes_filtros, resumo_dashboard
from apps.sgc.models import Chamado, SyncRun

HOJE = date(2026, 11, 30)


def dt(ano, mes, dia, hora=9):
    return timezone.make_aware(datetime(ano, mes, dia, hora, 0))


class MetricasBase(TestCase):
    def setUp(self):
        self.chamados = {
            1: Chamado.objects.create(
                ocor_id=1, numero="SGC-00001", titulo="Rede lenta no prédio",
                area="Infraestrutura", classificacao="Incidente", produto="Rede",
                andamento="Em atendimento", tecnico_nome="Ana",
                data_abertura=dt(2026, 11, 25), status=Chamado.Status.ABERTO,
            ),
            2: Chamado.objects.create(
                ocor_id=2, numero="SGC-00002", titulo="Wi-Fi sem cobertura",
                area="Redes", classificacao="Incidente", produto="Wi-Fi",
                andamento="Em atendimento", tecnico_nome="Ana",
                data_abertura=dt(2026, 11, 1), status=Chamado.Status.ABERTO,
            ),
            3: Chamado.objects.create(
                ocor_id=3, numero="SGC-00003", titulo="Servidor antigo",
                area="Infraestrutura", classificacao="Melhoria", produto="Servidores",
                andamento="Aguardando solicitante", tecnico_nome="Bruno",
                data_abertura=dt(2026, 9, 1), status=Chamado.Status.ABERTO,
            ),
            4: Chamado.objects.create(
                ocor_id=4, numero="SGC-00004", titulo="Sistema fora do ar",
                area="Sistemas", classificacao="Incidente", produto="Portal",
                andamento="Encerrado", tecnico_nome="Ana",
                data_abertura=dt(2026, 10, 1), data_fim=dt(2026, 10, 11),
                status=Chamado.Status.ENCERRADO,
            ),
            5: Chamado.objects.create(
                ocor_id=5, numero="SGC-00005", titulo="Pedido cancelado",
                area="Redes", classificacao="Requisição", produto="Wi-Fi",
                andamento="Cancelado", tecnico_nome="Bruno",
                data_abertura=dt(2026, 11, 10), data_cancelamento=dt(2026, 11, 12),
                status=Chamado.Status.CANCELADO,
            ),
            6: Chamado.objects.create(
                ocor_id=6, numero="SGC-00006", titulo="Backup concluído",
                area="Infraestrutura", classificacao="Melhoria", produto="Servidores",
                andamento="Encerrado", tecnico_nome="",
                data_abertura=dt(2026, 1, 5), data_fim=dt(2026, 1, 15),
                status=Chamado.Status.ENCERRADO,
            ),
        }


class FiltrosTests(MetricasBase):
    def test_filtra_por_area_classificacao_e_status(self):
        self.assertEqual(filtrar_chamados({"area": "Infraestrutura"}).count(), 3)
        self.assertEqual(filtrar_chamados({"classificacao": "Incidente"}).count(), 3)
        self.assertEqual(filtrar_chamados({"status": "ABERTO"}).count(), 3)

    def test_filtra_por_solicitante_parcial_e_case_insensitive(self):
        self.chamados[1].solicitante_nome = "ARTUR ARAUJO MATOSO"
        self.chamados[1].save(update_fields=["solicitante_nome"])

        self.assertEqual(filtrar_chamados({"solicitante": "artur"}).count(), 1)
        self.assertEqual(filtrar_chamados({"solicitante": "MATOSO"}).count(), 1)
        self.assertEqual(filtrar_chamados({"solicitante": "inexistente"}).count(), 0)

    def test_filtra_por_coluna_canonica_e_outros(self):
        self.assertEqual(filtrar_chamados({"coluna": "concluido"}).count(), 2)
        self.assertEqual(filtrar_chamados({"coluna": "andamento"}).count(), 2)
        self.assertEqual(filtrar_chamados({"coluna": "outros"}).count(), 0)
        self.assertEqual(filtrar_chamados({"coluna": "inexistente"}).count(), 6)

    def test_coluna_combina_com_outros_filtros(self):
        self.assertEqual(
            filtrar_chamados({"coluna": "concluido", "area": "Infraestrutura"}).count(),
            1,
        )

    def test_busca_por_numero_ou_titulo(self):
        self.assertEqual(filtrar_chamados({"q": "SGC-00004"}).count(), 1)
        self.assertEqual(filtrar_chamados({"q": "antigo"}).count(), 1)

    def test_periodo_so_filtra_quando_as_duas_datas_existem(self):
        self.assertEqual(filtrar_chamados({"de": "2026-11-01"}).count(), 6)
        self.assertEqual(
            filtrar_chamados({"de": "2026-11-01", "ate": "2026-11-30"}).count(), 3
        )

    def test_periodo_invalido_e_ignorado_sem_quebrar(self):
        self.assertEqual(filtrar_chamados({"de": "ontem", "ate": "hoje"}).count(), 6)

    def test_opcoes_refletem_dominios_reais_do_banco(self):
        opcoes = opcoes_filtros()
        self.assertIn("Infraestrutura", opcoes["areas"])
        self.assertIn("Redes", opcoes["areas"])
        self.assertIn("Incidente", opcoes["classificacoes"])
        self.assertIn("Portal", opcoes["produtos"])
        self.assertIn("Aguardando solicitante", opcoes["andamentos"])
        self.assertIn("Ana", opcoes["tecnicos"])
        self.assertEqual(opcoes["status"], ["Aberto", "Encerrado", "Cancelado"])


class ResumoTests(MetricasBase):
    def test_kpis_principais(self):
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertEqual(dados["kpis"]["total"], 6)
        self.assertEqual(dados["kpis"]["backlog"], 3)
        self.assertEqual(dados["kpis"]["encerrados"], 2)
        self.assertEqual(dados["kpis"]["cancelados"], 1)
        self.assertAlmostEqual(dados["kpis"]["cancelados_pct"], 16.67, places=2)
        self.assertAlmostEqual(dados["kpis"]["tempo_medio_resolucao"], 10.0, places=2)
        self.assertAlmostEqual(dados["kpis"]["idade_media_backlog"], 41.33, places=2)

    def test_aging_do_backlog(self):
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertEqual(dados["aging"]["valores"], [1, 0, 1, 1])
        self.assertEqual(dados["aging"]["rotulos"], ["≤7 dias", "8–15 dias", "16–30 dias", ">30 dias"])

    def test_serie_mensal_soma_aberturas_e_encerramentos(self):
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertEqual(sum(item["aberturas"] for item in dados["serie_mensal"]), 6)
        self.assertEqual(sum(item["encerramentos"] for item in dados["serie_mensal"]), 2)
        self.assertIn("2026-11", [item["chave"] for item in dados["serie_mensal"]])

    def test_cancelado_com_data_fim_nao_conta_como_encerramento(self):
        cancelado = self.chamados[5]
        cancelado.data_fim = dt(2026, 11, 20)
        cancelado.save(update_fields=["data_fim"])
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertEqual(sum(item["encerramentos"] for item in dados["serie_mensal"]), 2)

    def test_distribuicoes_ordenadas_e_limitadas(self):
        dados = resumo_dashboard({}, hoje=HOJE)
        areas = {item["rotulo"]: item["total"] for item in dados["distribuicoes"]["area"]}
        self.assertEqual(areas["Infraestrutura"], 3)
        self.assertEqual(areas["Redes"], 2)
        self.assertLessEqual(len(dados["distribuicoes"]["produto"]), 10)

    def test_ranking_de_tecnicos_separa_abertos_e_resolvidos(self):
        dados = resumo_dashboard({}, hoje=HOJE)
        ranking = {item["rotulo"]: item for item in dados["tecnicos"]}
        self.assertEqual(ranking["Ana"]["abertos"], 2)
        self.assertEqual(ranking["Ana"]["resolvidos"], 1)
        self.assertEqual(ranking["Bruno"]["abertos"], 1)
        self.assertEqual(ranking["Bruno"]["resolvidos"], 0)

    def test_filtros_afetam_kpis_e_graficos(self):
        dados = resumo_dashboard({"area": "Infraestrutura"}, hoje=HOJE)
        self.assertEqual(dados["kpis"]["total"], 3)
        self.assertEqual(sum(item["aberturas"] for item in dados["serie_mensal"]), 3)

    def test_filtros_ecoa_coluna(self):
        dados = resumo_dashboard({"coluna": "concluido"}, hoje=HOJE)
        self.assertEqual(dados["filtros"]["coluna"], "concluido")
        self.assertEqual(dados["kpis"]["total"], 2)

    def test_estado_stale_por_ttl(self):
        run = SyncRun.objects.create(
            status=SyncRun.Status.OK,
            finalizado_em=timezone.now() - timedelta(minutes=90),
            origem=SyncRun.Origem.COMANDO,
        )
        SyncRun.objects.filter(pk=run.pk).update(
            iniciado_em=timezone.now() - timedelta(minutes=100)
        )
        with override_settings(SGC_STALE_MINUTES=60):
            dados = resumo_dashboard({}, hoje=HOJE)
        self.assertTrue(dados["stale"])
        self.assertGreaterEqual(dados["sync_minutos"], 89)

    def test_sem_sync_marca_stale_e_sem_minutos(self):
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertTrue(dados["stale"])
        self.assertIsNone(dados["sync_minutos"])

    def test_sync_parcial_marca_stale_mesmo_recente(self):
        SyncRun.objects.create(
            status=SyncRun.Status.PARCIAL,
            finalizado_em=timezone.now(),
            origem=SyncRun.Origem.BOTAO,
        )
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertTrue(dados["stale"])
        self.assertEqual(dados["sync_minutos"], 0)

    def test_sync_erro_usa_ultima_ok_para_minutos_e_marca_stale(self):
        ok = SyncRun.objects.create(
            status=SyncRun.Status.OK,
            finalizado_em=timezone.now() - timedelta(minutes=120),
            origem=SyncRun.Origem.COMANDO,
        )
        SyncRun.objects.filter(pk=ok.pk).update(
            iniciado_em=timezone.now() - timedelta(minutes=130)
        )
        erro = SyncRun.objects.create(
            status=SyncRun.Status.ERRO,
            finalizado_em=timezone.now(),
            origem=SyncRun.Origem.BOTAO,
        )
        SyncRun.objects.filter(pk=erro.pk).update(
            iniciado_em=timezone.now() - timedelta(minutes=1)
        )
        dados = resumo_dashboard({}, hoje=HOJE)
        self.assertTrue(dados["stale"])
        self.assertGreaterEqual(dados["sync_minutos"], 119)


class TopDezTests(TestCase):
    def test_produto_limita_a_dez_itens(self):
        for indice in range(12):
            Chamado.objects.create(
                ocor_id=100 + indice,
                numero=f"SGC-{100 + indice}",
                produto=f"Produto {indice:02d}",
                area="Infraestrutura",
                data_abertura=dt(2026, 11, 1),
                status=Chamado.Status.ABERTO,
            )

        dados = resumo_dashboard({}, hoje=HOJE)

        self.assertEqual(len(dados["distribuicoes"]["produto"]), 10)
