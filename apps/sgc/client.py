"""Cliente HTTP da API SGC Plus.

O contrato de entrada está documentado no Swagger público. A resposta de
autenticação não está documentada; por isso `_extrair_token` aceita as
variações usuais (token/access_token/jwt, inclusive aninhadas) sem inventar
campos de ocorrência. Nenhum segredo ou token é registrado em log.
"""
from __future__ import annotations

import json
import time
from datetime import date, datetime
from typing import Iterator
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import urlencode

try:  # produção usa requests; o fallback mantém o projeto testável offline
    import requests
except ImportError:  # pragma: no cover - depende do ambiente
    requests = None

from django.conf import settings

AUTH_PATH = "/api/usuario/autenticar"
OCORRENCIAS_PATH = "/api/ocorrencia/v1/consultar_ocorrencias_detalhes"

CHAVES_TOKEN = (
    "token",
    "access_token",
    "accessToken",
    "jwt",
    "bearer",
    "id_token",
    "auth_token",
    "Token",
)
CHAVES_ENVELOPE = ("data", "resultado", "result", "usuario", "auth")
CHAVES_LISTA = ("dados", "data", "resultado", "result", "items", "ocorrencias")


class SgcError(Exception):
    """Erro base do módulo SGC."""


class SgcConfigError(SgcError):
    """Configuração ausente ou inválida; não deve ser confundida com erro da API."""


class SgcAuthError(SgcError):
    """Credencial recusada ou token não devolvido pela API."""


class SgcNetworkError(SgcError):
    """Falha de transporte (DNS, conexão, timeout) antes de haver HTTP."""


class _RespostaUrllib:
    """Adapta urllib para a mesma superfície usada pelo caminho requests."""

    def __init__(self, status_code: int, corpo: bytes = b"", headers=None):
        self.status_code = status_code
        self._corpo = corpo or b""
        self.text = self._corpo.decode("utf-8", errors="replace")
        self.headers = headers or {}

    def json(self):
        return json.loads(self.text)


class SgcApiError(SgcError):
    """Falha da API SGC; `status_code` é None para erro de rede."""

    def __init__(self, mensagem: str, status_code: int | None = None):
        super().__init__(mensagem)
        self.status_code = status_code


def _limpar_token(valor) -> str:
    if not isinstance(valor, str):
        return ""
    token = valor.strip().strip('"').strip("'")
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    return token


def _extrair_token(payload) -> str:
    """Extrai o JWT de respostas planas, aninhadas ou em texto."""
    if isinstance(payload, str):
        return _limpar_token(payload)
    if isinstance(payload, dict):
        for chave in CHAVES_TOKEN:
            valor = payload.get(chave)
            if valor:
                token = _extrair_token(valor)
                if token:
                    return token
        for chave in CHAVES_ENVELOPE:
            valor = payload.get(chave)
            if isinstance(valor, (dict, str)):
                token = _extrair_token(valor)
                if token:
                    return token
    return ""


def _data_iso(valor: date | str | None) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.date().isoformat()
    if isinstance(valor, date):
        return valor.isoformat()
    return str(valor)


class SgcClient:
    """Cliente com retry, reautenticação única e paginação do contrato."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        login: str | None = None,
        senha: str | None = None,
        session=None,
        timeout: tuple[float, float] | None = None,
        retry_max: int = 3,
        retry_backoff: float = 0.5,
        page_size: int | None = None,
        max_paginas: int | None = None,
        sleep=time.sleep,
    ):
        self.base_url = (base_url if base_url is not None else settings.SGC_API_BASE_URL).rstrip("/")
        self.login = login if login is not None else settings.SGC_API_LOGIN
        self.senha = senha if senha is not None else settings.SGC_API_SENHA
        self.page_size = page_size or settings.SGC_PAGE_SIZE
        self.max_paginas = max_paginas or settings.SGC_MAX_PAGINAS
        self.session = session or (requests.Session() if requests is not None else None)
        self.timeout = timeout or (
            settings.SGC_HTTP_CONNECT_TIMEOUT,
            settings.SGC_HTTP_READ_TIMEOUT,
        )
        self.retry_max = max(1, retry_max)
        self.retry_backoff = max(0.0, retry_backoff)
        self._sleep = sleep
        self._token = ""

    def _validar_config(self):
        faltando = [
            nome
            for nome, valor in (
                ("SGC_API_BASE_URL", self.base_url),
                ("SGC_API_LOGIN", self.login),
                ("SGC_API_SENHA", self.senha),
            )
            if not str(valor or "").strip()
        ]
        if faltando:
            raise SgcConfigError(
                "API SGC não configurada; defina: " + ", ".join(faltando)
            )

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        return headers

    def _request(self, method: str, path: str, **kwargs):
        """Seam único de rede; testes substituem este método."""
        url = f"{self.base_url}{path}"
        if requests is not None:
            try:
                return self.session.request(method, url, timeout=self.timeout, **kwargs)
            except requests.RequestException as exc:
                raise SgcNetworkError("Falha de rede ao acessar a API SGC.") from exc

        # Fallback stdlib para ambientes sem requests (ex.: rede local bloqueada).
        parametros = kwargs.pop("params", None)
        corpo_json = kwargs.pop("json", None)
        headers = dict(kwargs.pop("headers", {}))
        if parametros:
            url = f"{url}?{urlencode(parametros, doseq=True)}"
        corpo = None
        if corpo_json is not None:
            corpo = json.dumps(corpo_json).encode("utf-8")
            headers["Content-Type"] = "application/json"
        requisicao = urlrequest.Request(url, data=corpo, headers=headers, method=method)
        timeout = self.timeout[1] if isinstance(self.timeout, tuple) else self.timeout
        try:
            with urlrequest.urlopen(requisicao, timeout=timeout) as resposta:
                return _RespostaUrllib(resposta.status, resposta.read(), dict(resposta.headers))
        except urlerror.HTTPError as exc:
            return _RespostaUrllib(exc.code, exc.read(), dict(exc.headers))
        except (urlerror.URLError, TimeoutError, OSError) as exc:
            raise SgcNetworkError("Falha de rede ao acessar a API SGC.") from exc

    def _request_com_retry(self, method: str, path: str, **kwargs):
        ultimo_erro: Exception | None = None
        ultimo_status: int | None = None
        for tentativa in range(self.retry_max):
            try:
                resposta = self._request(method, path, **kwargs)
            except SgcNetworkError as exc:
                ultimo_erro = exc
                if tentativa + 1 >= self.retry_max:
                    break
                self._sleep(self.retry_backoff * (2**tentativa))
                continue
            if resposta.status_code >= 500:
                ultimo_status = resposta.status_code
                if tentativa + 1 >= self.retry_max:
                    break
                self._sleep(self.retry_backoff * (2**tentativa))
                continue
            return resposta
        if ultimo_erro is not None:
            raise SgcApiError("Falha de rede ao acessar a API SGC.") from ultimo_erro
        raise SgcApiError(
            f"API SGC indisponível após {self.retry_max} tentativas (HTTP {ultimo_status}).",
            status_code=ultimo_status,
        )

    def autenticar(self) -> str:
        self._validar_config()
        resposta = self._request_com_retry(
            "POST",
            AUTH_PATH,
            json={"Login": self.login, "Senha": self.senha},
        )
        if resposta.status_code in (401, 403):
            raise SgcAuthError("Credencial da API SGC recusada.")
        if resposta.status_code != 200:
            raise SgcApiError(
                f"Falha ao autenticar na API SGC (HTTP {resposta.status_code}).",
                status_code=resposta.status_code,
            )
        try:
            payload = resposta.json()
        except ValueError as exc:
            # Alguns gateways devolvem o JWT como texto puro. Só aceitamos um
            # token plausível para não transformar HTML de erro em credencial.
            bruto = (resposta.text or "").strip()
            if (
                bruto
                and "<" not in bruto
                and " " not in bruto
                and 10 <= len(bruto) <= 4096
            ):
                payload = bruto
            else:
                raise SgcAuthError(
                    "Resposta de autenticação da SGC não é JSON nem token textual."
                ) from exc
        token = _extrair_token(payload)
        if not token and isinstance(payload, str):
            token = _limpar_token(payload)
        if not token:
            raise SgcAuthError(
                "A API SGC respondeu sem token; valide o schema de autenticação no S0."
            )
        self._token = token
        return token

    def consultar_ocorrencias(
        self,
        *,
        pagina: int = 1,
        page_size: int | None = None,
        site: str | None = None,
        data_abertura: date | str | None = None,
        data_fechamento: date | str | None = None,
    ) -> list[dict]:
        tamanho = self.page_size if page_size is None else page_size
        if not 1 <= int(tamanho) <= 500:
            raise ValueError("PaginaTamanho deve estar entre 1 e 500.")
        if not self._token:
            self.autenticar()
        params = {
            "Site": site or settings.SGC_SITE,
            "PaginaNumero": int(pagina),
            "PaginaTamanho": int(tamanho),
        }
        # RN-BI-03: a API só aceita o período com as duas datas.
        if data_abertura and data_fechamento:
            params["DataAbertura"] = _data_iso(data_abertura)
            params["DataFechamento"] = _data_iso(data_fechamento)

        resposta = self._request_com_retry(
            "GET", OCORRENCIAS_PATH, params=params, headers=self._headers()
        )
        if resposta.status_code == 200:
            try:
                payload = resposta.json()
            except ValueError as exc:
                raise SgcApiError("Resposta de ocorrências da SGC não é JSON.") from exc
            if isinstance(payload, list):
                return payload
            if isinstance(payload, dict):
                for chave in CHAVES_LISTA:
                    if isinstance(payload.get(chave), list):
                        return payload[chave]
            raise SgcApiError("Resposta da API SGC sem lista de ocorrências.")
        if resposta.status_code == 400:
            raise SgcApiError(
                "A API SGC retornou 400 (sem ocorrências ou filtro inválido).",
                status_code=400,
            )
        if resposta.status_code == 401:
            raise SgcApiError("Token da API SGC expirado.", status_code=401)
        raise SgcApiError(
            f"Erro HTTP {resposta.status_code} na consulta de ocorrências.",
            status_code=resposta.status_code,
        )

    def iter_ocorrencias(
        self,
        *,
        site: str | None = None,
        data_abertura: date | str | None = None,
        data_fechamento: date | str | None = None,
        page_size: int | None = None,
        max_paginas: int | None = None,
    ) -> Iterator[list[dict]]:
        tamanho = self.page_size if page_size is None else page_size
        limite = max_paginas or self.max_paginas
        pagina = 1
        reautenticou = False
        while pagina <= limite:
            try:
                lote = self.consultar_ocorrencias(
                    pagina=pagina,
                    page_size=tamanho,
                    site=site,
                    data_abertura=data_abertura,
                    data_fechamento=data_fechamento,
                )
            except SgcApiError as exc:
                if exc.status_code == 400:
                    # RN-BI-04: 400 é o sentinela de fim/base vazia.
                    return
                if exc.status_code == 401 and not reautenticou:
                    self.autenticar()
                    reautenticou = True
                    continue
                raise
            yield lote
            if len(lote) < tamanho:
                return
            pagina += 1
        raise SgcApiError(
            f"Teto de {limite} páginas atingido; a extração pode estar incompleta.",
            status_code=None,
        )
