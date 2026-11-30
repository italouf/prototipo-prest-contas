"""Geometria dos gráficos do painel anual (L2) — delega ao genérico (L20).

Os templates emitem o SVG a partir destes dicionários; nenhuma matemática
vive no template. O eixo anual mostra somente os quatro anos do programa;
totais acumulados ficam nos cards/tabelas, nunca como um quinto ano.
"""
from decimal import Decimal

from apps.core.charts import ALTURA_MINIMA, OPACIDADE_DIM, _num, _q2, geometria_barras

LARGURA_FONTE, ALTURA_FONTE = 430, 268
PAD_FONTE = {"esq": 8, "dir": 8, "topo": 26, "base": 46}
LARGURA_BARRA_MAX, ESPACO_BARRAS = 26, 5

LARGURA_CONSOL, ALTURA_CONSOL = 1100, 280
PAD_CONSOL = {"esq": 52, "dir": 20, "topo": 26, "base": 50}
LARGURA_BARRA_CONSOL, ESPACO_CONSOL = 44, 10

EIXOS_FONTE = (("Ano 1", "2024"), ("Ano 2", "2025"), ("Ano 3", "2026"),
               ("Ano 4", "2027"))


def geometria_fonte(serie_previsto, serie_executado, destaque):
    """Barras agrupadas (previsto × executado) nos quatro anos do programa.

    `destaque`: índice 0..3 da categoria selecionada ou None (todos os anos).
    """
    return geometria_barras(
        list(EIXOS_FONTE), serie_previsto, serie_executado, destaque,
        largura=LARGURA_FONTE, altura=ALTURA_FONTE, pad=PAD_FONTE,
        larg_barra_max=LARGURA_BARRA_MAX, espaco=ESPACO_BARRAS,
    )


def geometria_pilares_ppi(serie_recurso, serie_realizado):
    """Barras agrupadas do ciclo completo para os quatro pilares da TAB. 1."""
    return geometria_barras(
        (("AFCCT /", "PD&I"), ("FCRH", ""), ("ACS", ""),
         ("INFRAESTRUTURA", "")),
        serie_recurso, serie_realizado, None,
        largura=760, altura=310,
        pad={"esq": 12, "dir": 12, "topo": 42, "base": 54},
        larg_barra_max=30, espaco=40,
    )


def geometria_consolidado(series, destaque):
    """3 séries por ano (PPI/AT/Outras executados). `destaque`: 0..3 ou None."""
    nomes = list(series.keys())
    valores = {n: list(series[n]) for n in nomes}
    vals = {n: [_num(v) for v in valores[n]] for n in nomes}
    teto = max([Decimal("1"), *[v for serie in vals.values() for v in serie]]) * Decimal("1.12")
    pad_esq = Decimal(PAD_CONSOL["esq"])
    pad_dir = Decimal(PAD_CONSOL["dir"])
    pad_topo = Decimal(PAD_CONSOL["topo"])
    pad_base = Decimal(PAD_CONSOL["base"])
    plot_w = Decimal(LARGURA_CONSOL) - pad_esq - pad_dir
    plot_h = Decimal(ALTURA_CONSOL) - pad_topo - pad_base
    base_y = pad_topo + plot_h
    larg_grupo = plot_w / Decimal("4")
    larg_barra = Decimal(LARGURA_BARRA_CONSOL)
    espaco = Decimal(ESPACO_CONSOL)
    bloco = larg_barra * Decimal("3") + espaco * Decimal("2")

    grupos = []
    for i in range(4):
        centro = pad_esq + larg_grupo * (Decimal(i) + Decimal("0.5"))
        x0 = centro - bloco / Decimal("2")
        barras = []
        for j, nome in enumerate(nomes):
            valor = valores[nome][i]
            v = vals[nome][i]
            h = max(ALTURA_MINIMA, v / teto * plot_h) if v > 0 else ALTURA_MINIMA
            x_barra = x0 + Decimal(j) * (larg_barra + espaco)
            y_barra = base_y - h
            barras.append({
                "serie": nome, "valor": valor,
                "disponivel": valor is not None,
                "x": _q2(x_barra),
                "y": _q2(y_barra),
                "cx": _q2(x_barra + larg_barra / Decimal("2")),
                "ry": _q2(y_barra - Decimal("4")),
                "w": LARGURA_BARRA_CONSOL, "h": _q2(h),
            })
        sel = destaque is not None and i == destaque
        grupos.append({
            "eixo": f"Ano {i + 1}: {2024 + i}",
            "categoria": f"Ano {i + 1} {2024 + i}",
            "cx_eixo": _q2(centro),
            "barras": barras,
            "fundo": sel,
            "x0": _q2(centro - larg_grupo / Decimal("2") + Decimal("6")),
            "largura_fundo": _q2(larg_grupo - Decimal("12")),
            "opacidade": 1 if (destaque is None or sel) else OPACIDADE_DIM,
        })
    passo = teto / Decimal("4")
    linhas_grade = [
        {
            "valor": _q2(passo * Decimal(s)),
            "y": _q2(base_y - passo * Decimal(s) / teto * plot_h),
            "lx": PAD_CONSOL["esq"] - 8 - 4,
            "ly": _q2(base_y - passo * Decimal(s) / teto * plot_h + Decimal("4")),
        }
        for s in range(5)
    ]
    return {
        "largura": LARGURA_CONSOL, "altura": ALTURA_CONSOL, "base_y": _q2(base_y),
        "eixo_y": _q2(base_y + Decimal("22")), "grade_x": PAD_CONSOL["esq"] - 8,
        "grade_x2": LARGURA_CONSOL - PAD_CONSOL["dir"],
        "topo_y": PAD_CONSOL["topo"], "fundo_h": _q2(base_y - pad_topo),
        "grupos": grupos, "linhas_grade": linhas_grade, "series": nomes,
    }
