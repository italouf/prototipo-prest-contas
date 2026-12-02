"""Núcleo puro do Kanban somente leitura do BI SGC (L7).

Não chama a API, não altera dados e não depende de migration. A coluna é
derivada do `Andamento` normalizado; os KPIs continuam usando o status
derivado por datas (RN-BI-01).
"""
from __future__ import annotations

from datetime import date, datetime, time
import re
import unicodedata

from django.utils import timezone

from .models import Chamado

COLUNAS = (
    ("fila", "Fila"),
    ("andamento", "Em andamento"),
    ("aguardando", "Aguardando"),
    ("concluido", "Concluído"),
    ("cancelado", "Cancelado"),
    ("outros", "Outros"),
)

MAPA = {
    "backlog": "fila",
    "em atendimento": "andamento",
    "em analise": "andamento",
    "aguardando solicitante": "aguardando",
    "parado por questionamento": "aguardando",
    "concluido": "concluido",
    "encerrado": "concluido",
    "cancelado": "cancelado",
}

TERMINAIS = {"concluido", "cancelado"}
ATIVAS = {"fila", "andamento", "aguardando"}
SLUGS = {slug for slug, _rotulo in COLUNAS}


def normalizar(texto) -> str:
    """strip → casefold → NFKD sem combining → colapsar espaços."""
    if texto is None:
        return ""
    valor = str(texto).strip().casefold()
    valor = unicodedata.normalize("NFKD", valor)
    valor = "".join(caractere for caractere in valor if not unicodedata.combining(caractere))
    return re.sub(r"\s+", " ", valor).strip()


def coluna_de(andamento) -> str:
    """Mapeia o Andamento cru para uma coluna canônica; desconhecido → outros."""
    return MAPA.get(normalizar(andamento), "outros")


def valores_da_coluna(slug: str) -> list[str]:
    """Valores crus da base que pertencem à coluna, para o filtro ORM."""
    if slug not in SLUGS:
        return []
    brutos = (
        Chamado.objects.exclude(andamento="")
        .values_list("andamento", flat=True)
        .distinct()
        .order_by("andamento")
    )
    if slug == "outros":
        return [valor for valor in brutos if normalizar(valor) not in MAPA]
    return [valor for valor in brutos if MAPA.get(normalizar(valor)) == slug]


def divergente(coluna: str, status) -> bool:
    """Sinaliza divergência entre a coluna do Andamento e o status por datas."""
    aberto = str(status or "").upper() == Chamado.Status.ABERTO
    if coluna in TERMINAIS:
        return aberto
    if coluna in ATIVAS:
        return not aberto
    return False


def _timestamp(valor):
    if valor is None:
        return None
    if isinstance(valor, date) and not isinstance(valor, datetime):
        valor = datetime.combine(valor, time.min)
    if timezone.is_naive(valor):
        return timezone.make_aware(valor, timezone.get_current_timezone())
    return valor


def _dias(data_abertura, hoje: date):
    if data_abertura is None:
        return None
    if isinstance(data_abertura, datetime):
        dia = (
            timezone.localtime(data_abertura).date()
            if timezone.is_aware(data_abertura)
            else data_abertura.date()
        )
    else:
        dia = data_abertura
    return (hoje - dia).days


def _chave_ativa(linha):
    data = _timestamp(linha["data_abertura"])
    return (
        data is None,
        data.timestamp() if data else 0,
        -int(linha["ocor_id"]),
    )


def _chave_terminal(linha):
    data = _timestamp(linha["data_fim"] or linha["data_cancelamento"])
    return (
        data is None,
        -(data.timestamp()) if data else 0,
        -int(linha["ocor_id"]),
    )


def agrupar_kanban(qs, hoje: date | None = None, limite: int = 12) -> list[dict]:
    """Agrupa o queryset filtrado em colunas canônicas, sem N+1.

    Ativas usam abertura ascendente; terminais usam
    coalesce(data_fim, data_cancelamento) descendente. `outros` só aparece
    quando há valor desconhecido. Cada card contém apenas os campos permitidos
    (sem e-mail/PII).
    """
    hoje = hoje or timezone.localdate()
    linhas = list(
        qs.values(
            "ocor_id",
            "numero",
            "titulo",
            "area",
            "classificacao",
            "tecnico_nome",
            "andamento",
            "data_abertura",
            "data_fim",
            "data_cancelamento",
            "status",
        )
    )
    por_coluna = {slug: [] for slug, _rotulo in COLUNAS}
    for linha in linhas:
        por_coluna[coluna_de(linha["andamento"])].append(linha)

    resultado = []
    for slug, rotulo in COLUNAS:
        linhas_coluna = por_coluna[slug]
        total = len(linhas_coluna)
        if slug == "outros" and total == 0:
            continue
        terminal = slug in TERMINAIS
        ordenadas = sorted(
            linhas_coluna,
            key=_chave_terminal if terminal else _chave_ativa,
        )
        cards = [
            {
                "ocor_id": linha["ocor_id"],
                "numero": linha["numero"],
                "titulo": linha["titulo"],
                "area": linha["area"],
                "classificacao": linha["classificacao"],
                "tecnico_nome": linha["tecnico_nome"],
                "dias": _dias(linha["data_abertura"], hoje),
                "data_fim": linha["data_fim"],
                "data_cancelamento": linha["data_cancelamento"],
                "status": linha["status"],
                "divergente": divergente(slug, linha["status"]),
            }
            for linha in ordenadas[:limite]
        ]
        resultado.append(
            {
                "slug": slug,
                "rotulo": rotulo,
                "total": total,
                "restante": max(0, total - len(cards)),
                "terminal": terminal,
                "cards": cards,
            }
        )
    return resultado
