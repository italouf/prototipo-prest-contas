"""Motor de exportação .xlsx Lossless da Reunião de Acompanhamento Mensal EMBRAPII.

Preserva 100% de:
- Todas as fórmulas nativas (<f>), incluindo fórmulas compartilhadas, array formulas (D6) e COUNTIFS (H3:J8)
- Aba oculta 'base de metas'
- Tabela estruturada 'Tabela24' (xl/tables/table1.xml)
- Imagens/drawings, comentários encadeados (threadedComments), metadata.xml, validações e formatação condicional.
"""
from __future__ import annotations

from collections import OrderedDict
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from django.conf import settings
from openpyxl.utils.cell import column_index_from_string

from apps.semestral.xlsx_exporter import (
    CELL_RE,
    FORMULA_TAG_RE,
    ROW_RE,
    SHEET_DATA_RE,
    STYLE_ATTR_RE,
    _build_cell_xml,
    _enable_full_calc,
    _extract_sheet_guards,
    _map_sheet_paths,
)

from .catalog import INDICADORES_PREVIA
from .models import AcompanhamentoMensalEmbrapii
from .reconciler import calcular_previa_mensal

TEMPLATES_DIR = Path(settings.BASE_DIR) / "templates_embrapii" / "mensal"
FALLBACK_TEMPLATES_DIR = Path(settings.BASE_DIR) / "mockup" / "exemplos_arquivos" / "PREST_SEMESTRAL"
MANIFEST_PATH = TEMPLATES_DIR / "manifest.json"
DEFAULT_TEMPLATE_FILE = TEMPLATES_DIR / "acompanhamento_mensal_embrapii.xlsx"
FALLBACK_ORIGINAL_FILENAME = "Reunião de Acompanhamento Mensal EMBRAPII - OUTUBRO (1).xlsx"

KANBAN_ROW_START = 12
KANBAN_ROW_END_TEMPLATE = 2202
KANBAN_DEFAULT_STYLES = {
    "B": "67",
    "C": "68",
    "D": "68",
    "E": "68",
    "F": "69",
    "G": "69",
    "H": "69",
    "I": "69",
}


def resolver_template_mensal_path() -> Path:
    """Resolve o template oficial mensal em templates_embrapii/mensal com fallback local."""
    if DEFAULT_TEMPLATE_FILE.is_file():
        return DEFAULT_TEMPLATE_FILE

    original_name = FALLBACK_ORIGINAL_FILENAME
    if MANIFEST_PATH.is_file():
        try:
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            original_name = (manifest.get("MENSAL") or {}).get("original_filename") or original_name
        except (OSError, ValueError):
            pass

    if FALLBACK_TEMPLATES_DIR.is_dir():
        direto = FALLBACK_TEMPLATES_DIR / original_name
        if direto.is_file():
            return direto
        alvo_norm = unicodedata.normalize("NFC", original_name)
        for item in FALLBACK_TEMPLATES_DIR.iterdir():
            if item.is_file() and unicodedata.normalize("NFC", item.name) == alvo_norm:
                return item

    raise FileNotFoundError(
        f"Template mensal EMBRAPII não encontrado em '{DEFAULT_TEMPLATE_FILE}' "
        f"nem em '{FALLBACK_TEMPLATES_DIR / original_name}'."
    )


def _patch_row_explicit(
    row_open: str,
    row_num: int,
    row_inner: str,
    row_close: str,
    col_values: Dict[str, Any],
    default_styles: Optional[Dict[str, str]] = None,
    allow_clear: bool = False,
) -> str:
    """Atualiza células específicas de uma linha preservando SEMPRE todas as fórmulas (<f>) e estilos."""
    cells_by_col: Dict[int, str] = {}
    attrs_by_col: Dict[int, Tuple[str, str]] = {}
    formula_cols: set[int] = set()

    for m in CELL_RE.finditer(row_inner):
        before, col_str, _rnum, after, body = (
            m.group(1),
            m.group(2),
            m.group(3),
            m.group(4),
            m.group(5),
        )
        col_idx = column_index_from_string(col_str)
        cells_by_col[col_idx] = m.group(0)
        attrs_by_col[col_idx] = (before, after)
        if body is not None and FORMULA_TAG_RE.search(body):
            formula_cols.add(col_idx)

    for col_letter, val in col_values.items():
        if not allow_clear and (val is None or val == ""):
            continue
        col_idx = column_index_from_string(col_letter)
        # Regra inviolável: nunca sobrescrever célula com fórmula
        if col_idx in formula_cols:
            continue
        ref = f"{col_letter}{row_num}"
        if col_idx in cells_by_col:
            before, after = attrs_by_col[col_idx]
            cells_by_col[col_idx] = _build_cell_xml(ref, before, after, val)
        else:
            sid = (default_styles or {}).get(col_letter)
            attrs = f's="{sid}"' if sid else ""
            cells_by_col[col_idx] = _build_cell_xml(ref, attrs, "", val)

    ordered = "".join(cells_by_col[idx] for idx in sorted(cells_by_col))
    return f"{row_open}{ordered}{row_close}"


def _patch_sheet_explicit(
    sheet_bytes: bytes,
    updates_by_row: Dict[int, Dict[str, Any]],
    default_styles: Optional[Dict[str, str]] = None,
    allow_clear: bool = False,
) -> bytes:
    if not updates_by_row:
        return sheet_bytes
    xml_text = sheet_bytes.decode("utf-8")
    sd_match = SHEET_DATA_RE.search(xml_text)
    if not sd_match:
        return sheet_bytes

    sd_open, sd_body, sd_close = sd_match.group(1), sd_match.group(2), sd_match.group(3)

    def _replace_row(match):
        rnum = int(match.group(2))
        if rnum not in updates_by_row:
            return match.group(0)
        return _patch_row_explicit(
            match.group(1),
            rnum,
            match.group(3),
            match.group(4),
            updates_by_row[rnum],
            default_styles=default_styles,
            allow_clear=allow_clear,
        )

    new_sd_body = ROW_RE.sub(_replace_row, sd_body)
    new_xml = (
        xml_text[: sd_match.start()]
        + sd_open
        + new_sd_body
        + sd_close
        + xml_text[sd_match.end() :]
    )
    return new_xml.encode("utf-8")


def _valor_excel_indicador(val: Optional[Decimal], tipo: str) -> Any:
    if val is None:
        return None
    if tipo == "INT":
        return int(val.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if tipo == "MON":
        return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return val


def exportar_planilha_mensal_embrapii(
    acompanhamento: AcompanhamentoMensalEmbrapii,
) -> Tuple[str, bytes]:
    """Gera a planilha mensal oficial EMBRAPII (.xlsx Lossless) para a competência."""
    template_path = resolver_template_mensal_path()
    with ZipFile(template_path, "r") as zf:
        infos = zf.infolist()
        partes = OrderedDict((info.filename, zf.read(info.filename)) for info in infos)

    sheet_paths = _map_sheet_paths(partes)

    # 1. Aba 'Prévia mensal'
    previa_data = calcular_previa_mensal(acompanhamento)
    previa_updates: Dict[int, Dict[str, Any]] = {
        3: {"B": acompanhamento.centro_competencia or "QuIIN"},
        6: {"B": acompanhamento.ano, "D": acompanhamento.mes_reuniao},
        9: {"D": acompanhamento.mes_dados},
    }
    for linha in previa_data["linhas"]:
        spec = linha["spec"]
        row_dict: Dict[str, Any] = {}
        if not spec.is_formula_h:
            row_dict["H"] = _valor_excel_indicador(linha["valor_h"], spec.tipo)
        obs = (linha["observacao"] or "").strip()
        row_dict["N"] = obs if obs else None
        previa_updates[spec.row] = row_dict

    previa_path = sheet_paths["Prévia mensal"]
    partes[previa_path] = _patch_sheet_explicit(
        partes[previa_path],
        previa_updates,
        default_styles={"N": "11"},
        allow_clear=True,
    )

    # 2. Aba 'Kanban Estratégico' (Tabela24: B12:I2202)
    itens_kanban = list(acompanhamento.itens_kanban.order_by("ordem", "id"))
    kanban_updates: Dict[int, Dict[str, Any]] = {}
    capacidade = KANBAN_ROW_END_TEMPLATE - KANBAN_ROW_START + 1

    for idx, item in enumerate(itens_kanban[:capacidade]):
        rnum = KANBAN_ROW_START + idx
        kanban_updates[rnum] = {
            "B": item.eixo,
            "C": item.descricao,
            "D": item.status,
            "E": item.prioridade or None,
            "F": item.data_backlog,
            "G": item.data_execucao,
            "H": item.data_concluido,
            "I": (item.observacoes or "").strip() or None,
        }

    # Limpa linhas residuais do template de Outubro (até linha 120 ou além, se houver)
    ultima_limpeza = max(120, KANBAN_ROW_START + len(itens_kanban) + 5)
    ultima_limpeza = min(ultima_limpeza, KANBAN_ROW_END_TEMPLATE)
    for rnum in range(KANBAN_ROW_START + len(itens_kanban), ultima_limpeza + 1):
        kanban_updates[rnum] = {col: None for col in ("B", "C", "D", "E", "F", "G", "H", "I")}

    kanban_path = sheet_paths["Kanban Estratégico"]
    partes[kanban_path] = _patch_sheet_explicit(
        partes[kanban_path],
        kanban_updates,
        default_styles=KANBAN_DEFAULT_STYLES,
        allow_clear=True,
    )

    # Força recálculo de todas as fórmulas nativas na abertura pelo Excel
    partes["xl/workbook.xml"] = _enable_full_calc(partes["xl/workbook.xml"])

    out_buf = BytesIO()
    with ZipFile(out_buf, "w", compression=ZIP_DEFLATED) as zout:
        for info in infos:
            out_info = ZipInfo(info.filename, date_time=info.date_time)
            out_info.compress_type = info.compress_type or ZIP_DEFLATED
            out_info.external_attr = info.external_attr
            zout.writestr(out_info, partes[info.filename])

    mes_slug = acompanhamento.mes_dados_nome.upper()
    filename = f"Reuniao_Acompanhamento_Mensal_EMBRAPII_{acompanhamento.centro_competencia}_{acompanhamento.ano}_{acompanhamento.mes_dados:02d}_{mes_slug}.xlsx"
    return filename, out_buf.getvalue()


def validar_integridade_mensal_xlsx(template_path: Path, output_bytes: bytes) -> Dict[str, Any]:
    """Valida preservação OOXML integral: ZIP entries, fórmulas, proteções, extLst, drawings, comments e Tabela24."""
    with ZipFile(template_path, "r") as z_tpl, ZipFile(BytesIO(output_bytes), "r") as z_out:
        tpl_parts = {n: z_tpl.read(n) for n in z_tpl.namelist()}
        out_parts = {n: z_out.read(n) for n in z_out.namelist()}

    assert set(tpl_parts.keys()) == set(out_parts.keys()), "Conjunto de arquivos ZIP divergiu!"
    for critical in (
        "xl/tables/table1.xml",
        "xl/metadata.xml",
        "xl/comments1.xml",
        "xl/threadedComments/threadedComment1.xml",
        "xl/media/image1.png",
    ):
        if critical in tpl_parts:
            assert tpl_parts[critical] == out_parts[critical], f"Artefato crítico alterado: {critical}"

    sheet_paths = _map_sheet_paths(tpl_parts)
    # Aba 'Início' e 'base de metas' devem permanecer 100% intocadas
    for untouched in ("Início", "base de metas"):
        spath = sheet_paths[untouched]
        assert tpl_parts[spath] == out_parts[spath], f"Aba '{untouched}' foi modificada indevidamente!"

    total_formulas = 0
    for sheet_name, spath in sheet_paths.items():
        tpl_xml = tpl_parts[spath].decode("utf-8")
        out_xml = out_parts[spath].decode("utf-8")
        p1, e1, f1 = _extract_sheet_guards(tpl_xml)
        p2, e2, f2 = _extract_sheet_guards(out_xml)
        assert p1 == p2, f"<sheetProtection> alterado na aba '{sheet_name}'!"
        assert e1 == e2, f"<extLst> alterado na aba '{sheet_name}'!"
        assert f1 == f2, (
            f"Fórmulas alteradas na aba '{sheet_name}'! "
            f"Diff keys={set(f1.keys()) ^ set(f2.keys())}"
        )
        total_formulas += len(f2)

    return {
        "sheets_checked": len(sheet_paths),
        "formulas_preserved": total_formulas,
        "table_preserved": "xl/tables/table1.xml" in out_parts,
        "comments_preserved": "xl/threadedComments/threadedComment1.xml" in out_parts,
    }
