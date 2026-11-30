"""Carga inicial idempotente da competência Outubro/2026 a partir da planilha oficial EMBRAPII."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Dict, Optional

from django.db import transaction
from openpyxl import load_workbook

from .catalog import INDICADORES_POR_ROW
from .models import (
    AcompanhamentoMensalEmbrapii,
    IndicadorMensalEmbrapii,
    ItemKanbanMensal,
)
from .xlsx_exporter import resolver_template_mensal_path

EIXOS_VALIDOS = {c[0] for c in ItemKanbanMensal.EIXO_CHOICES}
STATUS_VALIDOS = {c[0] for c in ItemKanbanMensal.STATUS_CHOICES}
PRIORIDADES_VALIDAS = {c[0] for c in ItemKanbanMensal.PRIORIDADE_CHOICES}


def _normalizar_status(valor) -> str:
    txt = str(valor or "").strip()
    if txt in STATUS_VALIDOS:
        return txt
    low = txt.lower()
    if "execu" in low:
        return "Em execução"
    if "conclu" in low:
        return "Concluído"
    return "Backlog"


def _normalizar_prioridade(valor) -> str:
    txt = str(valor or "").strip()
    if txt in PRIORIDADES_VALIDAS:
        return txt
    low = txt.lower()
    if low.startswith("alt"):
        return "Alta"
    if low.startswith("méd") or low.startswith("med"):
        return "Média"
    if low.startswith("bai"):
        return "Baixa"
    return ""


def _normalizar_data(valor) -> Optional[date]:
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return None


def _para_decimal(valor) -> Optional[Decimal]:
    if valor is None or isinstance(valor, bool):
        return None
    if isinstance(valor, (int, float, Decimal)):
        return Decimal(str(valor))
    txt = str(valor).strip()
    if not txt or txt == "-" or txt.startswith("#"):
        return None
    try:
        return Decimal(txt.replace(",", "."))
    except (InvalidOperation, ValueError):
        return None


@transaction.atomic
def importar_base_planilha_mensal(
    caminho: Optional[Path] = None,
    usuario=None,
    forcar_kanban: bool = False,
) -> Dict[str, int]:
    """Importa a competência-base (10/2026) e os 97 itens reais do Kanban Estratégico."""
    xlsx_path = Path(caminho) if caminho else resolver_template_mensal_path()
    wb = load_workbook(xlsx_path, data_only=True)

    ws_prev = wb["Prévia mensal"]
    ano = int(ws_prev["B6"].value or 2026)
    mes_reuniao = int(ws_prev["D6"].value or 11)
    mes_dados = int(ws_prev["D9"].value or 10)
    centro = str(ws_prev["B3"].value or "QuIIN").strip() or "QuIIN"
    competencia = date(ano, mes_dados, 1)

    acomp, criado = AcompanhamentoMensalEmbrapii.objects.get_or_create(
        competencia=competencia,
        defaults={
            "centro_competencia": centro,
            "mes_reuniao": mes_reuniao,
            "criado_por": usuario,
            "atualizado_por": usuario,
        },
    )

    indicadores_salvos = 0
    for row_num, spec in INDICADORES_POR_ROW.items():
        if spec.is_formula_h:
            continue
        obs = str(ws_prev.cell(row_num, 14).value or "").strip()
        val_h = _para_decimal(ws_prev.cell(row_num, 8).value)
        # Apenas grava valor_manual inicial para indicadores manuais ou semestrais sem base dashboard
        # (indicadores conciliados com Dashboard continuam 100% vivos da Base Operacional!)
        deve_gravar_valor = (
            spec.fonte_primaria in ("MANUAL", "SEMESTRAL")
            and val_h is not None
        )
        if not deve_gravar_valor and not obs:
            continue
        ind, ind_criado = IndicadorMensalEmbrapii.objects.get_or_create(
            acompanhamento=acomp,
            codigo=spec.codigo,
            defaults={
                "valor_manual": val_h if deve_gravar_valor else None,
                "usar_valor_manual": False,
                "observacao": obs,
                "atualizado_por": usuario,
            },
        )
        if ind_criado:
            indicadores_salvos += 1

    kanban_importados = 0
    if forcar_kanban or not acomp.itens_kanban.exists():
        if forcar_kanban:
            acomp.itens_kanban.filter(origem_tipo="IMPORTACAO_BASE").delete()
        ws_k = wb["Kanban Estratégico"]
        novos = []
        ordem = 1
        for r in range(12, ws_k.max_row + 1):
            eixo = str(ws_k.cell(r, 2).value or "").strip()
            desc = str(ws_k.cell(r, 3).value or "").strip()
            if not eixo and not desc:
                continue
            if eixo not in EIXOS_VALIDOS:
                eixo = "Ações Estratégicas"
            novos.append(
                ItemKanbanMensal(
                    acompanhamento=acomp,
                    eixo=eixo,
                    descricao=desc,
                    status=_normalizar_status(ws_k.cell(r, 4).value),
                    prioridade=_normalizar_prioridade(ws_k.cell(r, 5).value),
                    data_backlog=_normalizar_data(ws_k.cell(r, 6).value),
                    data_execucao=_normalizar_data(ws_k.cell(r, 7).value),
                    data_concluido=_normalizar_data(ws_k.cell(r, 8).value),
                    observacoes=str(ws_k.cell(r, 9).value or "").strip(),
                    origem_tipo="IMPORTACAO_BASE",
                    origem_chave=f"seed_r{r}",
                    ordem=ordem,
                    criado_por=usuario,
                    atualizado_por=usuario,
                )
            )
            ordem += 1
        if novos:
            ItemKanbanMensal.objects.bulk_create(novos)
            kanban_importados = len(novos)

    wb.close()
    return {
        "acompanhamento_id": acomp.pk,
        "criado": int(criado),
        "indicadores_salvos": indicadores_salvos,
        "kanban_importados": kanban_importados,
    }
