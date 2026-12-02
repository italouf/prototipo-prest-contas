"""Testes de rotas, RBAC, filtros, CSV, drawer e sincronização manual (T13-T24)."""
from datetime import datetime, timedelta
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.audit.models import AuditLog
from apps.core.permissions import adicionar_grupo, garantir_grupos
from apps.sgc.models import Chamado, SyncRun
from apps.sgc.sync import SyncEmAndamento
from apps.sgc.views import _celula


def criar_chamado(ocor_id=1, **campos):
    dados = {
        "ocor_id": ocor_id,
        "numero": f"SGC-{ocor_id:05d}",
        "titulo": "Chamado de teste",
        "area": "Infraestrutura",
        "classificacao": "Incidente",
        "produto": "Rede",
        "andamento": "Em atendimento",
        "tecnico_nome": "Ana",
        "solicitante_nome": "Pessoa Fictícia",
        "solicitante_email": "pessoa@exemplo.test",
        "po_email": "po@exemplo.test",
        "tecnico_email": "tecnico@exemplo.test",
        "data_abertura": timezone.make_aware(datetime(2026, 11, 20, 9, 0)),
        "status": Chamado.Status.ABERTO,
    }
    dados.update(campos)
    return Chamado.objects.create(**dados)


class SgcViewBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        garantir_grupos()
        cls.master = adicionar_grupo(User.objects.create(username="sgc_master"), "Master")
        cls.admin = adicionar_grupo(User.objects.create(username="sgc_admin"), "Admin")
        cls.auditor = adicionar_grupo(User.objects.create(username="sgc_auditor"), "Auditor")
        cls.lideranca = adicionar_grupo(User.objects.create(username="sgc_lider"), "Lideranca")
        cls.focal = adicionar_grupo(User.objects.create(username="sgc_focal"), "PontoFocal")

    def setUp(self):
        self.chamado = criar_chamado()


class AcessoTests(SgcViewBase):
    def test_rota_exige_login(self):
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/accounts/login/", resposta.url)

    def test_perfil_sem_permissao_recebe_403(self):
        self.client.force_login(self.focal)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertEqual(resposta.status_code, 403)

    def test_gestor_auditor_e_lideranca_veem_o_painel(self):
        for usuario in (self.master, self.admin, self.auditor, self.lideranca):
            self.client.force_login(usuario)
            resposta = self.client.get(reverse("sgc:dashboard"))
            self.assertEqual(resposta.status_code, 200, usuario.username)

    def test_item_da_sidebar_aparece_so_para_perfil_autorizado(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("core:dashboard"))
        self.assertContains(resposta, 'href="/bi/sgc/"')
        self.assertContains(resposta, "Chamados SGC")

        self.client.force_login(self.focal)
        resposta = self.client.get(reverse("core:dashboard"))
        self.assertNotContains(resposta, 'href="/bi/sgc/"')

    def test_item_da_sidebar_fica_ativo_no_painel(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        sidebar = resposta.content.decode().split('data-testid="sidebar"')[1].split("</aside>")[0]
        link = sidebar.split('href="/bi/sgc/"')[1].split("</a>")[0]
        self.assertIn('aria-current="page"', link)


class DashboardTests(SgcViewBase):
    def setUp(self):
        super().setUp()
        criar_chamado(
            ocor_id=2, numero="SGC-00002", area="Redes", titulo="Wi-Fi",
            status=Chamado.Status.ENCERRADO,
            data_fim=timezone.make_aware(datetime(2026, 11, 25, 9, 0)),
        )

    def test_entrega_parcial_quando_htmx(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), HTTP_HX_REQUEST="true")
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, "sgc/_painel.html")
        self.assertNotContains(resposta, "<html")

    def test_filtro_por_area_afeta_kpis_e_tabela(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"area": "Infraestrutura"})
        self.assertEqual(resposta.context["kpis"]["total"], 1)
        self.assertContains(resposta, "SGC-00001")
        self.assertNotContains(resposta, "SGC-00002")

    def test_filtro_incompleto_de_periodo_nao_esconde_dados(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"de": "2026-11-01"})
        self.assertEqual(resposta.context["kpis"]["total"], 2)
        self.assertTrue(resposta.context["filtro_periodo_incompleto"])

    def test_tabela_paginada(self):
        for indice in range(3, 31):
            criar_chamado(ocor_id=indice, numero=f"SGC-{indice:05d}")
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertEqual(len(resposta.context["page_obj"]), 25)
        resposta2 = self.client.get(reverse("sgc:dashboard"), {"page": "2"})
        self.assertEqual(len(resposta2.context["page_obj"]), 5)

    def test_estado_vazio_oferece_sincronizacao_para_gestor(self):
        Chamado.objects.all().delete()
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertContains(resposta, "Nenhum chamado")
        self.assertContains(resposta, "Sincronizar agora")

    def test_banner_parcial_quando_ultimo_run_foi_parcial(self):
        run = SyncRun.objects.create(
            status=SyncRun.Status.PARCIAL,
            finalizado_em=timezone.now(),
            origem=SyncRun.Origem.BOTAO,
        )
        SyncRun.objects.filter(pk=run.pk).update(
            iniciado_em=timezone.now() - timedelta(minutes=1)
        )
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertTrue(resposta.context["stale"])
        self.assertContains(resposta, "sincronização foi parcial")

    def test_banner_erro_quando_ultimo_run_falhou(self):
        run = SyncRun.objects.create(
            status=SyncRun.Status.ERRO,
            finalizado_em=timezone.now(),
            origem=SyncRun.Origem.BOTAO,
        )
        SyncRun.objects.filter(pk=run.pk).update(
            iniciado_em=timezone.now() - timedelta(minutes=1)
        )
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertTrue(resposta.context["stale"])
        self.assertContains(resposta, "última tentativa de sincronização falhou")

    def test_banner_stale_quando_ttl_expira(self):
        run = SyncRun.objects.create(
            status=SyncRun.Status.OK,
            finalizado_em=timezone.now() - timedelta(minutes=120),
            origem=SyncRun.Origem.COMANDO,
        )
        SyncRun.objects.filter(pk=run.pk).update(
            iniciado_em=timezone.now() - timedelta(minutes=130)
        )
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertTrue(resposta.context["stale"])
        self.assertContains(resposta, "desatualizados")


class VisaoKanbanTests(SgcViewBase):
    def test_default_tabela_nao_calcula_kanban(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))

        self.assertEqual(resposta.context["visao"], "tabela")
        self.assertIsNone(resposta.context["kanban"])
        self.assertIsNone(resposta.context["coluna_rotulo"])
        self.assertNotIn("visao=", resposta.context["query_sem_visao"])
        self.assertNotIn("coluna=", resposta.context["query_sem_visao"])

    def test_visao_quadro_inclui_kanban_e_remove_coluna(self):
        criar_chamado(
            ocor_id=9,
            numero="SGC-00009",
            andamento="Concluído",
            status=Chamado.Status.ENCERRADO,
            data_fim=timezone.make_aware(datetime(2026, 11, 25, 9, 0)),
        )
        self.client.force_login(self.master)
        resposta = self.client.get(
            reverse("sgc:dashboard"),
            {"visao": "quadro", "coluna": "andamento", "page": "2"},
        )

        self.assertEqual(resposta.context["visao"], "quadro")
        self.assertEqual(resposta.context["filtros"]["coluna"], "")
        self.assertEqual(resposta.context["kpis"]["total"], 2)
        self.assertEqual(
            [grupo["slug"] for grupo in resposta.context["kanban"]],
            ["fila", "andamento", "aguardando", "concluido", "cancelado"],
        )
        self.assertNotIn("visao=", resposta.context["query_sem_visao"])
        self.assertNotIn("coluna=", resposta.context["query_sem_visao"])
        self.assertNotIn("page=", resposta.context["query_sem_visao"])

    def test_visao_invalida_cai_em_tabela(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"visao": "invalida"})
        self.assertEqual(resposta.context["visao"], "tabela")
        self.assertIsNone(resposta.context["kanban"])

    def test_coluna_na_tabela_filtra_kpis_e_rotulo(self):
        criar_chamado(
            ocor_id=9,
            numero="SGC-00009",
            andamento="Concluído",
            status=Chamado.Status.ENCERRADO,
            data_fim=timezone.make_aware(datetime(2026, 11, 25, 9, 0)),
        )
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"coluna": "concluido"})

        self.assertEqual(resposta.context["kpis"]["total"], 1)
        self.assertEqual(resposta.context["filtros"]["coluna"], "concluido")
        self.assertEqual(resposta.context["coluna_rotulo"], "Concluído")
        self.assertNotIn("coluna=", resposta.context["query_sem_coluna"])

    def test_quadro_renderiza_colunas_toggle_e_sem_drag(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"visao": "quadro"})

        self.assertContains(resposta, 'data-testid="sgc-quadro"')
        self.assertContains(resposta, 'data-testid="sgc-visao-toggle"')
        for rotulo in ("Fila", "Em andamento", "Aguardando", "Concluído", "Cancelado"):
            self.assertContains(resposta, rotulo)
        self.assertNotContains(resposta, 'data-testid="sgc-tabela"')
        self.assertNotContains(resposta, "draggable=")

    def test_tabela_default_renderiza_toggle(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"))
        self.assertContains(resposta, 'data-testid="sgc-tabela"')
        self.assertContains(resposta, 'data-testid="sgc-visao-toggle"')
        self.assertNotContains(resposta, 'data-testid="sgc-quadro"')

    def test_coluna_na_tabela_renderiza_chip(self):
        criar_chamado(
            ocor_id=9,
            numero="SGC-00009",
            andamento="Concluído",
            status=Chamado.Status.ENCERRADO,
            data_fim=timezone.make_aware(datetime(2026, 11, 25, 9, 0)),
        )
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"coluna": "concluido"})
        self.assertContains(resposta, "Coluna: Concluído")
        self.assertContains(resposta, 'name="coluna"')

    def test_quadro_remove_input_de_coluna(self):
        self.client.force_login(self.master)
        resposta = self.client.get(
            reverse("sgc:dashboard"), {"visao": "quadro", "coluna": "concluido"}
        )
        self.assertNotContains(resposta, 'name="coluna"')

    def test_coluna_invalida_e_ignorada(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"coluna": "inexistente"})
        self.assertEqual(resposta.context["kpis"]["total"], 1)
        self.assertIsNone(resposta.context["coluna_rotulo"])

    def test_csv_respeita_coluna(self):
        criar_chamado(
            ocor_id=9,
            numero="SGC-00009",
            andamento="Concluído",
            status=Chamado.Status.ENCERRADO,
            data_fim=timezone.make_aware(datetime(2026, 11, 25, 9, 0)),
        )
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:exportar"), {"coluna": "concluido"})
        conteudo = resposta.content.decode("utf-8-sig")
        self.assertIn("SGC-00009", conteudo)
        self.assertNotIn("SGC-00001", conteudo)


class SolicitantesEndpointTests(SgcViewBase):
    def setUp(self):
        super().setUp()
        criar_chamado(ocor_id=2, solicitante_nome="ARTUR ARAUJO MATOSO")
        criar_chamado(ocor_id=3, solicitante_nome="ARTUR ARAUJO MATOSO")
        criar_chamado(ocor_id=4, solicitante_nome="BEATRIZ FICTICIA")

    def test_endpoint_retorna_nomes_com_contagem_e_sem_email(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:solicitantes"), {"q": "artur"})

        self.assertEqual(resposta.status_code, 200)
        resultados = resposta.json()["resultados"]
        self.assertEqual(len(resultados), 1)
        self.assertEqual(resultados[0]["nome"], "ARTUR ARAUJO MATOSO")
        self.assertEqual(resultados[0]["total"], 2)
        self.assertNotIn("email", resultados[0])

    def test_endpoint_respeita_permissao_de_leitura(self):
        self.client.force_login(self.auditor)
        self.assertEqual(
            self.client.get(reverse("sgc:solicitantes")).status_code, 200
        )
        self.client.force_login(self.focal)
        self.assertEqual(
            self.client.get(reverse("sgc:solicitantes")).status_code, 403
        )

    def test_endpoint_limita_a_doze_nomes(self):
        for indice in range(15):
            criar_chamado(ocor_id=100 + indice, solicitante_nome=f"Pessoa {indice:02d}")
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:solicitantes"))
        self.assertEqual(len(resposta.json()["resultados"]), 12)

    def test_filtro_de_solicitante_no_dashboard(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:dashboard"), {"solicitante": "artur"})
        self.assertEqual(resposta.context["kpis"]["total"], 2)


class DrawerTests(SgcViewBase):
    def test_gestor_ve_emails_no_drawer(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:chamado", args=[self.chamado.ocor_id]))
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "pessoa@exemplo.test")
        self.assertContains(resposta, "tecnico@exemplo.test")

    def test_auditor_ve_drawer_sem_emails(self):
        self.client.force_login(self.auditor)
        resposta = self.client.get(reverse("sgc:chamado", args=[self.chamado.ocor_id]))
        self.assertEqual(resposta.status_code, 200)
        self.assertNotContains(resposta, "pessoa@exemplo.test")
        self.assertNotContains(resposta, "tecnico@exemplo.test")

    def test_perfil_sem_permissao_nao_abre_drawer(self):
        self.client.force_login(self.focal)
        resposta = self.client.get(reverse("sgc:chamado", args=[self.chamado.ocor_id]))
        self.assertEqual(resposta.status_code, 403)


class ExportacaoTests(SgcViewBase):
    def test_csv_respeita_filtros_e_registra_auditoria(self):
        criar_chamado(ocor_id=2, numero="SGC-00002", area="Redes")
        self.client.force_login(self.master)

        resposta = self.client.get(reverse("sgc:exportar"), {"area": "Infraestrutura"})

        self.assertEqual(resposta.status_code, 200)
        self.assertIn("text/csv", resposta["Content-Type"])
        self.assertIn("attachment;", resposta["Content-Disposition"])
        conteudo = resposta.content.decode("utf-8-sig")
        self.assertIn("SGC-00001", conteudo)
        self.assertNotIn("SGC-00002", conteudo)
        self.assertTrue(AuditLog.objects.filter(acao="EXPORTAR_BI_SGC").exists())

    def test_csv_de_auditor_nao_inclui_emails(self):
        self.client.force_login(self.auditor)
        resposta = self.client.get(reverse("sgc:exportar"))
        conteudo = resposta.content.decode("utf-8-sig")
        self.assertNotIn("pessoa@exemplo.test", conteudo)
        self.assertNotIn("tecnico@exemplo.test", conteudo)

    def test_csv_de_gestor_inclui_emails(self):
        self.client.force_login(self.master)
        resposta = self.client.get(reverse("sgc:exportar"))
        conteudo = resposta.content.decode("utf-8-sig")
        self.assertIn("pessoa@exemplo.test", conteudo)

    def test_perfil_sem_permissao_nao_exporta(self):
        self.client.force_login(self.focal)
        resposta = self.client.get(reverse("sgc:exportar"))
        self.assertEqual(resposta.status_code, 403)

    def test_celula_neutraliza_formulas_com_espacos_e_controle(self):
        for valor in ("=1+1", "+1", "-1", "@x", "\t=1+1", "  =1+1", "\r=1+1"):
            with self.subTest(valor=valor):
                self.assertTrue(_celula(valor).startswith("'"))


class SincronizacaoManualTests(SgcViewBase):
    def test_auditor_nao_dispara_sincronizacao(self):
        self.client.force_login(self.auditor)
        with patch("apps.sgc.views.sincronizar") as sincronizar_mock:
            resposta = self.client.post(reverse("sgc:sincronizar"))
        self.assertEqual(resposta.status_code, 403)
        sincronizar_mock.assert_not_called()

    def test_gestor_dispara_sincronizacao_com_origem_botao(self):
        run = SyncRun.objects.create(status=SyncRun.Status.OK, origem=SyncRun.Origem.BOTAO)
        self.client.force_login(self.master)
        with patch("apps.sgc.views.sincronizar", return_value=run) as sincronizar_mock:
            resposta = self.client.post(reverse("sgc:sincronizar"))
        self.assertEqual(resposta.status_code, 302)
        sincronizar_mock.assert_called_once()
        self.assertEqual(sincronizar_mock.call_args.kwargs["origem"], SyncRun.Origem.BOTAO)
        self.assertEqual(sincronizar_mock.call_args.kwargs["usuario"], self.master)

    def test_sincronizacao_htmx_devolve_painel_atualizado(self):
        run = SyncRun.objects.create(
            status=SyncRun.Status.OK,
            origem=SyncRun.Origem.BOTAO,
            registros_upsert=2,
        )
        self.client.force_login(self.master)
        with patch("apps.sgc.views.sincronizar", return_value=run):
            resposta = self.client.post(reverse("sgc:sincronizar"), HTTP_HX_REQUEST="true")
        self.assertEqual(resposta.status_code, 200)
        self.assertTemplateUsed(resposta, "sgc/_painel.html")
        self.assertContains(resposta, "Sincronização concluída")
        self.assertContains(resposta, "2 chamados atualizados")

    def test_sincronizacao_concorrente_avisa_sem_quebrar(self):
        self.client.force_login(self.master)
        with patch("apps.sgc.views.sincronizar", side_effect=SyncEmAndamento("em andamento")):
            resposta = self.client.post(reverse("sgc:sincronizar"), follow=True)
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, "em andamento")
