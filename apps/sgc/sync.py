"""Ingestão server-side dos chamados SGC, com lock, retry e upsert idempotente."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, time
import re
import time as _time

from django.conf import settings
from django.core.cache import cache
from django.db import connection, transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from .client import SgcApiError, SgcClient, SgcError
from .models import Chamado, SyncRun

LOCK_CACHE_KEY = "sgc_sync_lock"
LOCK_ADVISORY_KEY = 0x5347435F4249  # "SGC_BI", estável entre processos


class SyncEmAndamento(Exception):
    """Há outra sincronização segurando o lock."""


def _coerce_date(valor, padrao: date | None = None) -> date | None:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    if valor:
        try:
            return date.fromisoformat(str(valor).strip())
        except (TypeError, ValueError):
            return padrao
    return padrao


def parse_data_hora(valor):
    """Converte os date-times da API, preservando timezone quando presente."""
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        resultado = valor
    elif isinstance(valor, date):
        resultado = datetime.combine(valor, time.min)
    else:
        texto = str(valor).strip()
        resultado = parse_datetime(texto)
        if resultado is None:
            dia = parse_date(texto)
            if dia is None:
                return None
            resultado = datetime.combine(dia, time.min)
    if timezone.is_naive(resultado):
        resultado = timezone.make_aware(resultado, timezone.get_current_timezone())
    return resultado


def parse_float(valor):
    if valor in (None, ""):
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor).strip()
    if not texto:
        return None
    if "," in texto and "." not in texto:
        texto = texto.replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def texto(valor) -> str:
    if valor is None:
        return ""
    return re.sub(r"\s+", " ", str(valor)).strip()


def _limitar(valor, limite: int) -> str:
    """Evita erro de banco se a origem devolver texto acima do max_length."""
    return texto(valor)[:limite]


def derivar_status(data_fim, data_cancelamento) -> str:
    """RN-BI-01: cancelamento tem precedência; depois encerramento; senão aberto."""
    if data_cancelamento not in (None, ""):
        return Chamado.Status.CANCELADO
    if data_fim not in (None, ""):
        return Chamado.Status.ENCERRADO
    return Chamado.Status.ABERTO


@contextmanager
def _sync_lock():
    """Lock distribuído no Postgres; fallback de cache no SQLite de desenvolvimento."""
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [LOCK_ADVISORY_KEY])
            adquirido = cursor.fetchone()[0]
        if not adquirido:
            raise SyncEmAndamento("Já existe uma sincronização SGC em andamento.")
        try:
            yield
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_unlock(%s)", [LOCK_ADVISORY_KEY])
    else:
        # LocMemCache não é compartilhado entre workers; em dev (runserver) é
        # suficiente e mantém o comportamento testável sem serviço externo.
        if not cache.add(LOCK_CACHE_KEY, "1", timeout=settings.SGC_SYNC_LOCK_TTL):
            raise SyncEmAndamento("Já existe uma sincronização SGC em andamento.")
        try:
            yield
        finally:
            cache.delete(LOCK_CACHE_KEY)


def _upsert_chamado(item: dict) -> bool:
    if not isinstance(item, dict):
        return False
    try:
        ocor_id = int(item.get("OcorId"))
    except (TypeError, ValueError):
        return False

    data_fim = parse_data_hora(item.get("DataFim"))
    data_cancelamento = parse_data_hora(item.get("DataCancelamento"))
    defaults = {
        "numero": _limitar(item.get("OcorNumero"), 64),
        "site": _limitar(item.get("SiteDescricao"), 160),
        "titulo": _limitar(item.get("Titulo"), 500),
        "area": _limitar(item.get("AreaDescricao"), 200),
        "andamento": _limitar(item.get("Andamento"), 200),
        "classificacao": _limitar(item.get("Classificacao"), 200),
        "produto": _limitar(item.get("Produto"), 200),
        "solicitante_nome": _limitar(item.get("SolicitanteNome"), 200),
        "solicitante_email": _limitar(item.get("SolicitanteEmail"), 254),
        "po_nome": _limitar(item.get("PoNome"), 200),
        "po_email": _limitar(item.get("PoEmail"), 254),
        "tecnico_nome": _limitar(item.get("TecnicoNome"), 200),
        "tecnico_email": _limitar(item.get("TecnicoEmail"), 254),
        "tempo_aberto": parse_float(item.get("TempoAberto")),
        "data_abertura": parse_data_hora(item.get("DataAbertura")),
        "data_fim": data_fim,
        "data_cancelamento": data_cancelamento,
        "status": derivar_status(data_fim, data_cancelamento),
        "payload": item,
    }
    Chamado.objects.update_or_create(ocor_id=ocor_id, defaults=defaults)
    return True


def _finalizar(
    run: SyncRun,
    status: str,
    *,
    paginas: int,
    recebidos: int,
    upserts: int,
    mensagem: str = "",
):
    run.status = status
    run.paginas = paginas
    run.registros_recebidos = recebidos
    run.registros_upsert = upserts
    run.mensagem = mensagem[:2000]
    run.finalizado_em = timezone.now()
    run.save(
        update_fields=[
            "status",
            "paginas",
            "registros_recebidos",
            "registros_upsert",
            "mensagem",
            "finalizado_em",
        ]
    )


def sincronizar(
    *,
    client: SgcClient | None = None,
    origem: str = SyncRun.Origem.COMANDO,
    usuario=None,
    site: str | None = None,
    data_abertura: date | str | None = None,
    data_fechamento: date | str | None = None,
    page_size: int | None = None,
) -> SyncRun:
    """Executa a ingestão completa (ou parcial) sem apagar a base anterior."""
    inicio = _coerce_date(data_abertura, _coerce_date(settings.SGC_SYNC_START, date(2024, 1, 1)))
    fim = _coerce_date(data_fechamento, timezone.localdate())
    site = site or settings.SGC_SITE
    tamanho = page_size or settings.SGC_PAGE_SIZE

    with _sync_lock():
        run = SyncRun.objects.create(
            status=SyncRun.Status.EXECUTANDO,
            origem=origem,
            disparado_por=usuario if getattr(usuario, "is_authenticated", False) else None,
        )
        paginas = 0
        recebidos = 0
        upserts = 0
        inicio_execucao = _time.monotonic()
        try:
            cliente = client or SgcClient()
            for lote in cliente.iter_ocorrencias(
                site=site,
                data_abertura=inicio,
                data_fechamento=fim,
                page_size=tamanho,
                max_paginas=settings.SGC_MAX_PAGINAS,
            ):
                paginas += 1
                recebidos += len(lote)
                with transaction.atomic():
                    upserts_pagina = sum(1 for item in lote if _upsert_chamado(item))
                upserts += upserts_pagina
                if _time.monotonic() - inicio_execucao >= settings.SGC_SYNC_BUDGET_SECONDS:
                    raise SgcApiError(
                        "Orçamento de tempo da sincronização esgotado; "
                        "a base anterior foi preservada."
                    )
        except SgcApiError as exc:
            status = SyncRun.Status.PARCIAL if recebidos else SyncRun.Status.ERRO
            _finalizar(
                run, status, paginas=paginas, recebidos=recebidos,
                upserts=upserts, mensagem=str(exc),
            )
        except SgcError as exc:
            _finalizar(
                run, SyncRun.Status.ERRO, paginas=paginas, recebidos=recebidos,
                upserts=upserts, mensagem=str(exc),
            )
        except Exception as exc:
            _finalizar(
                run, SyncRun.Status.ERRO, paginas=paginas, recebidos=recebidos,
                upserts=upserts, mensagem=f"Erro inesperado: {exc}",
            )
            raise
        else:
            _finalizar(
                run, SyncRun.Status.OK, paginas=paginas, recebidos=recebidos,
                upserts=upserts,
            )
        return run
