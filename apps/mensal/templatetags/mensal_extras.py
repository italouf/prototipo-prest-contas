from decimal import Decimal
from django import template

register = template.Library()


def _fmt_ptbr(valor: Decimal, casas: int = 2) -> str:
    fmt = f"{{:,.{casas}f}}".format(valor)
    return fmt.replace(",", "X").replace(".", ",").replace("X", ".")


@register.filter
def fmt_indicador(valor, tipo="INT"):
    if valor is None:
        return "—"
    try:
        dec = Decimal(str(valor))
    except Exception:
        return str(valor)
    if tipo == "MON":
        return f"R$ {_fmt_ptbr(dec, 2)}"
    if tipo == "PCT":
        return f"{_fmt_ptbr(dec * Decimal('100'), 2)}%"
    return _fmt_ptbr(dec.quantize(Decimal("1")), 0)


@register.filter
def fmt_input(valor, tipo="INT"):
    if valor is None:
        return ""
    try:
        dec = Decimal(str(valor))
    except Exception:
        return str(valor)
    if tipo == "MON":
        return f"{dec.quantize(Decimal('0.01')):.2f}".replace(".", ",")
    if tipo == "PCT":
        return f"{(dec * Decimal('100')).quantize(Decimal('0.01')):.2f}".replace(".", ",")
    return str(int(dec.quantize(Decimal("1"))))


@register.filter
def fmt_pct_ratio(valor):
    if valor is None:
        return "—"
    try:
        dec = Decimal(str(valor)) * Decimal("100")
    except Exception:
        return "—"
    return f"{_fmt_ptbr(dec, 1)}%"
