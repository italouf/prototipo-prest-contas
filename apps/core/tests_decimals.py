"""Testes de precisão Decimal e proteção contra mutação de inputs financeiros."""
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path

from django.apps import apps as django_apps
from django.conf import settings
from django.db import models
from django.test import SimpleTestCase, TestCase

from apps.core import charts
from apps.core.dashboard import graficos_dados, kpi_por_pilar
from apps.core.decimals import (
    DecimalPtBrFormField,
    formatar_decimal_ptbr,
    formatar_moeda_ptbr,
    json_dumps_decimal,
    para_decimal_seguro,
    quantizar_financeiro,
)
from apps.core.prestacao import _em_milhoes
from apps.crm_at.forms import OportunidadeForm
from apps.crm_at.models import Empresa
from apps.semestral.forms import build_tab_record_form
from apps.semestral.models import CicloSemestral, CompetenciaMensalPilar, ConfiguracaoPilarSemestral
from apps.semestral.models_registros import RegAtAtividade
from apps.semestral.registry import get_tab_spec
from apps.semestral.views import _serialize_cell_display


class DecimalsCoreTestes(SimpleTestCase):
    def test_nenhum_model_usa_float_field(self):
        float_fields = [
            f"{m._meta.app_label}.{m.__name__}.{f.name}"
            for m in django_apps.get_models()
            if m.__module__.startswith("apps.")
            for f in m._meta.get_fields()
            if isinstance(f, models.FloatField)
        ]
        self.assertEqual(float_fields, [])

    def test_para_decimal_seguro_formatos_ptbr_e_iso(self):
        casos = [
            ("100000", Decimal("100000.00")),
            ("100000.00", Decimal("100000.00")),
            ("100000,00", Decimal("100000.00")),
            ("100.000,00", Decimal("100000.00")),
            ("R$ 100.000,00", Decimal("100000.00")),
            ("R$\u00a01.234.567,89", Decimal("1234567.89")),
            ("1,234,567.89", Decimal("1234567.89")),
            ("1.000.000", Decimal("1000000.00")),
            (100000, Decimal("100000.00")),
            (Decimal("99999.99"), Decimal("99999.99")),
        ]
        for bruto, esperado in casos:
            with self.subTest(bruto=bruto):
                self.assertEqual(para_decimal_seguro(bruto, casas=2), esperado)

    def test_para_decimal_seguro_rejeita_entradas_invalidas(self):
        for invalido in ("100abc", "NaN", "Infinity", "10.00,00", True):
            with self.subTest(invalido=invalido):
                with self.assertRaises(InvalidOperation):
                    para_decimal_seguro(invalido)
        with self.assertRaises(InvalidOperation):
            para_decimal_seguro("-10,00", permitir_negativo=False)

    def test_quantizar_financeiro_usa_round_half_up(self):
        self.assertEqual(quantizar_financeiro("1.005"), Decimal("1.01"))
        self.assertEqual(quantizar_financeiro("100000"), Decimal("100000.00"))

    def test_formatacao_ptbr(self):
        self.assertEqual(formatar_decimal_ptbr(Decimal("100000")), "100.000,00")
        self.assertEqual(formatar_moeda_ptbr(Decimal("100000")), "R$ 100.000,00")
        self.assertEqual(formatar_moeda_ptbr(Decimal("99999.99")), "R$ 99.999,99")

    def test_json_dumps_decimal_sem_ruido_float(self):
        payload = {
            "soma": Decimal("0.1") + Decimal("0.2"),
            "valor": Decimal("100000.00"),
            "centavos": Decimal("99999.99"),
        }
        texto = json_dumps_decimal(payload)
        self.assertIn('"soma": 0.3', texto)
        self.assertIn('"valor": 100000', texto)
        self.assertIn('"centavos": 99999.99', texto)
        self.assertEqual(json.loads(texto)["centavos"], 99999.99)

    def test_graficos_e_prestacao_preservam_decimal(self):
        self.assertIsInstance(_em_milhoes(Decimal("100000")), Decimal)
        self.assertEqual(_em_milhoes(Decimal("100000")), Decimal("0.1"))

        mensal, financeiro = graficos_dados(
            [{"rotulo": "Nov", "captado": Decimal("100000.00"), "executado": Decimal("99999.99")}],
            [{"nome": "AT", "captado": Decimal("100000.00"), "executado": Decimal("100000.00")}],
        )
        self.assertIn('"captado": 100000', mensal)
        self.assertIn('"executado": 99999.99', mensal)
        self.assertIn('"executado": 100000', financeiro)

        geo = charts.geometria_barras(
            [("AT", "2026")],
            [Decimal("100000.00")],
            [Decimal("50000.00")],
            None,
            largura=400,
            altura=200,
            pad={"esq": 10, "dir": 10, "topo": 20, "base": 30},
            larg_barra_max=30,
            espaco=5,
        )
        self.assertIsInstance(geo["grupos"][0]["a"]["valor"], Decimal)
        self.assertIsInstance(geo["grupos"][0]["a"]["h"], Decimal)
        self.assertEqual(geo["grupos"][0]["a"]["valor"], Decimal("100000.00"))

    def test_form_field_decimal_ptbr_sem_input_number(self):
        campo = DecimalPtBrFormField(max_digits=14, decimal_places=2)
        html = campo.widget.render("valor_executado", Decimal("100000.00"))
        self.assertNotIn('type="number"', html)
        self.assertIn('inputmode="decimal"', html)
        self.assertIn('data-decimal-input="1"', html)
        self.assertEqual(campo.clean("100000"), Decimal("100000"))
        self.assertEqual(campo.clean("100.000,00"), Decimal("100000.00"))
        self.assertEqual(campo.clean("100000,00"), Decimal("100000.00"))
        self.assertEqual(campo.clean("100000.00"), Decimal("100000.00"))

    def test_guarda_wheel_global_presente_em_components_js(self):
        js_path = Path(settings.BASE_DIR) / "static" / "js" / "components.js"
        js = js_path.read_text(encoding="utf-8")
        self.assertIn("addEventListener('wheel'", js)
        self.assertIn("ativo.type === 'number'", js)
        self.assertIn("ativo.blur()", js)
        self.assertNotIn("parseFloat(", js)


class SemestralECrmDecimalFormTestes(TestCase):
    def test_semestral_atividade_at_valor_100000_exato_e_sem_number_input(self):
        spec = get_tab_spec("AT", "at-2")
        form_vazio = build_tab_record_form(spec)
        campo_html = str(form_vazio["valor_executado"])
        self.assertNotIn('type="number"', campo_html)
        self.assertIn('inputmode="decimal"', campo_html)

        base_payload = {
            "titulo": "Seminários QuIIN",
            "associadas_participantes": "Associada X",
            "objetivo": "Disseminar tecnologias quânticas",
            "descricao_publica": "Evento técnico mensal",
            "status_atual": "Em andamento",
            "origem_valor": "Valor da AT",
            "data_inicio": "2026-11-30",
        }
        for entrada in ("100000", "100000.00", "100000,00", "100.000,00", "R$ 100.000,00"):
            with self.subTest(entrada=entrada):
                form = build_tab_record_form(spec, None, {**base_payload, "valor_executado": entrada})
                # Força opções livres caso domínio não tenha sido semeado no teste unitário
                form.fields["status_atual"].choices = [("Em andamento", "Em andamento")]
                form.fields["origem_valor"].choices = [("Valor da AT", "Valor da AT")]
                self.assertTrue(form.is_valid(), form.errors)
                self.assertIsInstance(form.cleaned_data["valor_executado"], Decimal)
                self.assertEqual(form.cleaned_data["valor_executado"], Decimal("100000.00"))

        reg = RegAtAtividade(valor_executado=Decimal("100000.00"))
        self.assertEqual(_serialize_cell_display(reg, "valor_executado"), "R$ 100.000,00")

    def test_crm_oportunidade_form_usa_decimal_ptbr(self):
        emp = Empresa.objects.create(nome="Quantum Corp Test", cnpj="12.345.678/0001-99")
        form_vazio = OportunidadeForm()
        self.assertNotIn('type="number"', str(form_vazio["valor_previsto"]))
        self.assertIn('inputmode="decimal"', str(form_vazio["valor_previsto"]))

        form = OportunidadeForm(
            data={
                "empresa_nome": emp.nome,
                "valor_previsto": "100.000,00",
                "fase": "PROSPECCAO",
                "tipo": "NOVO_CNPJ",
                "observacao": "",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["valor_previsto"], Decimal("100000.00"))
