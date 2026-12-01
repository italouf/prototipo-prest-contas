"""Testes da ingestão SGC (T05-T12, T08-T11)."""
from datetime import date
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings

from apps.accounts.models import User
from apps.sgc.client import SgcApiError, SgcAuthError
from apps.sgc.models import Chamado, SyncRun
from apps.sgc.sync import (
    SyncEmAndamento,
    _sync_lock,
    derivar_status,
    sincronizar,
)


def chamado_api(ocor_id=1, **sobrescritas):
    """Payload sintético sanitizado, com os nomes exatos do contrato."""
    dados = {
        "OcorId": ocor_id,
        "OcorNumero": f"SGC-{ocor_id:05d}",
        "SiteDescricao": "QUIIN",
        "Titulo": "Chamado de teste",
        "AreaDescricao": "Infraestrutura",
        "Andamento": "Em andamento",
        "Classificacao": "Incidente",
        "Produto": "Rede",
        "SolicitanteNome": "Pessoa Fictícia",
        "SolicitanteEmail": "pessoa@exemplo.test",
        "PoNome": "PO Fictício",
        "PoEmail": "po@exemplo.test",
        "TecnicoNome": "Técnico Fictício",
        "TecnicoEmail": "tecnico@exemplo.test",
        "TempoAberto": 12.5,
        "DataAbertura": "2025-01-10T09:00:00-03:00",
        "DataFim": None,
        "DataCancelamento": None,
    }
    dados.update(sobrescritas)
    return dados


class ClienteFalso:
    def __init__(self, paginas=None, erro=None):
        self.paginas = paginas or []
        self.erro = erro
        self.chamadas = []

    def iter_ocorrencias(self, **kwargs):
        self.chamadas.append(kwargs)
        if self.erro is not None:
            raise self.erro
        yield from self.paginas


class SyncTests(TestCase):
    def setUp(self):
        cache.delete("sgc_sync_lock")
        self.usuario = User.objects.create_user(username="sync_master", password="x")

    def test_sincroniza_e_deriva_status_com_precedencia_do_cancelamento(self):
        cliente = ClienteFalso(paginas=[[
            chamado_api(1, DataFim="2025-01-20T10:00:00-03:00"),
            chamado_api(2, DataCancelamento="2025-01-21T10:00:00-03:00",
                        DataFim="2025-01-22T10:00:00-03:00"),
            chamado_api(3),
        ]])

        run = sincronizar(client=cliente, origem=SyncRun.Origem.COMANDO, usuario=self.usuario)

        self.assertEqual(run.status, SyncRun.Status.OK)
        self.assertEqual(run.registros_recebidos, 3)
        self.assertEqual(run.registros_upsert, 3)
        self.assertEqual(Chamado.objects.get(ocor_id=1).status, Chamado.Status.ENCERRADO)
        self.assertEqual(Chamado.objects.get(ocor_id=2).status, Chamado.Status.CANCELADO)
        self.assertEqual(Chamado.objects.get(ocor_id=3).status, Chamado.Status.ABERTO)

    def test_upsert_e_idempotente_e_atualiza_campos(self):
        cliente = ClienteFalso(paginas=[[chamado_api(10)]])
        sincronizar(client=cliente)
        sincronizar(client=ClienteFalso(paginas=[[chamado_api(10, Titulo="Título atualizado")]]))

        self.assertEqual(Chamado.objects.count(), 1)
        self.assertEqual(Chamado.objects.get(ocor_id=10).titulo, "Título atualizado")
        self.assertEqual(SyncRun.objects.count(), 2)

    def test_payload_com_nulos_nao_quebra_e_preserva_campos_vazios(self):
        nulo = {
            "OcorId": 20,
            "OcorNumero": None,
            "Titulo": None,
            "AreaDescricao": None,
            "Classificacao": None,
            "Produto": None,
            "Andamento": None,
            "SolicitanteNome": None,
            "SolicitanteEmail": None,
            "PoNome": None,
            "PoEmail": None,
            "TecnicoNome": None,
            "TecnicoEmail": None,
            "TempoAberto": None,
            "DataAbertura": None,
            "DataFim": None,
            "DataCancelamento": None,
        }

        run = sincronizar(client=ClienteFalso(paginas=[[nulo]]))

        self.assertEqual(run.status, SyncRun.Status.OK)
        chamado = Chamado.objects.get(ocor_id=20)
        self.assertEqual(chamado.numero, "")
        self.assertIsNone(chamado.tempo_aberto)
        self.assertIsNone(chamado.data_abertura)
        self.assertEqual(chamado.status, Chamado.Status.ABERTO)

    def test_falha_no_meio_preserva_base_e_registra_parcial(self):
        Chamado.objects.create(ocor_id=99, numero="ANTIGO", titulo="Base anterior")

        class ClienteQueFalha(ClienteFalso):
            def iter_ocorrencias(self, **kwargs):
                yield [chamado_api(1)]
                raise SgcApiError("instabilidade", status_code=503)

        run = sincronizar(client=ClienteQueFalha())

        self.assertEqual(run.status, SyncRun.Status.PARCIAL)
        self.assertTrue(Chamado.objects.filter(ocor_id=99, numero="ANTIGO").exists())
        self.assertTrue(Chamado.objects.filter(ocor_id=1).exists())

    def test_falha_de_autenticacao_registra_erro_sem_tocar_base(self):
        Chamado.objects.create(ocor_id=99, numero="ANTIGO")

        run = sincronizar(client=ClienteFalso(erro=SgcAuthError("credencial inválida")))

        self.assertEqual(run.status, SyncRun.Status.ERRO)
        self.assertEqual(Chamado.objects.count(), 1)
        self.assertIn("credencial", run.mensagem)

    def test_base_vazia_400_na_primeira_pagina_termina_ok(self):
        run = sincronizar(client=ClienteFalso(paginas=[]))

        self.assertEqual(run.status, SyncRun.Status.OK)
        self.assertEqual(run.registros_recebidos, 0)
        self.assertEqual(run.paginas, 0)

    def test_registro_sem_ocor_id_e_ignorado(self):
        run = sincronizar(client=ClienteFalso(paginas=[[{"Titulo": "sem chave"}]]))

        self.assertEqual(run.status, SyncRun.Status.OK)
        self.assertEqual(Chamado.objects.count(), 0)

    def test_lock_impede_sincronizacao_concorrente(self):
        with _sync_lock():
            with self.assertRaises(SyncEmAndamento):
                sincronizar(client=ClienteFalso(paginas=[]))
        self.assertFalse(SyncRun.objects.exists())

    def test_sincronizacao_registra_origem_e_disparador(self):
        run = sincronizar(
            client=ClienteFalso(paginas=[[chamado_api(30)]]),
            origem=SyncRun.Origem.BOTAO,
            usuario=self.usuario,
        )

        self.assertEqual(run.origem, SyncRun.Origem.BOTAO)
        self.assertEqual(run.disparado_por, self.usuario)
        self.assertIsNotNone(run.finalizado_em)

    def test_derivar_status_usa_datas_e_nao_texto(self):
        self.assertEqual(derivar_status(None, None), Chamado.Status.ABERTO)
        self.assertEqual(derivar_status("2025-01-01T10:00:00", None), Chamado.Status.ENCERRADO)
        self.assertEqual(
            derivar_status("2025-01-01T10:00:00", "2025-01-02T10:00:00"),
            Chamado.Status.CANCELADO,
        )

    @override_settings(SGC_SYNC_BUDGET_SECONDS=10)
    def test_orcamento_de_tempo_interrompe_com_parcial(self):
        cliente = ClienteFalso(paginas=[[chamado_api(40)], [chamado_api(41)]])
        with patch("apps.sgc.sync._time.monotonic", side_effect=[0.0, 11.0]):
            run = sincronizar(client=cliente)

        self.assertEqual(run.status, SyncRun.Status.PARCIAL)
        self.assertEqual(run.registros_recebidos, 1)
        self.assertTrue(Chamado.objects.filter(ocor_id=40).exists())
        self.assertFalse(Chamado.objects.filter(ocor_id=41).exists())

    def test_janela_padrao_do_sync_e_enviada_ao_client(self):
        cliente = ClienteFalso(paginas=[])
        with override_settings(SGC_SYNC_START=date(2024, 1, 1), SGC_SITE="QUIIN"):
            sincronizar(client=cliente)

        chamada = cliente.chamadas[0]
        self.assertEqual(chamada["site"], "QUIIN")
        self.assertEqual(chamada["data_abertura"], date(2024, 1, 1))
        self.assertIsNotNone(chamada["data_fechamento"])
