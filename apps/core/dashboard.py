"""Agregações de apresentação do dashboard executivo (R2).

Funções puras: recebem as `linhas` já calculadas pela view (sem novas queries).
Farol alinhado ao painel anual (L20): ok ≥90 · parcial ≥50 · crítica <50.
Exibição de % nunca arredonda para cima (L24): não contradiz o farol.
"""
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP

from django.urls import reverse

from apps.core.decimals import ZERO, json_dumps_decimal, quantizar_financeiro
from apps.planning.services import faixa as faixa_anual

NIVEL_OK = "ok"
NIVEL_PARCIAL = "parcial"
NIVEL_CRITICA = "critica"
NIVEL_NEUTRA = "neutra"


def _nivel(percentual):
    return faixa_anual(percentual)


def _formatar_percentual(percentual):
    if percentual is None:
        return "—"
    texto = format(
        Decimal(percentual).quantize(Decimal("0.1"), rounding=ROUND_FLOOR).normalize(),
        "f",
    )
    return texto.replace(".", ",") + "%"


def kpi_por_pilar(linhas):
    """KPIs agregados por pilar: média de execução e contagens."""
    kpis = []
    for linha in linhas:
        itens = linha["itens"]
        percentuais = [i["percentual"] for i in itens if i["percentual"] is not None]
        com_meta = sum(1 for i in itens if i.get("meta") is not None)
        atingidos = sum(1 for i in itens if i["percentual"] is not None and i["percentual"] >= 100)
        pendentes = sum(1 for i in itens if i["realizado"] is None and i.get("meta") is not None)
        percentual = None
        if percentuais:
            percentual = sum(percentuais, Decimal("0")) / len(percentuais)
        barra_pct = min(
            Decimal(percentual) if percentual is not None else ZERO,
            Decimal("100"),
        ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        kpis.append(
            {
                "pilar": linha["pilar"],
                "percentual": percentual,
                "percentual_fmt": _formatar_percentual(percentual),
                "faixa": _nivel(percentual),
                "barra_pct": barra_pct,
                "com_meta": com_meta,
                "atingidos": atingidos,
                "pendentes": pendentes,
                "total": len(itens),
            }
        )
    return kpis


def heatmap_por_pilar(linhas):
    """Células de status por indicador (verde/amarelo/vermelho/cinza).

    Resumo conta só indicadores com meta: "N/M com execução ≥ 90%".
    """
    grupos = []
    for linha in linhas:
        celulas = []
        for item in linha["itens"]:
            indicador = item["indicador"]
            faixa = _nivel(item["percentual"])
            meta = item.get("meta")
            realizado = item.get("realizado")
            titulo = f"{indicador.nome}: "
            if item["percentual"] is None:
                titulo += "sem valor/meta"
            else:
                titulo += f"{realizado} de {meta} ({_formatar_percentual(item['percentual'])})"
            celulas.append({"codigo": indicador.codigo, "titulo": titulo,
                            "faixa": faixa, "com_meta": meta is not None})
        denominador = [c for c in celulas if c["com_meta"]]
        ok = sum(1 for c in denominador if c["faixa"] == NIVEL_OK)
        grupos.append(
            {
                "pilar": linha["pilar"],
                "celulas": celulas,
                "resumo": f"{ok}/{len(denominador)} indicadores com execução ≥ 90%",
            }
        )
    return grupos


def avisos_do_dashboard(periodo, pendencias, status_counts, total_pendencias):
    """Avisos críticos: pendências de aprovação e pilares com lacunas."""
    avisos = []
    if not periodo:
        return avisos
    enviados = (status_counts.get("ENVIADO") or {}).get("quantidade", 0)
    if enviados:
        avisos.append(
            {
                "texto": f"{enviados} lançamento{'s' if enviados != 1 else ''} aguardando aprovação em {periodo.rotulo}.",
                "acao": "Revisar",
                "url": reverse("entries:aprovacao", args=[periodo.pk]),
            }
        )
    for pendencia in pendencias:
        faltantes = pendencia["faltantes"]
        if faltantes:
            avisos.append(
                {
                    "texto": (
                        f"{pendencia['pilar'].nome}: {len(faltantes)} indicador"
                        f"{'es' if len(faltantes) != 1 else ''} sem lançamento aprovado."
                    ),
                    "acao": "Abrir pilar",
                    "url": reverse("core:pilar", args=[pendencia["pilar"].pk]),
                }
            )
    if periodo.status in ("ABERTO", "REABERTO") and not total_pendencias:
        avisos.append(
            {
                "texto": f"Período {periodo.rotulo} aberto sem pendências bloqueantes.",
                "acao": "Fechar",
                "url": reverse("core:dashboard"),
            }
        )
    return avisos


def graficos_dados(chart_mensal, chart_financeiro):
    """Serializa os dados dos gráficos como JSON numérico exato em ``Decimal``."""
    mensal = [
        {
            "rotulo": p["rotulo"],
            "captado": quantizar_financeiro(p["captado"] or ZERO),
            "executado": quantizar_financeiro(p["executado"] or ZERO),
        }
        for p in chart_mensal
    ]
    financeiro = [
        {
            "nome": p["nome"],
            "captado": quantizar_financeiro(p["captado"] or ZERO),
            "executado": quantizar_financeiro(p["executado"] or ZERO),
        }
        for p in chart_financeiro
    ]
    return json_dumps_decimal(mensal), json_dumps_decimal(financeiro)
