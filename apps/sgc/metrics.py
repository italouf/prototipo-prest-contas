"""Agregações do BI SGC feitas no ORM/Python, sem chamada à API no request."""
from __future__ import annotations

from datetime import date, datetime
from statistics import mean

from django.conf import settings
from django.db.models import Count, Q, QuerySet
from django.utils import timezone

from .kanban import SLUGS, valores_da_coluna
from .models import Chamado, SyncRun

MESES = ("jan", "fev", "mar", "abr", "mai", "jun",
         "jul", "ago", "set", "out", "nov", "dez")
STATUS_VALIDOS = {valor for valor, _ in Chamado.Status.choices}


def _data(valor):
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def _local_date(valor):
    if valor is None:
        return None
    if timezone.is_aware(valor):
        return timezone.localtime(valor).date()
    return valor.date()


def _mes(ano: int, mes: int) -> tuple[int, int]:
    return ano, mes


def _somar_meses(ano: int, mes: int, delta: int) -> tuple[int, int]:
    indice = ano * 12 + (mes - 1) + delta
    return indice // 12, indice % 12 + 1


def _rotulo_mes(ano: int, mes: int) -> str:
    return f"{MESES[mes - 1]}/{str(ano)[2:]}"


def _periodo(params):
    de = _texto(params, "de")
    ate = _texto(params, "ate")
    if not de and not ate:
        return None, None, False
    try:
        inicio = date.fromisoformat(de) if de else None
        fim = date.fromisoformat(ate) if ate else None
    except ValueError:
        return None, None, True
    if inicio is None or fim is None or inicio > fim:
        return None, None, True
    return inicio, fim, False


def _texto(params, chave: str) -> str:
    valor = params.get(chave, "") if params is not None else ""
    return str(valor or "").strip()


def filtrar_chamados(params) -> QuerySet:
    qs = Chamado.objects.all()
    inicio, fim, _incompleto = _periodo(params)
    if inicio and fim:
        qs = qs.filter(data_abertura__date__gte=inicio, data_abertura__date__lte=fim)

    for campo in ("area", "classificacao", "produto", "andamento", "tecnico"):
        valor = _texto(params, campo)
        if valor:
            qs = qs.filter(**{f"{campo}_nome" if campo == "tecnico" else campo: valor})

    solicitante = _texto(params, "solicitante")
    if solicitante:
        qs = qs.filter(solicitante_nome__icontains=solicitante)

    coluna = _texto(params, "coluna")
    if coluna in SLUGS:
        valores = valores_da_coluna(coluna)
        qs = qs.filter(andamento__in=valores) if valores else qs.none()

    status = _texto(params, "status").upper()
    if status in STATUS_VALIDOS:
        qs = qs.filter(status=status)

    busca = _texto(params, "q")
    if busca:
        qs = qs.filter(Q(numero__icontains=busca) | Q(titulo__icontains=busca))
    return qs


def opcoes_filtros() -> dict:
    def distintos(campo):
        return list(
            Chamado.objects.exclude(**{campo: ""})
            .values_list(campo, flat=True)
            .distinct()
            .order_by(campo)
        )

    return {
        "areas": distintos("area"),
        "classificacoes": distintos("classificacao"),
        "produtos": distintos("produto"),
        "andamentos": distintos("andamento"),
        "tecnicos": distintos("tecnico_nome"),
        "status": [rotulo for _valor, rotulo in Chamado.Status.choices],
    }


def _distribuicao(qs, campo: str, limite: int | None = None):
    consulta = (
        qs.exclude(**{campo: ""})
        .values(campo)
        .annotate(total=Count("pk"))
        .order_by("-total", campo)
    )
    linhas = consulta[:limite] if limite else consulta
    return [{"rotulo": linha[campo], "total": linha["total"]} for linha in linhas]


def _serie_mensal(qs, hoje: date):
    datas = []
    for abertura, fim in qs.values_list("data_abertura", "data_fim"):
        if abertura:
            datas.append(_local_date(abertura))
        if fim:
            datas.append(_local_date(fim))
    if datas:
        inicio = min(datas).replace(day=1)
        fim = max(max(datas), hoje).replace(day=1)
    else:
        inicio = date(*_somar_meses(hoje.year, hoje.month, -11), 1)
        fim = hoje.replace(day=1)
    if (fim.year - inicio.year) * 12 + (fim.month - inicio.month) > 35:
        inicio = date(*_somar_meses(fim.year, fim.month, -35), 1)

    serie = {}
    ano, mes = inicio.year, inicio.month
    while (ano, mes) <= (fim.year, fim.month):
        chave = f"{ano:04d}-{mes:02d}"
        serie[chave] = {
            "chave": chave,
            "rotulo": _rotulo_mes(ano, mes),
            "aberturas": 0,
            "encerramentos": 0,
        }
        ano, mes = _somar_meses(ano, mes, 1)

    for abertura, fim_chamado, status in qs.values_list(
        "data_abertura", "data_fim", "status"
    ):
        if abertura:
            chave = _local_date(abertura).strftime("%Y-%m")
            if chave in serie:
                serie[chave]["aberturas"] += 1
        if fim_chamado and status == Chamado.Status.ENCERRADO:
            chave = _local_date(fim_chamado).strftime("%Y-%m")
            if chave in serie:
                serie[chave]["encerramentos"] += 1
    return list(serie.values())


def _aging(qs, hoje: date):
    valores = [0, 0, 0, 0]
    for abertura in qs.filter(status=Chamado.Status.ABERTO).values_list(
        "data_abertura", flat=True
    ):
        if abertura is None:
            continue
        dias = (hoje - _local_date(abertura)).days
        if dias <= 7:
            valores[0] += 1
        elif dias <= 15:
            valores[1] += 1
        elif dias <= 30:
            valores[2] += 1
        else:
            valores[3] += 1
    return {
        "rotulos": ["≤7 dias", "8–15 dias", "16–30 dias", ">30 dias"],
        "valores": valores,
    }


def _kpis(qs, hoje: date):
    total = qs.count()
    backlog = qs.filter(status=Chamado.Status.ABERTO).count()
    encerrados = qs.filter(status=Chamado.Status.ENCERRADO).count()
    cancelados = qs.filter(status=Chamado.Status.CANCELADO).count()

    tempos = [
        (fim - abertura).total_seconds() / 86400
        for abertura, fim in qs.filter(
            status=Chamado.Status.ENCERRADO,
            data_abertura__isnull=False,
            data_fim__isnull=False,
        ).values_list("data_abertura", "data_fim")
        if fim >= abertura
    ]
    idades = [
        (hoje - _local_date(abertura)).days
        for abertura in qs.filter(
            status=Chamado.Status.ABERTO, data_abertura__isnull=False
        ).values_list("data_abertura", flat=True)
    ]
    return {
        "total": total,
        "backlog": backlog,
        "encerrados": encerrados,
        "cancelados": cancelados,
        "cancelados_pct": round(cancelados / total * 100, 2) if total else 0.0,
        "tempo_medio_resolucao": round(mean(tempos), 2) if tempos else None,
        "idade_media_backlog": round(mean(idades), 2) if idades else None,
    }


def _tecnicos(qs):
    linhas = (
        qs.exclude(tecnico_nome="")
        .values("tecnico_nome")
        .annotate(
            abertos=Count("pk", filter=Q(status=Chamado.Status.ABERTO)),
            resolvidos=Count("pk", filter=Q(status=Chamado.Status.ENCERRADO)),
        )
        .order_by("-resolvidos", "-abertos", "tecnico_nome")[:10]
    )
    return [
        {
            "rotulo": linha["tecnico_nome"],
            "abertos": linha["abertos"],
            "resolvidos": linha["resolvidos"],
        }
        for linha in linhas
    ]


def _minutos_desde(valor) -> int:
    if timezone.is_naive(valor):
        valor = timezone.make_aware(valor, timezone.get_current_timezone())
    return max(0, int((timezone.now() - valor).total_seconds() // 60))


def _sincronizacao():
    ultima = (
        SyncRun.objects.filter(finalizado_em__isnull=False)
        .order_by("-finalizado_em")
        .first()
    )
    if ultima is None:
        return None, None, True
    ultima_ok = (
        SyncRun.objects.filter(
            finalizado_em__isnull=False, status=SyncRun.Status.OK
        )
        .order_by("-finalizado_em")
        .first()
    )
    referencia = ultima
    if ultima.status == SyncRun.Status.ERRO and ultima_ok is not None:
        referencia = ultima_ok
    minutos = _minutos_desde(referencia.finalizado_em)
    # PARCIAL/ERRO deixam a base incompleta, mesmo que o relógio seja recente.
    stale = (
        ultima.status != SyncRun.Status.OK
        or ultima_ok is None
        or minutos > settings.SGC_STALE_MINUTES
    )
    return ultima, minutos, stale


def resumo_dashboard(params, hoje: date | None = None) -> dict:
    """Monta todo o contexto de métricas do painel para os filtros correntes."""
    hoje = hoje or timezone.localdate()
    qs = filtrar_chamados(params)
    inicio, fim, incompleto = _periodo(params)
    ultima, minutos, stale = _sincronizacao()
    filtros = {
        "de": _texto(params, "de"),
        "ate": _texto(params, "ate"),
        "area": _texto(params, "area"),
        "classificacao": _texto(params, "classificacao"),
        "produto": _texto(params, "produto"),
        "andamento": _texto(params, "andamento"),
        "tecnico": _texto(params, "tecnico"),
        "solicitante": _texto(params, "solicitante"),
        "coluna": _texto(params, "coluna"),
        "status": _texto(params, "status").upper(),
        "q": _texto(params, "q"),
    }
    return {
        "kpis": _kpis(qs, hoje),
        "aging": _aging(qs, hoje),
        "serie_mensal": _serie_mensal(qs, hoje),
        "distribuicoes": {
            "area": _distribuicao(qs, "area"),
            "classificacao": _distribuicao(qs, "classificacao"),
            "andamento": _distribuicao(qs, "andamento"),
            "produto": _distribuicao(qs, "produto", limite=10),
        },
        "tecnicos": _tecnicos(qs),
        "opcoes": opcoes_filtros(),
        "filtros": filtros,
        "filtro_periodo_incompleto": incompleto,
        "periodo_aplicado": bool(inicio and fim),
        "ultima_sincronizacao": ultima,
        "sync_minutos": minutos,
        "stale": stale,
        "status_choices": Chamado.Status.choices,
    }
