"""Geometria SVG genérica de barras agrupadas (L20) — funções puras.

`apps/planning/charts.py` delega para cá (saída idêntica); mensal/semestral
usam direto com rótulos de mês/pilar. Templates emitem o SVG a partir destes
dicionários; nenhuma matemática vive no template. Cálculos numéricos usam
``Decimal`` e saem arredondados com ponto decimal (SVG não aceita vírgula).
"""
from decimal import Decimal, ROUND_HALF_UP

ALTURA_MINIMA = Decimal("1.5")
OPACIDADE_DIM = 0.3
_DOIS_DEC = Decimal("0.01")
_UM = Decimal("1")
_FATOR_TETO = Decimal("1.18")
_FATOR_BARRA = Decimal("0.3")
_MEIO = Decimal("0.5")
_DOIS = Decimal("2")
_QUATRO = Decimal("4")


def _num(v) -> Decimal:
    if v is None:
        return Decimal("0")
    if isinstance(v, Decimal):
        return v
    return Decimal(str(v))


def _q2(v: Decimal) -> Decimal:
    return v.quantize(_DOIS_DEC, rounding=ROUND_HALF_UP)


def _barra(x_esq: Decimal, valor, teto: Decimal, plot_h: Decimal, base_y: Decimal, larg_barra: Decimal):
    numerico = _num(valor)
    h = max(ALTURA_MINIMA, numerico / teto * plot_h) if numerico > 0 else ALTURA_MINIMA
    y = base_y - h
    return {
        "x": _q2(x_esq),
        "y": _q2(y),
        "w": _q2(larg_barra),
        "h": _q2(h),
        "valor": valor,
        "disponivel": valor is not None,
        "cx": _q2(x_esq + larg_barra / _DOIS),
        "ry": _q2(y - _QUATRO),
    }


def geometria_barras(eixos, serie_a, serie_b, destaque, *, largura, altura, pad,
                     larg_barra_max, espaco, divisor=None):
    """N grupos de 2 barras (a × b); `eixos[i] = (linha1, linha2)`.

    `destaque`: índice da categoria selecionada ou None. `divisor`: índice da
    categoria acumulada (linha tracejada à esquerda dela) ou None.
    """
    n = len(eixos)
    valores_a = list(serie_a)
    valores_b = list(serie_b)
    vals_a = [_num(v) for v in valores_a]
    vals_b = [_num(v) for v in valores_b]
    if len(vals_a) != n or len(vals_b) != n:
        raise ValueError(
            f"séries com {len(vals_a)}/{len(vals_b)} valores para {n} rótulos")
    teto = max([_UM, *vals_a, *vals_b]) * _FATOR_TETO
    pad_esq = _num(pad["esq"])
    pad_dir = _num(pad["dir"])
    pad_topo = _num(pad["topo"])
    pad_base = _num(pad["base"])
    plot_w = _num(largura) - pad_esq - pad_dir
    plot_h = _num(altura) - pad_topo - pad_base
    base_y = pad_topo + plot_h
    larg_grupo = plot_w / Decimal(n)
    larg_barra = min(_num(larg_barra_max), larg_grupo * _FATOR_BARRA)
    espaco_d = _num(espaco)

    grupos = []
    for i in range(n):
        centro = pad_esq + larg_grupo * (Decimal(i) + _MEIO)
        sel = destaque is not None and i == destaque
        grupos.append({
            "eixo": eixos[i],
            "cx_eixo": _q2(centro),
            "a": _barra(centro - espaco_d / _DOIS - larg_barra, valores_a[i],
                        teto, plot_h, base_y, larg_barra),
            "b": _barra(centro + espaco_d / _DOIS, valores_b[i],
                        teto, plot_h, base_y, larg_barra),
            "opacidade": 1 if (destaque is None or sel) else OPACIDADE_DIM,
            "destaque": sel,
            "divisor": divisor is not None and i == divisor,
            "divisor_x": _q2(pad_esq + larg_grupo * Decimal(divisor))
            if divisor is not None else Decimal("0.00"),
        })
    return {
        "largura": largura, "altura": altura, "base_y": _q2(base_y),
        "topo_y": pad["topo"], "divisor_y1": pad["topo"] - 6,
        "eixo_y1": altura - pad["base"] + 18,
        "eixo_y2": altura - pad["base"] + 31,
        "base_x1": pad["esq"], "base_x2": largura - pad["dir"],
        "grupos": grupos,
    }
