"""Utilitários centrais de precisão Decimal para dados financeiros do Portal QuIIN.

Garante que valores monetários e numéricos financeiros sejam parseados,
calculados, formatados e serializados em ``decimal.Decimal`` (aritmética
decimal exata), evitando conversões intermediárias para ``float`` binário
(IEEE-754) e mutações acidentais de ``<input type="number" step="0.01">``.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import json
import re
from typing import Any

from django import forms
from django.core.exceptions import ValidationError

ZERO = Decimal("0")
CENTAVO = Decimal("0.01")

_NUMERO_RE = re.compile(r"^[+-]?\d[\d.,]*$")
_MILHAR_PONTO_RE = re.compile(r"^[+-]?\d{1,3}(?:\.\d{3})+$")
_MILHAR_VIRGULA_RE = re.compile(r"^[+-]?\d{1,3}(?:,\d{3})+$")


def _limpar_texto_decimal(bruto: str) -> str:
    texto = (
        str(bruto)
        .replace("\u00a0", "")
        .replace("R$", "")
        .replace("r$", "")
        .replace(" ", "")
        .strip()
    )
    if not texto:
        return ""
    if not _NUMERO_RE.match(texto):
        raise InvalidOperation(f"Formato numérico inválido: {bruto!r}")

    tem_virgula = "," in texto
    tem_ponto = "." in texto

    if tem_virgula and tem_ponto:
        if texto.rfind(",") > texto.rfind("."):
            # Padrão pt-BR: 1.234.567,89
            inteiro, dec = texto.rsplit(",", 1)
            if "." in inteiro and not _MILHAR_PONTO_RE.match(inteiro):
                raise InvalidOperation(f"Separador de milhar inválido: {bruto!r}")
            return f"{inteiro.replace('.', '')}.{dec}"
        # Padrão en-US: 1,234,567.89
        inteiro, dec = texto.rsplit(".", 1)
        if "," in inteiro and not _MILHAR_VIRGULA_RE.match(inteiro):
            raise InvalidOperation(f"Separador de milhar inválido: {bruto!r}")
        return f"{inteiro.replace(',', '')}.{dec}"

    if tem_virgula:
        if texto.count(",") == 1:
            return texto.replace(",", ".")
        if _MILHAR_VIRGULA_RE.match(texto):
            return texto.replace(",", "")
        raise InvalidOperation(f"Separador decimal inválido: {bruto!r}")

    if tem_ponto and texto.count(".") > 1:
        if _MILHAR_PONTO_RE.match(texto):
            return texto.replace(".", "")
        raise InvalidOperation(f"Separador decimal inválido: {bruto!r}")

    return texto


def para_decimal_seguro(
    valor: Any,
    *,
    casas: int | None = None,
    permitir_negativo: bool = True,
    rounding: str = ROUND_HALF_UP,
) -> Decimal | None:
    """Converte número ou texto (pt-BR ou ISO) para ``Decimal`` exato.

    Retorna ``None`` para ``None`` ou string vazia. Levanta ``InvalidOperation``
    quando o valor for inválido, não finito ou negativo (se ``permitir_negativo=False``).
    """
    if valor is None:
        return None
    if isinstance(valor, bool):
        raise InvalidOperation("Booleano não é valor decimal.")
    if isinstance(valor, Decimal):
        dec = valor
    elif isinstance(valor, int):
        dec = Decimal(valor)
    elif isinstance(valor, float):
        dec = Decimal(str(valor))
    else:
        limpo = _limpar_texto_decimal(str(valor))
        if limpo == "":
            return None
        dec = Decimal(limpo)

    if not dec.is_finite():
        raise InvalidOperation("Valor decimal não finito.")
    if not permitir_negativo and dec < ZERO:
        raise InvalidOperation("Valor negativo não permitido.")
    if casas is not None:
        passo = Decimal(1).scaleb(-casas)
        dec = dec.quantize(passo, rounding=rounding)
    return dec


def quantizar_financeiro(
    valor: Any,
    casas: int = 2,
    *,
    rounding: str = ROUND_HALF_UP,
) -> Decimal:
    """Converte para ``Decimal`` e quantiza com ``ROUND_HALF_UP`` (padrão 2 casas)."""
    dec = para_decimal_seguro(valor, casas=casas, permitir_negativo=True, rounding=rounding)
    if dec is None:
        return ZERO.quantize(Decimal(1).scaleb(-casas), rounding=rounding)
    return dec


def formatar_decimal_ptbr(valor: Any, casas: int = 2) -> str:
    """Formata ``Decimal`` no padrão brasileiro (ex.: ``100000`` -> ``100.000,00``)."""
    if valor is None or valor == "":
        return "—"
    dec = quantizar_financeiro(valor, casas=casas)
    texto = f"{dec:,.{casas}f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def formatar_moeda_ptbr(valor: Any) -> str:
    """Formata ``Decimal`` em reais no padrão brasileiro (ex.: ``R$ 100.000,00``)."""
    if valor is None or valor == "":
        return "—"
    return f"R$ {formatar_decimal_ptbr(valor, casas=2)}"


def _normalizar_decimal_json(valor: Decimal) -> str:
    """Retorna representação JSON numérica exata de um ``Decimal`` sem passar por ``float``."""
    if not valor.is_finite():
        raise ValueError(f"Decimal não finito não pode ser serializado em JSON: {valor!r}")
    texto = format(valor, "f")
    if "." in texto:
        texto = texto.rstrip("0").rstrip(".") or "0"
    if texto == "-0":
        return "0"
    return texto


def _serializar_json_decimal(obj: Any, *, indent: int | None, nivel: int, ensure_ascii: bool) -> str:
    if obj is None or isinstance(obj, (bool, int, str)):
        return json.dumps(obj, ensure_ascii=ensure_ascii)
    if isinstance(obj, Decimal):
        return _normalizar_decimal_json(obj)
    if isinstance(obj, float):
        return _normalizar_decimal_json(Decimal(str(obj)))

    if isinstance(obj, (list, tuple)):
        if not obj:
            return "[]"
        itens = [
            _serializar_json_decimal(item, indent=indent, nivel=nivel + 1, ensure_ascii=ensure_ascii)
            for item in obj
        ]
        if indent is None:
            return "[" + ", ".join(itens) + "]"
        pad = " " * (indent * (nivel + 1))
        pad_fim = " " * (indent * nivel)
        return "[\n" + ",\n".join(f"{pad}{item}" for item in itens) + f"\n{pad_fim}]"

    if isinstance(obj, dict):
        if not obj:
            return "{}"
        pares = []
        for chave, valor in obj.items():
            k = json.dumps(str(chave), ensure_ascii=ensure_ascii)
            v = _serializar_json_decimal(valor, indent=indent, nivel=nivel + 1, ensure_ascii=ensure_ascii)
            pares.append(f"{k}: {v}")
        if indent is None:
            return "{" + ", ".join(pares) + "}"
        pad = " " * (indent * (nivel + 1))
        pad_fim = " " * (indent * nivel)
        return "{\n" + ",\n".join(f"{pad}{par}" for par in pares) + f"\n{pad_fim}" + "}"

    return json.dumps(obj, ensure_ascii=ensure_ascii, default=str)


def json_dumps_decimal(obj: Any, *, ensure_ascii: bool = True, indent: int | None = None) -> str:
    """Serializa estruturas com ``Decimal`` para JSON numérico exato sem conversão ``float``."""
    return _serializar_json_decimal(obj, indent=indent, nivel=0, ensure_ascii=ensure_ascii)


class DecimalPtBrFormField(forms.DecimalField):
    """Campo ``DecimalField`` imune ao scroll-wheel de ``<input type="number">``.

    Renderiza ``<input type="text" inputmode="decimal">`` aceitando entradas
    tanto no padrão brasileiro (``100.000,00``, ``100000,00``, ``R$ 100.000,00``)
    quanto no padrão simples/ISO (``100000``, ``100000.00``), convertendo
    diretamente para ``decimal.Decimal`` exato.
    """

    widget = forms.TextInput

    def __init__(self, *args, **kwargs):
        widget = kwargs.pop("widget", None)
        if widget is None:
            decimal_places = kwargs.get("decimal_places")
            placeholder = "0,00" if decimal_places in (None, 2) else "0"
            widget = forms.TextInput(
                attrs={
                    "inputmode": "decimal",
                    "autocomplete": "off",
                    "placeholder": placeholder,
                    "data-decimal-input": "1",
                }
            )
        kwargs["widget"] = widget
        super().__init__(*args, **kwargs)

    def to_python(self, value):
        if value in self.empty_values:
            return None
        try:
            dec = para_decimal_seguro(value, permitir_negativo=True)
        except InvalidOperation as exc:
            raise ValidationError(self.error_messages["invalid"], code="invalid") from exc
        if dec is None:
            return None
        return dec

    def prepare_value(self, value):
        if isinstance(value, str):
            return value
        if isinstance(value, (Decimal, int)):
            casas = self.decimal_places if self.decimal_places is not None else 2
            return formatar_decimal_ptbr(value, casas=casas)
        return super().prepare_value(value)
