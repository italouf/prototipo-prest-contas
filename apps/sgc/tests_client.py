"""Testes de contrato do cliente SGC (T01-T07, T11)."""
from datetime import date
from unittest.mock import Mock

from django.test import SimpleTestCase

from apps.sgc.client import (
    SgcApiError,
    SgcAuthError,
    SgcClient,
    SgcConfigError,
    SgcNetworkError,
)


class RespostaFalsa:
    """Resposta HTTP mínima, sem rede, com a mesma superfície usada pelo client."""

    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text
        self.headers = {}

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


class SgcClientAuthTests(SimpleTestCase):
    def criar_cliente(self, **kwargs):
        return SgcClient(
            base_url="https://api.exemplo.test",
            login="usuario-bi",
            senha="segredo-de-teste",
            retry_backoff=0,
            **kwargs,
        )

    def test_autenticar_envia_login_senha_do_contrato_e_extrai_token(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(200, {"token": "jwt-abc"}))

        token = cliente.autenticar()

        self.assertEqual(token, "jwt-abc")
        args, kwargs = cliente._request.call_args
        self.assertEqual(args, ("POST", "/api/usuario/autenticar"))
        self.assertEqual(kwargs["json"], {"Login": "usuario-bi", "Senha": "segredo-de-teste"})

    def test_autenticar_aceita_token_aninhado_e_prefixo_bearer(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(
            return_value=RespostaFalsa(200, {"data": {"access_token": "Bearer jwt-xyz"}})
        )

        self.assertEqual(cliente.autenticar(), "jwt-xyz")

    def test_autenticar_aceita_token_textual_puro(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(
            return_value=RespostaFalsa(200, ValueError("não é json"), text="jwt-texto-1234567890")
        )

        self.assertEqual(cliente.autenticar(), "jwt-texto-1234567890")

    def test_autenticar_sem_token_no_payload_falha_com_mensagem_clara(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(200, {"ok": True}))

        with self.assertRaises(SgcAuthError):
            cliente.autenticar()

    def test_autenticar_401_levanta_erro_de_autenticacao(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(401, {"erro": "credencial"}))

        with self.assertRaises(SgcAuthError):
            cliente.autenticar()

    def test_configuracao_ausente_falha_antes_de_tocar_a_rede(self):
        cliente = SgcClient(base_url="", login="", senha="", retry_backoff=0)
        cliente._request = Mock()

        with self.assertRaises(SgcConfigError):
            cliente.autenticar()
        cliente._request.assert_not_called()


class SgcClientConsultaTests(SimpleTestCase):
    def criar_cliente(self):
        cliente = SgcClient(
            base_url="https://api.exemplo.test/",
            login="usuario-bi",
            senha="segredo-de-teste",
            retry_backoff=0,
        )
        cliente._token = "token-123"
        return cliente

    def test_consultar_usa_bearer_e_parametros_exatos_do_contrato(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(200, [{"OcorId": 1}]))

        dados = cliente.consultar_ocorrencias(
            pagina=2,
            page_size=500,
            site="QUIIN",
            data_abertura=date(2024, 1, 1),
            data_fechamento=date(2024, 12, 31),
        )

        self.assertEqual(dados, [{"OcorId": 1}])
        args, kwargs = cliente._request.call_args
        self.assertEqual(args, ("GET", "/api/ocorrencia/v1/consultar_ocorrencias_detalhes"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer token-123")
        self.assertEqual(kwargs["params"]["Site"], "QUIIN")
        self.assertEqual(kwargs["params"]["PaginaNumero"], 2)
        self.assertEqual(kwargs["params"]["PaginaTamanho"], 500)
        self.assertEqual(kwargs["params"]["DataAbertura"], "2024-01-01")
        self.assertEqual(kwargs["params"]["DataFechamento"], "2024-12-31")

    def test_consultar_sem_as_duas_datas_nao_envia_periodo(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(200, []))

        cliente.consultar_ocorrencias(data_abertura=date(2024, 1, 1))

        _args, kwargs = cliente._request.call_args
        self.assertNotIn("DataAbertura", kwargs["params"])
        self.assertNotIn("DataFechamento", kwargs["params"])

    def test_consultar_400_levanta_api_error_com_status(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(400, {"erro": "sem dados"}))

        with self.assertRaises(SgcApiError) as contexto:
            cliente.consultar_ocorrencias()
        self.assertEqual(contexto.exception.status_code, 400)

    def test_consultar_retenta_5xx_tres_vezes_e_devolve_sucesso(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(
            side_effect=[
                RespostaFalsa(500),
                RespostaFalsa(502),
                RespostaFalsa(200, [{"OcorId": 2}]),
            ]
        )

        dados = cliente.consultar_ocorrencias()

        self.assertEqual(dados, [{"OcorId": 2}])
        self.assertEqual(cliente._request.call_count, 3)

    def test_consultar_esgotar_retries_levanta_api_error(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(return_value=RespostaFalsa(503))

        with self.assertRaises(SgcApiError) as contexto:
            cliente.consultar_ocorrencias()
        self.assertEqual(contexto.exception.status_code, 503)
        self.assertEqual(cliente._request.call_count, 3)

    def test_consultar_erro_de_rede_esgotado_vira_api_error(self):
        cliente = self.criar_cliente()
        cliente._request = Mock(side_effect=SgcNetworkError("sem rede"))

        with self.assertRaises(SgcApiError):
            cliente.consultar_ocorrencias()
        self.assertEqual(cliente._request.call_count, 3)

    def test_pagina_tamanho_fora_do_contrato_e_rejeitado(self):
        cliente = self.criar_cliente()
        for invalido in (0, 501):
            with self.assertRaises(ValueError):
                cliente.consultar_ocorrencias(page_size=invalido)

    def test_iter_para_em_pagina_curta(self):
        cliente = self.criar_cliente()
        cliente.consultar_ocorrencias = Mock(
            side_effect=[[{"OcorId": 1}, {"OcorId": 2}], [{"OcorId": 3}]]
        )

        paginas = list(cliente.iter_ocorrencias(page_size=2))

        self.assertEqual(paginas, [[{"OcorId": 1}, {"OcorId": 2}], [{"OcorId": 3}]])

    def test_iter_400_na_primeira_pagina_e_base_vazia(self):
        cliente = self.criar_cliente()
        cliente.consultar_ocorrencias = Mock(side_effect=SgcApiError("vazia", status_code=400))

        self.assertEqual(list(cliente.iter_ocorrencias()), [])

    def test_iter_400_em_pagina_maior_encerra_sem_erro(self):
        cliente = self.criar_cliente()
        cliente.consultar_ocorrencias = Mock(
            side_effect=[[{"OcorId": 1}, {"OcorId": 2}], SgcApiError("fim", status_code=400)]
        )

        paginas = list(cliente.iter_ocorrencias(page_size=2))

        self.assertEqual(paginas, [[{"OcorId": 1}, {"OcorId": 2}]])

    def test_iter_401_reautentica_uma_vez_e_retoma_a_mesma_pagina(self):
        cliente = self.criar_cliente()
        cliente.autenticar = Mock(return_value="token-novo")
        cliente.consultar_ocorrencias = Mock(
            side_effect=[
                SgcApiError("expirado", status_code=401),
                [{"OcorId": 1}, {"OcorId": 2}],
                [{"OcorId": 3}],
            ]
        )

        paginas = list(cliente.iter_ocorrencias(page_size=2))

        self.assertEqual(paginas, [[{"OcorId": 1}, {"OcorId": 2}], [{"OcorId": 3}]])
        cliente.autenticar.assert_called_once()

    def test_iter_segundo_401_falha_sem_loop_infinito(self):
        cliente = self.criar_cliente()
        cliente.autenticar = Mock(return_value="token-novo")
        cliente.consultar_ocorrencias = Mock(
            side_effect=[SgcApiError("expirado", status_code=401), SgcApiError("expirou", status_code=401)]
        )

        with self.assertRaises(SgcApiError):
            list(cliente.iter_ocorrencias())
        cliente.autenticar.assert_called_once()

    def test_iter_atingir_teto_falha_explicitamente(self):
        cliente = self.criar_cliente()
        cliente.consultar_ocorrencias = Mock(
            return_value=[{"OcorId": 1}, {"OcorId": 2}]
        )

        with self.assertRaises(SgcApiError) as contexto:
            list(cliente.iter_ocorrencias(page_size=2, max_paginas=2))

        self.assertIn("Teto", str(contexto.exception))
        self.assertEqual(cliente.consultar_ocorrencias.call_count, 2)
