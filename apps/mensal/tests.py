"""Testes da Prestação de Contas Mensal EMBRAPII (conciliação, RBAC, Kanban e .xlsx Lossless)."""
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from apps.accountability.models import Acompanhamento, CentroCompetencia
from apps.audit.models import AuditLog
from apps.core.permissions import adicionar_grupo, garantir_grupos
from apps.crm_at.models import Empresa, Oportunidade
from apps.entries.models import BaseOperacional, IndicadorOperacional, LancamentoOperacional
from apps.gestao_at.models import Associado, Plano, Solicitacao
from apps.mensal.catalog import calcular_previsto_parcial
from apps.mensal.importer import importar_base_planilha_mensal
from apps.mensal.models import (
    AcompanhamentoMensalEmbrapii,
    IndicadorMensalEmbrapii,
    ItemKanbanMensal,
)
from apps.mensal.reconciler import (
    calcular_previa_mensal,
    obter_ou_criar_acompanhamento,
    sincronizar_sugestoes_kanban,
)
from apps.mensal.xlsx_exporter import (
    exportar_planilha_mensal_embrapii,
    resolver_template_mensal_path,
    validar_integridade_mensal_xlsx,
)
from apps.periods.models import Periodo
from apps.pillars.models import Pilar

User = get_user_model()


class MensalEmbrapiiBaseTestCase(TestCase):
    def setUp(self):
        garantir_grupos()
        self.master = User.objects.create_user("master_m", "m@quiin.local", "pass123")
        adicionar_grupo(self.master, "Master")
        self.admin = User.objects.create_user("admin_m", "a@quiin.local", "pass123")
        adicionar_grupo(self.admin, "Admin")
        self.auditor = User.objects.create_user("auditor_m", "au@quiin.local", "pass123")
        adicionar_grupo(self.auditor, "Auditor")
        self.focal = User.objects.create_user("focal_m", "f@quiin.local", "pass123")
        adicionar_grupo(self.focal, "PontoFocal")
        self.lideranca = User.objects.create_user("lider_m", "l@quiin.local", "pass123")
        adicionar_grupo(self.lideranca, "Lideranca")

        self.pilares = {}
        for idx, (cod, nome) in enumerate(
            [
                ("PDI", "PDI / FCCT"),
                ("FORMACAO", "FCRH"),
                ("STARTUPS", "ACS"),
                ("INFRA", "Infraestrutura"),
                ("AT", "Associação Tecnológica"),
                ("OUTRASFONTES", "Outras Fontes"),
            ],
            start=1,
        ):
            self.pilares[cod], _ = Pilar.objects.get_or_create(
                codigo=cod,
                defaults={"nome": nome, "ordem": idx, "ativo": True},
            )

        self.centro, _ = CentroCompetencia.objects.get_or_create(
            codigo="quiin-test",
            defaults={"nome": "QuIIN"},
        )
        self.acomp_op = Acompanhamento.objects.create(
            centro=self.centro,
            periodo_referencia="10/2026",
        )
        self.base_op = BaseOperacional.objects.create(
            acompanhamento=self.acomp_op,
            competencia_corte=date(2026, 10, 1),
            confirmado_por=self.master,
            snapshot={
                "totais": {
                    "PDI": {"realizado": "17675109.56", "captado": None},
                    "FORMACAO": {"realizado": "7749636.72", "captado": None},
                    "STARTUPS": {"realizado": "2251069.32", "captado": None},
                    "INFRA": {"realizado": "7299414.35", "captado": None},
                    "AT": {"realizado": "220597.00", "captado": "5616700.00"},
                    "OUTRASFONTES": {"realizado": "242112.00", "captado": "10226768.00"},
                },
                "anuais": {},
                "alvos": {
                    "pilar:AT:realizado": {"valor": "220597.00"},
                    "kpi:PE-01": {"valor": "15", "anos": {"2024": "5", "2025": "10"}},
                    "kpi:PE-03": {"valor": "7", "anos": {"2024": "4", "2025": "3"}},
                    "kpi:PE-05": {"valor": "70", "anos": {"2024": "12", "2025": "58"}},
                    "kpi:PE-06": {"valor": "2", "anos": {"2024": "0", "2025": "2"}},
                    "kpi:PE-07": {"valor": "2107", "anos": {"2024": "466", "2025": "1641"}},
                    "kpi:PE-08": {"valor": "4", "anos": {"2024": "0", "2025": "4"}},
                    "kpi:PE-09": {"valor": "9", "anos": {"2024": "4", "2025": "5"}},
                },
            },
        )
        self.ind_at_real = IndicadorOperacional.objects.create(
            acompanhamento=self.acomp_op,
            pilar=self.pilares["AT"],
            chave="pilar:AT:realizado",
            nome="AT · Realizado",
            base="financeiro",
            tipo="MON",
            unidade="R$",
            alvo="PILAR",
            referencia="AT",
            campo="realizado",
        )
        self.ind_pe01 = IndicadorOperacional.objects.create(
            acompanhamento=self.acomp_op,
            pilar=self.pilares["PDI"],
            chave="kpi:PE-01",
            nome="PE-01",
            base="fisico",
            tipo="QTD",
            unidade="projetos",
            alvo="KPI",
            referencia="PE-01",
            campo="acumulado",
        )
        self.periodo_nov, _ = Periodo.objects.get_or_create(
            competencia=date(2026, 11, 1),
            defaults={"status": "ABERTO"},
        )


class ReconciliacaoPreviasTests(MensalEmbrapiiBaseTestCase):
    def test_previsto_parcial_espelha_formulas_base_de_metas_outubro(self):
        self.assertEqual(calcular_previsto_parcial("IND_02", 10), Decimal("37"))
        self.assertEqual(calcular_previsto_parcial("IND_03", 10), Decimal("62"))
        self.assertEqual(calcular_previsto_parcial("IND_12", 10), Decimal("2900000"))
        self.assertEqual(calcular_previsto_parcial("IND_14", 10), Decimal("6180000"))
        self.assertEqual(calcular_previsto_parcial("IND_15", 10), Decimal("9"))
        self.assertEqual(calcular_previsto_parcial("IND_16", 10), Decimal("6"))
        self.assertEqual(calcular_previsto_parcial("IND_17", 10), Decimal("15"))
        self.assertEqual(calcular_previsto_parcial("IND_18", 10), Decimal("21"))
        self.assertEqual(calcular_previsto_parcial("IND_20_TOTAL", 10), Decimal("442"))

    def test_conciliacao_financeira_e_evolucao_outubro_para_novembro(self):
        acomp_out, _ = obter_ou_criar_acompanhamento(date(2026, 10, 1), usuario=self.master)
        previa_out = calcular_previa_mensal(acomp_out)["linhas_por_codigo"]

        # Em 10/2026, o total da coluna I deve bater ao centavo com o Dashboard
        self.assertEqual(previa_out["IND_06"]["total_i"], Decimal("7299414.35"))
        self.assertEqual(previa_out["IND_10_AFCCT"]["total_i"], Decimal("17675109.56"))
        self.assertEqual(previa_out["IND_10_FCRH"]["total_i"], Decimal("7749636.72"))
        self.assertEqual(previa_out["IND_10_ACS"]["total_i"], Decimal("2251069.32"))
        self.assertEqual(previa_out["IND_10"]["total_i"], Decimal("34975229.95"))
        self.assertEqual(previa_out["IND_13"]["total_i"], Decimal("5616700.00"))
        self.assertEqual(previa_out["IND_14"]["total_i"], Decimal("220597.00"))
        self.assertEqual(previa_out["IND_17"]["total_i"], Decimal("15"))

        # Novo lançamento operacional aprovado em 11/2026 (ex.: +R$ 99.999,99 em AT e +1 projeto em PE-01)
        LancamentoOperacional.objects.create(
            indicador=self.ind_at_real,
            periodo=self.periodo_nov,
            valor=Decimal("320596.99"),
            valor_base=Decimal("220597.00"),
            base_versao=1,
            status="APROVADO",
            versao=1,
            criado_por=self.master,
        )
        LancamentoOperacional.objects.create(
            indicador=self.ind_pe01,
            periodo=self.periodo_nov,
            valor=Decimal("16"),
            valor_base=Decimal("15"),
            base_versao=1,
            status="APROVADO",
            versao=1,
            criado_por=self.master,
        )

        # Outubro permanece inalterado (respeita limite da competência!)
        previa_out_recheck = calcular_previa_mensal(acomp_out)["linhas_por_codigo"]
        self.assertEqual(previa_out_recheck["IND_14"]["total_i"], Decimal("220597.00"))
        self.assertEqual(previa_out_recheck["IND_17"]["total_i"], Decimal("15"))

        # Novembro reflete automaticamente os valores homologados em 11/2026
        acomp_nov, criado = obter_ou_criar_acompanhamento(date(2026, 11, 1), usuario=self.master)
        self.assertTrue(criado)
        self.assertEqual(acomp_nov.mes_reuniao, 12)
        previa_nov = calcular_previa_mensal(acomp_nov)["linhas_por_codigo"]
        self.assertEqual(previa_nov["IND_14"]["total_i"], Decimal("320596.99"))
        self.assertEqual(previa_nov["IND_14"]["valor_h"], Decimal("157373.95"))
        self.assertEqual(previa_nov["IND_17"]["total_i"], Decimal("16"))
        self.assertEqual(previa_nov["IND_17"]["valor_h"], Decimal("1"))


class ImportacaoHerancaESincronizacaoTests(MensalEmbrapiiBaseTestCase):
    def test_importar_outubro_2026_herdar_novembro_e_sincronizar_crm(self):
        # Isola CRM e Associados de eventuais dados de demonstração de migrations
        Oportunidade.objects.all().delete()
        Empresa.objects.all().delete()
        Solicitacao.objects.all().delete()
        Associado.objects.all().delete()

        res = importar_base_planilha_mensal(usuario=self.master)
        self.assertEqual(res["kanban_importados"], 97)

        acomp_out = AcompanhamentoMensalEmbrapii.objects.get(competencia=date(2026, 10, 1))
        self.assertEqual(acomp_out.itens_kanban.count(), 97)

        # Herança automática ao criar Novembro/2026
        acomp_nov, criado = obter_ou_criar_acompanhamento(date(2026, 11, 1), usuario=self.master, herdar=True)
        self.assertTrue(criado)
        self.assertEqual(acomp_nov.itens_kanban.count(), 97)

        # Sincronização com CRM e Associados (não duplica EMBRAER já existente, adiciona nova empresa)
        emp_dup = Empresa.objects.create(nome="EMBRAER", cnpj="07.689.002/0001-89")
        emp_nova = Empresa.objects.create(nome="Quantum Nova Tech", cnpj="12.345.678/0001-90")
        Oportunidade.objects.create(empresa=emp_dup, fase="NEGOCIACAO", valor_previsto=Decimal("100000"))
        Oportunidade.objects.create(empresa=emp_nova, fase="PROSPECCAO", valor_previsto=Decimal("250000"))
        plano, _ = Plano.objects.get_or_create(
            nome="Ouro",
            defaults={"valor_anual": Decimal("100000.00"), "ordem": 1},
        )
        Associado.objects.create(
            nome="Empresa Associada Nova",
            tipo="Empresa",
            plano=plano,
            inicio_vigencia=date(2026, 1, 1),
            fim_vigencia=date(2026, 12, 31),
        )

        sync1 = sincronizar_sugestoes_kanban(acomp_nov, usuario=self.master)
        self.assertEqual(sync1["crm"], 1)  # Apenas Quantum Nova Tech (EMBRAER deduplicada!)
        self.assertEqual(sync1["associados"], 1)
        self.assertEqual(acomp_nov.itens_kanban.count(), 99)

        # Segunda sincronização deve ser 100% idempotente
        sync2 = sincronizar_sugestoes_kanban(acomp_nov, usuario=self.master)
        self.assertEqual(sync2["total"], 0)


class ExportacaoXlsxLosslessTests(MensalEmbrapiiBaseTestCase):
    def test_exportacao_lossless_preserva_ooxml_e_atualiza_celulas(self):
        importar_base_planilha_mensal(usuario=self.master)
        acomp_nov, _ = obter_ou_criar_acompanhamento(date(2026, 11, 1), usuario=self.master, herdar=True)
        IndicadorMensalEmbrapii.objects.update_or_create(
            acompanhamento=acomp_nov,
            codigo="IND_01",
            defaults={"valor_manual": Decimal("8"), "usar_valor_manual": True, "observacao": "Obs teste Nov"},
        )
        ItemKanbanMensal.objects.create(
            acompanhamento=acomp_nov,
            eixo="Plano de Ação",
            descricao="Ação de teste Novembro",
            status="Em execução",
            prioridade="Alta",
            observacoes="Observação Kanban",
            ordem=999,
        )

        filename, payload = exportar_planilha_mensal_embrapii(acomp_nov)
        self.assertIn("2026_11_NOVEMBRO", filename)

        template_path = resolver_template_mensal_path()
        relatorio = validar_integridade_mensal_xlsx(template_path, payload)
        self.assertEqual(relatorio["sheets_checked"], 4)
        self.assertTrue(relatorio["table_preserved"])
        self.assertTrue(relatorio["comments_preserved"])
        self.assertGreater(relatorio["formulas_preserved"], 100)

        # Valida células escritas via openpyxl
        wb = load_workbook(BytesIO(payload), data_only=False)
        ws_p = wb["Prévia mensal"]
        self.assertEqual(ws_p["B3"].value, "QuIIN")
        self.assertEqual(ws_p["B6"].value, 2026)
        self.assertEqual(ws_p["D6"].value, 12)
        self.assertEqual(ws_p["D9"].value, 11)
        self.assertEqual(ws_p["H14"].value, 8)
        self.assertEqual(ws_p["N14"].value, "Obs teste Nov")
        # Fórmulas nativas H22 e H23 intactas
        self.assertEqual(ws_p["H22"].value, "=H30/H23")
        self.assertEqual(ws_p["H23"].value, "=H24+H25+H26+H19")
        # AFCCT (H24) conciliado com Dashboard
        self.assertAlmostEqual(float(ws_p["H24"].value), 5272520.10, places=2)

        ws_k = wb["Kanban Estratégico"]
        self.assertEqual(ws_k.cell(12 + 97, 2).value, "Plano de Ação")
        self.assertEqual(ws_k.cell(12 + 97, 3).value, "Ação de teste Novembro")
        self.assertEqual(ws_k.cell(12 + 97, 4).value, "Em execução")
        self.assertEqual(ws_k.cell(12 + 97, 9).value, "Observação Kanban")
        wb.close()


class MensalRBACAndViewsTests(MensalEmbrapiiBaseTestCase):
    def setUp(self):
        super().setUp()
        importar_base_planilha_mensal(usuario=self.master)
        self.acomp = AcompanhamentoMensalEmbrapii.objects.get(competencia=date(2026, 10, 1))
        self.item = self.acomp.itens_kanban.first()

    def test_download_xlsx_restrito_a_master_admin_e_auditor(self):
        url = reverse("mensal:exportar_xlsx", args=[self.acomp.pk])

        for user in (self.master, self.admin, self.auditor):
            self.client.force_login(user)
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Falha para {user.username}")
            self.assertIn("spreadsheetml.sheet", resp["Content-Type"])

        for user in (self.focal, self.lideranca):
            self.client.force_login(user)
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 403, f"Deveria bloquear {user.username}")

    def test_edicao_e_kanban_restritos_exclusivamente_a_master_e_admin(self):
        rotas_post = [
            (reverse("mensal:abrir_competencia"), {"mes_novo": "2026-12"}),
            (reverse("mensal:atualizar_config", args=[self.acomp.pk]), {"mes_reuniao": "11"}),
            (reverse("mensal:salvar_previa", args=[self.acomp.pk]), {"val_IND_01": "9"}),
            (reverse("mensal:restaurar_indicador", args=[self.acomp.pk, "IND_01"]), {}),
            (
                reverse("mensal:kanban_criar", args=[self.acomp.pk]),
                {"eixo": "PEO-CC", "descricao": "Teste", "status": "Backlog", "prioridade": "Alta"},
            ),
            (
                reverse("mensal:kanban_mover_status", args=[self.acomp.pk, self.item.pk]),
                {"status": "Concluído"},
            ),
            (reverse("mensal:kanban_sincronizar", args=[self.acomp.pk]), {}),
            (reverse("mensal:kanban_excluir", args=[self.acomp.pk, self.item.pk]), {}),
        ]

        # Auditor, PontoFocal e Lideranca devem receber 403 em TODAS as rotas de escrita
        for user in (self.auditor, self.focal, self.lideranca):
            self.client.force_login(user)
            for url, payload in rotas_post:
                resp = self.client.post(url, payload)
                self.assertEqual(resp.status_code, 403, f"{user.username} conseguiu POST em {url}")

        # Master consegue editar Prévia e mover Kanban e gera auditoria
        self.client.force_login(self.master)
        r_prev = self.client.post(
            reverse("mensal:salvar_previa", args=[self.acomp.pk]),
            {"val_IND_01": "7", "obs_IND_01": "Atualizado pelo Master"},
        )
        self.assertEqual(r_prev.status_code, 302)
        ind = IndicadorMensalEmbrapii.objects.get(acompanhamento=self.acomp, codigo="IND_01")
        self.assertEqual(ind.valor_manual, Decimal("7"))
        self.assertEqual(ind.observacao, "Atualizado pelo Master")
        self.assertTrue(AuditLog.objects.filter(acao="EDITAR_PREVIA_MENSAL").exists())

        # Master consegue mover status no Kanban e gera auditoria
        r_move = self.client.post(
            reverse("mensal:kanban_mover_status", args=[self.acomp.pk, self.item.pk]),
            {"status": "Concluído" if self.item.status != "Concluído" else "Em execução"},
        )
        self.assertEqual(r_move.status_code, 302)
        self.assertTrue(AuditLog.objects.filter(acao="KANBAN_MOVER_STATUS").exists())

    def test_tres_abas_renderizam_para_todos_perfis_com_controles_adequados(self):
        base_url = reverse("core:mensal")
        for aba in ("previa", "kanban", "slides"):
            self.client.force_login(self.master)
            r = self.client.get(f"{base_url}?periodo=2026-10-01&aba={aba}")
            self.assertEqual(r.status_code, 200)

        # PontoFocal vê a aba prévia mas não vê botão de salvar nem de baixar xlsx
        self.client.force_login(self.focal)
        r_focal = self.client.get(f"{base_url}?periodo=2026-10-01&aba=previa")
        self.assertEqual(r_focal.status_code, 200)
        self.assertNotContains(r_focal, 'data-testid="btn-salvar-previa"')
        self.assertNotContains(r_focal, 'data-testid="btn-baixar-xlsx-mensal"')
        self.assertContains(r_focal, 'data-testid="badge-export-restrito"')

        # Auditor vê o botão de baixar xlsx mas NÃO vê o botão de salvar
        self.client.force_login(self.auditor)
        r_aud = self.client.get(f"{base_url}?periodo=2026-10-01&aba=previa")
        self.assertEqual(r_aud.status_code, 200)
        self.assertNotContains(r_aud, 'data-testid="btn-salvar-previa"')
        self.assertContains(r_aud, 'data-testid="btn-baixar-xlsx-mensal"')
