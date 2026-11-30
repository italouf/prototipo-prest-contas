"""Motor vivo de pré-preenchimento, conciliação e sincronização do Mensal EMBRAPII."""
from __future__ import annotations

from datetime import date
from decimal import Decimal
import re
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

from django.db import transaction
from django.db.models import Sum

from apps.accountability.models import Acompanhamento, KpiAcompanhamento, ResumoFinanceiro
from apps.crm_at.models import Oportunidade
from apps.entries.effective import Estado
from apps.entries.models import BaseOperacional
from apps.gestao_at.models import Associado
from apps.semestral.models import CompetenciaMensalPilar
from apps.semestral.models_registros import (
    RegAcsEmpresa,
    RegAcsPedidoPi,
    RegAcsProjetoFormacao,
    RegAcsProjetoPdi,
    RegAcsPublicacao,
    RegAfcctPedidoPi,
    RegAfcctProjetoFormacao,
    RegAfcctProjetoPdi,
    RegAfcctPublicacao,
    RegAtAtividade,
    RegFcrhProjeto,
    RegFinAssociadas,
    RegFinCoopInternacional,
    RegFinCoopNacional,
    RegFinOutrasFontes,
)

from .catalog import (
    EIXOS_KANBAN_CONTADORES,
    INDICADORES_POR_CODIGO,
    INDICADORES_PREVIA,
    IndicadorSpec,
    ZERO,
    calcular_previsto_parcial,
)
from .models import (
    AcompanhamentoMensalEmbrapii,
    IndicadorMensalEmbrapii,
    ItemKanbanMensal,
)

TOLERANCIA_MONETARIA = Decimal("0.01")


def _norm(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", (texto or "").strip().lower())
        if not unicodedata.combining(c)
    )
    return re.sub(r"\s+", " ", sem_acento).strip()


def _limpar_nome_entidade(texto: str) -> str:
    n = _norm(texto)
    n = re.sub(r"^at\s*-\s*", "", n)
    n = re.sub(r"\b(associacao|renovacao|declinado|declinou|pausado|removida da at)\b", "", n)
    n = re.sub(r"[^a-z0-9 ]+", " ", n)
    return re.sub(r"\s+", " ", n).strip()


def _acompanhamento_operacional_vigente() -> Optional[Acompanhamento]:
    return Acompanhamento.objects.select_related("centro").order_by("-criado_em", "-pk").first()


def _estado_operacional(acomp: Optional[Acompanhamento]) -> Optional[Estado]:
    if not acomp:
        return None
    base = BaseOperacional.objects.filter(acompanhamento=acomp).first()
    return Estado(base) if base else None


def _totais_financeiros_fallback(acomp: Optional[Acompanhamento]) -> Dict[Tuple[str, str], Decimal]:
    """Fallback de totais financeiros quando não há BaseOperacional criada."""
    if not acomp:
        return {}
    resultado: Dict[Tuple[str, str], Decimal] = {}
    resumos = (
        ResumoFinanceiro.objects.filter(acompanhamento=acomp, ano__isnull=True)
        .select_related("pilar")
        .order_by("origem")
    )
    for r in resumos:
        cod = r.pilar.codigo
        if r.realizado is not None and (cod, "realizado") not in resultado:
            resultado[(cod, "realizado")] = Decimal(r.realizado)
        if r.captado is not None and (cod, "captado") not in resultado:
            resultado[(cod, "captado")] = Decimal(r.captado)
    return resultado


def _kpis_fallback(acomp: Optional[Acompanhamento]) -> Dict[str, Decimal]:
    if not acomp:
        return {}
    return {
        k.codigo: Decimal(k.acumulado)
        for k in KpiAcompanhamento.objects.filter(acompanhamento=acomp)
        if k.acumulado is not None
    }


def _classificar_modalidade_formacao(tipo_formacao: str) -> str:
    t = _norm(tipo_formacao)
    if "curta" in t or "extens" in t or "workshop" in t or "oficina" in t:
        return "IND_20_CURTA"
    if "lato" in t or "pos" in t or "mba" in t:
        return "IND_20_LATO"
    if "especializa" in t:
        return "IND_20_ESP"
    return "IND_20_OUTROS"


def _coletar_agregados_semestrais(ano: int, limite: date) -> Dict[str, Any]:
    """Lê registros aprovados na Prestação Semestral no ano vigente até a competência."""
    comp_ids = list(
        CompetenciaMensalPilar.objects.filter(
            status_aprovacao="APROVADO",
            competencia__year=ano,
            competencia__lte=limite,
        ).values_list("id", flat=True)
    )
    if not comp_ids:
        return {
            "ACS_STARTUPS_CRIADAS": ZERO,
            "ACS_STARTUPS_ATRAIDAS": ZERO,
            "FIN_ASSOCIADAS": ZERO,
            "FIN_COOP_NACIONAL": ZERO,
            "FIN_COOP_INTERNACIONAL": ZERO,
            "AT_INFRA": ZERO,
            "OF_INFRA": ZERO,
            "AT_EXECUTADO_SEM": ZERO,
            "OF_EXECUTADO_SEM": ZERO,
            "PUBLICACOES_SEM": ZERO,
            "PIS_SEM": ZERO,
            "PROJETOS_PDI_SEM": ZERO,
            "PROJETOS_INOV_ABERTA_SEM": ZERO,
            "FCRH_EM_FORMACAO": ZERO,
            "FCRH_FORMADOS_CURTA": ZERO,
            "FCRH_FORMADOS_ESP": ZERO,
            "FCRH_FORMADOS_LATO": ZERO,
            "FCRH_FORMADOS_OUTROS": ZERO,
            "FCRH_FORMADOS_TOTAL_SEM": ZERO,
            "competencias_aprovadas": 0,
        }

    startups_criadas = 0
    startups_atraidas = 0
    for emp in RegAcsEmpresa.objects.filter(competencia_mensal_id__in=comp_ids):
        tag = _norm(emp.startup_atraida_criada)
        if "criad" in tag:
            startups_criadas += 1
        elif "atra" in tag:
            startups_atraidas += 1

    at_infra = ZERO
    at_total = ZERO
    for ativ in RegAtAtividade.objects.filter(competencia_mensal_id__in=comp_ids):
        val = ativ.valor_executado or ZERO
        at_total += val
        if "infra" in _norm(f"{ativ.titulo} {ativ.objetivo} {ativ.observacoes}"):
            at_infra += val

    of_infra = ZERO
    of_total = ZERO
    for mov in RegFinOutrasFontes.objects.filter(competencia_mensal_id__in=comp_ids):
        val = mov.valor or ZERO
        of_total += val
        if "infra" in _norm(f"{mov.acao_relacionada} {mov.tipo_despesa} {mov.descricao}"):
            of_infra += val

    em_formacao = 0
    formados_mod = {
        "IND_20_CURTA": 0,
        "IND_20_ESP": 0,
        "IND_20_LATO": 0,
        "IND_20_OUTROS": 0,
    }
    for modelo_f in (RegFcrhProjeto, RegAcsProjetoFormacao, RegAfcctProjetoFormacao):
        for proj in modelo_f.objects.filter(competencia_mensal_id__in=comp_ids):
            ini = proj.qtd_iniciaram or 0
            conc = proj.qtd_concluiram or 0
            em_formacao += max(0, ini - conc)
            bucket = _classificar_modalidade_formacao(proj.tipo_formacao)
            formados_mod[bucket] += conc

    inov_aberta = sum(
        1
        for p in RegAcsProjetoPdi.objects.filter(competencia_mensal_id__in=comp_ids)
        if _norm(p.ambiente_inovacao_aberta).startswith("sim")
    )

    return {
        "ACS_STARTUPS_CRIADAS": Decimal(startups_criadas),
        "ACS_STARTUPS_ATRAIDAS": Decimal(startups_atraidas),
        "FIN_ASSOCIADAS": Decimal(
            RegFinAssociadas.objects.filter(competencia_mensal_id__in=comp_ids).count()
        ),
        "FIN_COOP_NACIONAL": Decimal(
            RegFinCoopNacional.objects.filter(competencia_mensal_id__in=comp_ids).count()
        ),
        "FIN_COOP_INTERNACIONAL": Decimal(
            RegFinCoopInternacional.objects.filter(competencia_mensal_id__in=comp_ids).count()
        ),
        "AT_INFRA": at_infra,
        "OF_INFRA": of_infra,
        "AT_EXECUTADO_SEM": at_total,
        "OF_EXECUTADO_SEM": of_total,
        "PUBLICACOES_SEM": Decimal(
            RegAfcctPublicacao.objects.filter(competencia_mensal_id__in=comp_ids).count()
            + RegAcsPublicacao.objects.filter(competencia_mensal_id__in=comp_ids).count()
        ),
        "PIS_SEM": Decimal(
            RegAfcctPedidoPi.objects.filter(competencia_mensal_id__in=comp_ids).count()
            + RegAcsPedidoPi.objects.filter(competencia_mensal_id__in=comp_ids).count()
        ),
        "PROJETOS_PDI_SEM": Decimal(
            RegAfcctProjetoPdi.objects.filter(competencia_mensal_id__in=comp_ids).count()
        ),
        "PROJETOS_INOV_ABERTA_SEM": Decimal(inov_aberta),
        "FCRH_EM_FORMACAO": Decimal(em_formacao),
        "FCRH_FORMADOS_CURTA": Decimal(formados_mod["IND_20_CURTA"]),
        "FCRH_FORMADOS_ESP": Decimal(formados_mod["IND_20_ESP"]),
        "FCRH_FORMADOS_LATO": Decimal(formados_mod["IND_20_LATO"]),
        "FCRH_FORMADOS_OUTROS": Decimal(formados_mod["IND_20_OUTROS"]),
        "FCRH_FORMADOS_TOTAL_SEM": Decimal(sum(formados_mod.values())),
        "competencias_aprovadas": len(comp_ids),
    }


def _valor_anterior_mesmo_ano(
    acompanhamento: AcompanhamentoMensalEmbrapii,
) -> Dict[str, IndicadorMensalEmbrapii]:
    anterior = (
        AcompanhamentoMensalEmbrapii.objects.filter(
            competencia__year=acompanhamento.ano,
            competencia__lt=acompanhamento.competencia,
        )
        .order_by("-competencia")
        .first()
    )
    if not anterior:
        return {}
    return {r.codigo: r for r in anterior.indicadores.all()}


@transaction.atomic
def obter_ou_criar_acompanhamento(
    competencia: date,
    usuario=None,
    herdar: bool = True,
) -> Tuple[AcompanhamentoMensalEmbrapii, bool]:
    comp = competencia.replace(day=1)
    existente = AcompanhamentoMensalEmbrapii.objects.filter(competencia=comp).first()
    if existente:
        return existente, False

    mes_reuniao = 12 if comp.month == 12 else comp.month + 1
    obj = AcompanhamentoMensalEmbrapii.objects.create(
        competencia=comp,
        centro_competencia="QuIIN",
        mes_reuniao=mes_reuniao,
        criado_por=usuario,
        atualizado_por=usuario,
    )

    if herdar:
        anterior = (
            AcompanhamentoMensalEmbrapii.objects.filter(competencia__lt=comp)
            .order_by("-competencia")
            .first()
        )
        if anterior:
            # Herda valores manuais/observações do mês anterior no mesmo ano (regra aba Início)
            if anterior.ano == comp.year:
                novos_ind = []
                for ind in anterior.indicadores.all():
                    spec = INDICADORES_POR_CODIGO.get(ind.codigo)
                    if not spec or spec.is_formula_h:
                        continue
                    novos_ind.append(
                        IndicadorMensalEmbrapii(
                            acompanhamento=obj,
                            codigo=ind.codigo,
                            valor_manual=ind.valor_manual,
                            usar_valor_manual=ind.usar_valor_manual,
                            justificativa_override=ind.justificativa_override,
                            observacao=ind.observacao,
                            atualizado_por=usuario,
                        )
                    )
                if novos_ind:
                    IndicadorMensalEmbrapii.objects.bulk_create(novos_ind)

            # Herda snapshot do Kanban Estratégico do mês anterior
            novos_kanban = [
                ItemKanbanMensal(
                    acompanhamento=obj,
                    eixo=item.eixo,
                    descricao=item.descricao,
                    status=item.status,
                    prioridade=item.prioridade,
                    data_backlog=item.data_backlog,
                    data_execucao=item.data_execucao,
                    data_concluido=item.data_concluido,
                    observacoes=item.observacoes,
                    origem_tipo=item.origem_tipo,
                    origem_chave=item.origem_chave,
                    ordem=item.ordem,
                    criado_por=usuario,
                    atualizado_por=usuario,
                )
                for item in anterior.itens_kanban.all()
            ]
            if novos_kanban:
                ItemKanbanMensal.objects.bulk_create(novos_kanban)

    return obj, True


def calcular_previa_mensal(acompanhamento_mensal: AcompanhamentoMensalEmbrapii) -> Dict[str, Any]:
    """Calcula a grade completa dos 22 indicadores conciliada com Dashboard e Semestral."""
    acomp_op = _acompanhamento_operacional_vigente()
    estado_op = _estado_operacional(acomp_op)
    fin_fallback = _totais_financeiros_fallback(acomp_op) if not estado_op else {}
    kpi_fallback = _kpis_fallback(acomp_op) if not estado_op else {}

    limite = acompanhamento_mensal.competencia
    ano = acompanhamento_mensal.ano
    mes_dados = acompanhamento_mensal.mes_dados

    sem = _coletar_agregados_semestrais(ano, limite)
    salvos = {r.codigo: r for r in acompanhamento_mensal.indicadores.all()}
    anteriores = _valor_anterior_mesmo_ano(acompanhamento_mensal)
    associados_ativos_at = Associado.objects.count()

    linhas_por_codigo: Dict[str, Dict[str, Any]] = {}
    linhas_ordenadas: List[Dict[str, Any]] = []

    def _ler_total_fin(pilar_cod: str, campo: str) -> Optional[Decimal]:
        if estado_op:
            val = estado_op.total(pilar_cod, campo, limite=limite)
            if val is not None:
                return Decimal(val)
        return fin_fallback.get((pilar_cod, campo))

    def _ler_total_kpi(kpi_cod: str) -> Optional[Decimal]:
        if estado_op:
            val = estado_op.valor(f"kpi:{kpi_cod}", limite=limite)
            if val is not None:
                return Decimal(val)
        return kpi_fallback.get(kpi_cod)

    def _ler_delta_kpi_ano(kpi_cod: str) -> Decimal:
        if estado_op:
            chave = f"kpi:{kpi_cod}"
            total_atual = estado_op.valor(chave, limite=limite)
            if total_atual is not None:
                # Soma de 2024+2025 na própria BaseOperacional
                anos_base = estado_op.alvos.get(chave, {}).get("anos", {})
                b24 = Decimal(str(anos_base.get("2024") or 0))
                b25 = Decimal(str(anos_base.get("2025") or 0))
                if ano == 2026:
                    return max(ZERO, Decimal(total_atual) - (b24 + b25))
                ant = estado_op.valor(chave, limite=date(ano - 1, 12, 1))
                if ant is not None:
                    return max(ZERO, Decimal(total_atual) - Decimal(ant))
        return ZERO

    # 1ª passagem: resolve todos os indicadores não-fórmula
    for spec in INDICADORES_PREVIA:
        if spec.is_formula_h:
            continue

        salvo = salvos.get(spec.codigo)
        anterior = anteriores.get(spec.codigo)
        b24 = spec.base_2024 or ZERO
        b25 = spec.base_2025 or ZERO
        base_24_25 = b24 + b25

        valor_auto: Optional[Decimal] = None
        origem_badge = "Manual · Master/Admin"
        origem_variant = "neutral"
        referencia_cruzada = ""
        alerta_conciliacao = ""

        if spec.fonte_primaria == "DASHBOARD_FIN":
            pilar_cod, campo = spec.fonte_ref.split(":")
            total_dash = _ler_total_fin(pilar_cod, campo)
            if total_dash is not None:
                if ano == 2026:
                    bruto = total_dash - base_24_25
                else:
                    ant_fin = estado_op.total(pilar_cod, campo, limite=date(ano - 1, 12, 1)) if estado_op else None
                    bruto = (total_dash - Decimal(ant_fin)) if ant_fin is not None else ZERO
                valor_auto = max(ZERO, bruto.quantize(Decimal("0.01")))
                origem_badge = "Dashboard · Base Operacional"
                origem_variant = "green"
                if pilar_cod == "AT" and campo == "realizado" and sem["AT_EXECUTADO_SEM"] > ZERO:
                    referencia_cruzada = f"Semestral AT aprovado no ano: R$ {sem['AT_EXECUTADO_SEM']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                elif pilar_cod == "OUTRASFONTES" and campo == "realizado" and sem["OF_EXECUTADO_SEM"] > ZERO:
                    referencia_cruzada = f"Semestral Outras Fontes aprovado no ano: R$ {sem['OF_EXECUTADO_SEM']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            else:
                valor_auto = ZERO
                origem_badge = "Sem base financeira"
                origem_variant = "orange"

        elif spec.fonte_primaria == "DASHBOARD_KPI":
            kpi_cod = spec.fonte_ref
            total_kpi = _ler_total_kpi(kpi_cod)
            sem_map = {
                "PE-05": ("Semestral ACS (atraídas)", sem["ACS_STARTUPS_ATRAIDAS"]),
                "PE-03": ("Gestão AT / Semestral FIN", Decimal(associados_ativos_at)),
                "PE-09": ("Semestral Publicações", sem["PUBLICACOES_SEM"]),
                "PE-08": ("Semestral Pedidos de PI", sem["PIS_SEM"]),
                "PE-01": ("Semestral Projetos PD&I AFCCT", sem["PROJETOS_PDI_SEM"]),
                "PE-06": ("Semestral Projetos Inovação Aberta", sem["PROJETOS_INOV_ABERTA_SEM"]),
                "PE-07": ("Semestral Formados no ano", sem["FCRH_FORMADOS_TOTAL_SEM"]),
            }
            if total_kpi is not None:
                if ano == 2026 and total_kpi >= base_24_25:
                    valor_auto = (total_kpi - base_24_25).quantize(Decimal("1"))
                else:
                    # Quando o histórico 2024+2025 da planilha oficial difere da base inicial do Dashboard
                    delta_op = _ler_delta_kpi_ano(kpi_cod)
                    sem_extra = sem_map[kpi_cod][1] if kpi_cod in sem_map and kpi_cod != "PE-03" else ZERO
                    valor_auto = max(delta_op, sem_extra).quantize(Decimal("1"))
                    if ano == 2026 and total_kpi < base_24_25:
                        alerta_conciliacao = (
                            f"Histórico 2024+2025 na planilha ({int(base_24_25)}) supera o acumulado base do Dashboard "
                            f"({int(total_kpi)}); usando incremento de {ano} ({int(valor_auto)})."
                        )
                origem_badge = f"Dashboard · {kpi_cod}"
                origem_variant = "green"
                if kpi_cod in sem_map:
                    lbl_s, val_s = sem_map[kpi_cod]
                    if kpi_cod == "PE-03":
                        referencia_cruzada = f"Gestão AT: {int(val_s)} associados cadastrados · Semestral FIN: {int(sem['FIN_ASSOCIADAS'])}"
                    elif val_s > ZERO:
                        referencia_cruzada = f"{lbl_s}: {int(val_s)} no ano"
            else:
                valor_auto = ZERO
                origem_badge = f"Dashboard ({kpi_cod} pendente)"
                origem_variant = "orange"

        elif spec.fonte_primaria == "SEMESTRAL":
            val_sem = sem.get(spec.fonte_ref, ZERO)
            if val_sem > ZERO:
                valor_auto = val_sem
                origem_badge = "Prestação Semestral"
                origem_variant = "blue"
            elif anterior and anterior.valor_manual is not None:
                valor_auto = anterior.valor_manual
                origem_badge = "Herdado do mês anterior"
                origem_variant = "neutral"
            else:
                valor_auto = ZERO
                origem_badge = "Semestral / Complemento Master"
                origem_variant = "neutral"

        else:  # MANUAL
            if anterior and anterior.valor_manual is not None:
                valor_auto = anterior.valor_manual
                origem_badge = "Herdado do mês anterior"
                origem_variant = "neutral"
            else:
                valor_auto = ZERO
                origem_badge = "Manual · Master/Admin"
                origem_variant = "neutral"

        # Valor efetivo na coluna H (respeitando override ou input manual salvo)
        is_override = False
        if salvo and salvo.usar_valor_manual and salvo.valor_manual is not None:
            valor_h = salvo.valor_manual
            if spec.fonte_primaria in ("DASHBOARD_FIN", "DASHBOARD_KPI"):
                if valor_auto is None or abs(valor_h - valor_auto) > TOLERANCIA_MONETARIA:
                    is_override = True
                    origem_badge = "Ajuste manual (Override)"
                    origem_variant = "purple"
            else:
                origem_badge = "Manual · Master/Admin"
                origem_variant = "blue"
        elif salvo and salvo.valor_manual is not None and spec.fonte_primaria in ("MANUAL", "SEMESTRAL"):
            # Para campos manuais ou semestrais sem registro aprovado no ano, usa o valor salvo
            if spec.fonte_primaria == "MANUAL" or sem.get(spec.fonte_ref, ZERO) == ZERO:
                valor_h = salvo.valor_manual
                origem_badge = "Manual · Master/Admin"
                origem_variant = "blue"
            else:
                valor_h = valor_auto
        else:
            valor_h = valor_auto

        total_i = base_24_25 + (valor_h or ZERO)
        prev_j = calcular_previsto_parcial(spec.codigo, mes_dados)
        pct_k = (total_i / prev_j) if (prev_j and prev_j > ZERO) else None
        pct_m = (total_i / spec.meta_total) if (spec.meta_total and spec.meta_total > ZERO) else None

        linhas_por_codigo[spec.codigo] = {
            "spec": spec,
            "registro": salvo,
            "valor_auto": valor_auto,
            "valor_h": valor_h,
            "total_i": total_i,
            "previsto_parcial_j": prev_j,
            "pct_parcial_k": pct_k,
            "pct_total_m": pct_m,
            "observacao": salvo.observacao if salvo else "",
            "justificativa_override": salvo.justificativa_override if salvo else "",
            "is_override": is_override,
            "usar_valor_manual": bool(salvo and salvo.usar_valor_manual),
            "origem_badge": origem_badge,
            "origem_variant": origem_variant,
            "referencia_cruzada": referencia_cruzada,
            "alerta_conciliacao": alerta_conciliacao,
        }

    # 2ª passagem: resolve fórmulas nativas (IND_10 = H24+H25+H26+H19; IND_09 = H30/H23)
    h19 = linhas_por_codigo["IND_06"]["valor_h"] or ZERO
    h24 = linhas_por_codigo["IND_10_AFCCT"]["valor_h"] or ZERO
    h25 = linhas_por_codigo["IND_10_FCRH"]["valor_h"] or ZERO
    h26 = linhas_por_codigo["IND_10_ACS"]["valor_h"] or ZERO
    h23 = (h24 + h25 + h26 + h19).quantize(Decimal("0.01"))

    spec_10 = INDICADORES_POR_CODIGO["IND_10"]
    salvo_10 = salvos.get("IND_10")
    total_i23 = (spec_10.base_2024 or ZERO) + (spec_10.base_2025 or ZERO) + h23
    prev_j23 = calcular_previsto_parcial("IND_10", mes_dados)
    linhas_por_codigo["IND_10"] = {
        "spec": spec_10,
        "registro": salvo_10,
        "valor_auto": h23,
        "valor_h": h23,
        "total_i": total_i23,
        "previsto_parcial_j": prev_j23,
        "pct_parcial_k": (total_i23 / prev_j23) if (prev_j23 and prev_j23 > ZERO) else None,
        "pct_total_m": (total_i23 / spec_10.meta_total) if spec_10.meta_total else None,
        "observacao": salvo_10.observacao if salvo_10 else "",
        "justificativa_override": "",
        "is_override": False,
        "usar_valor_manual": False,
        "origem_badge": "Fórmula EMBRAPII",
        "origem_variant": "purple",
        "referencia_cruzada": "Soma automática: AFCCT + FCRH + ACS + Infraestrutura",
        "alerta_conciliacao": "",
    }

    spec_09 = INDICADORES_POR_CODIGO["IND_09"]
    salvo_09 = salvos.get("IND_09")
    h30 = linhas_por_codigo["IND_14"]["valor_h"] or ZERO
    i28 = linhas_por_codigo["IND_12"]["total_i"] or ZERO
    i30 = linhas_por_codigo["IND_14"]["total_i"] or ZERO
    h22 = (h30 / h23) if h23 > ZERO else None
    i22 = ((i28 + i30) / total_i23) if total_i23 > ZERO else None
    linhas_por_codigo["IND_09"] = {
        "spec": spec_09,
        "registro": salvo_09,
        "valor_auto": h22,
        "valor_h": h22,
        "total_i": i22,
        "previsto_parcial_j": None,
        "pct_parcial_k": None,
        "pct_total_m": None,
        "observacao": salvo_09.observacao if salvo_09 else "",
        "justificativa_override": "",
        "is_override": False,
        "usar_valor_manual": False,
        "origem_badge": "Fórmula EMBRAPII",
        "origem_variant": "purple",
        "referencia_cruzada": "H30 / H23 no ano · (I28 + I30) / I23 no ciclo",
        "alerta_conciliacao": "",
    }

    # Checagem cruzada de Formados (soma R36..R39 vs R40)
    soma_modalidades = sum(
        (linhas_por_codigo[c]["valor_h"] or ZERO)
        for c in ("IND_20_CURTA", "IND_20_ESP", "IND_20_LATO", "IND_20_OUTROS")
    )
    val_total_formados = linhas_por_codigo["IND_20_TOTAL"]["valor_h"] or ZERO
    if soma_modalidades > ZERO and soma_modalidades != val_total_formados:
        linhas_por_codigo["IND_20_TOTAL"]["alerta_conciliacao"] = (
            f"A soma das 4 modalidades de formação ({int(soma_modalidades)}) difere do total informado ({int(val_total_formados)})."
        )

    for spec in INDICADORES_PREVIA:
        linhas_ordenadas.append(linhas_por_codigo[spec.codigo])

    conciliados_auto = sum(
        1 for l in linhas_ordenadas
        if not l["is_override"] and l["spec"].fonte_primaria in ("DASHBOARD_FIN", "DASHBOARD_KPI", "FORMULA")
    )
    overrides = sum(1 for l in linhas_ordenadas if l["is_override"])
    alertas = sum(1 for l in linhas_ordenadas if l["alerta_conciliacao"])

    return {
        "linhas": linhas_ordenadas,
        "linhas_por_codigo": linhas_por_codigo,
        "resumo_coerencia": {
            "total_indicadores": len(linhas_ordenadas),
            "conciliados_auto": conciliados_auto,
            "overrides": overrides,
            "alertas": alertas,
            "competencias_semestrais_aprovadas": sem["competencias_aprovadas"],
            "base_operacional_corte": estado_op.base.competencia_corte if estado_op else None,
            "acompanhamento_ref": acomp_op.periodo_referencia if acomp_op else "Sem base",
        },
    }


def resumir_contadores_kanban(acompanhamento_mensal: AcompanhamentoMensalEmbrapii) -> List[Dict[str, Any]]:
    """Replica exatamente a tabela de contadores COUNTIFS (H3:J8) da aba Kanban Estratégico."""
    itens = list(acompanhamento_mensal.itens_kanban.values("eixo", "status"))
    contagem: Dict[Tuple[str, str], int] = {}
    for item in itens:
        chave = (item["eixo"], item["status"])
        contagem[chave] = contagem.get(chave, 0) + 1

    resumo = []
    for eixo, _row in EIXOS_KANBAN_CONTADORES:
        b = contagem.get((eixo, "Backlog"), 0)
        e = contagem.get((eixo, "Em execução"), 0)
        c = contagem.get((eixo, "Concluído"), 0)
        resumo.append({
            "eixo": eixo,
            "backlog": b,
            "em_execucao": e,
            "concluido": c,
            "total": b + e + c,
        })
    # Inclui Plano de Ação se houver itens
    pa_b = contagem.get(("Plano de Ação", "Backlog"), 0)
    pa_e = contagem.get(("Plano de Ação", "Em execução"), 0)
    pa_c = contagem.get(("Plano de Ação", "Concluído"), 0)
    if pa_b + pa_e + pa_c > 0:
        resumo.append({
            "eixo": "Plano de Ação",
            "backlog": pa_b,
            "em_execucao": pa_e,
            "concluido": pa_c,
            "total": pa_b + pa_e + pa_c,
        })
    return resumo


@transaction.atomic
def sincronizar_sugestoes_kanban(
    acompanhamento_mensal: AcompanhamentoMensalEmbrapii,
    usuario=None,
) -> Dict[str, int]:
    """Importa sugestões idempotentes do Funil CRM AT, Associados e Semestral aprovado."""
    existentes = list(acompanhamento_mensal.itens_kanban.all())
    chaves_existentes = {i.origem_chave for i in existentes if i.origem_chave}
    nomes_associadas_existentes = {
        _limpar_nome_entidade(i.descricao)
        for i in existentes
        if i.eixo == "Associadas"
    }
    descricoes_existentes = {_norm(i.descricao) for i in existentes}
    proxima_ordem = max((i.ordem for i in existentes), default=0) + 1

    adicionados = {"crm": 0, "associados": 0, "semestral": 0}
    novos: List[ItemKanbanMensal] = []
    hoje = date.today()

    # 1. Funil de Prospecção (CRM AT)
    mapa_fase_status = {
        "PROSPECCAO": "Backlog",
        "NEGOCIACAO": "Em execução",
        "RENOVACAO": "Em execução",
        "PERDIDO": "Concluído",
    }
    for op in Oportunidade.objects.select_related("empresa").all():
        chave = f"crm_op:{op.pk}"
        if chave in chaves_existentes:
            continue
        nome_emp = op.empresa.nome if op.empresa_id else ""
        nome_limpo = _limpar_nome_entidade(nome_emp)
        if nome_limpo and nome_limpo in nomes_associadas_existentes:
            continue
        sufixo = " (DECLINADO)" if op.fase == "PERDIDO" else (" — RENOVAÇÃO" if op.fase == "RENOVACAO" else "")
        desc = f"AT - {nome_emp}{sufixo}".strip()
        if _norm(desc) in descricoes_existentes:
            continue
        status = mapa_fase_status.get(op.fase, "Backlog")
        item = ItemKanbanMensal(
            acompanhamento=acompanhamento_mensal,
            eixo="Associadas",
            descricao=desc,
            status=status,
            prioridade="Alta" if op.fase in ("NEGOCIACAO", "RENOVACAO") else "Média",
            observacoes=(op.observacao or "").strip(),
            origem_tipo="CRM_AT",
            origem_chave=chave,
            ordem=proxima_ordem,
            criado_por=usuario,
            atualizado_por=usuario,
        )
        item.registrar_data_status(hoje)
        novos.append(item)
        chaves_existentes.add(chave)
        if nome_limpo:
            nomes_associadas_existentes.add(nome_limpo)
        descricoes_existentes.add(_norm(desc))
        proxima_ordem += 1
        adicionados["crm"] += 1

    # 2. Associados ativos (Gestão da AT)
    for assoc in Associado.objects.all():
        chave = f"assoc:{assoc.pk}"
        if chave in chaves_existentes:
            continue
        nome_limpo = _limpar_nome_entidade(assoc.nome)
        if nome_limpo and nome_limpo in nomes_associadas_existentes:
            continue
        desc = f"AT - {assoc.nome}"
        item = ItemKanbanMensal(
            acompanhamento=acompanhamento_mensal,
            eixo="Associadas",
            descricao=desc,
            status="Concluído",
            prioridade="Média",
            observacoes=f"Associado ({assoc.tipo}) vigente até {assoc.fim_vigencia.strftime('%d/%m/%Y') if assoc.fim_vigencia else 'N/D'}.",
            origem_tipo="ASSOCIADO_AT",
            origem_chave=chave,
            ordem=proxima_ordem,
            criado_por=usuario,
            atualizado_por=usuario,
        )
        item.registrar_data_status(hoje)
        novos.append(item)
        chaves_existentes.add(chave)
        if nome_limpo:
            nomes_associadas_existentes.add(nome_limpo)
        proxima_ordem += 1
        adicionados["associados"] += 1

    # 3. Projetos e Atividades aprovados na Prestação Semestral no mês da competência
    comp_ids = list(
        CompetenciaMensalPilar.objects.filter(
            status_aprovacao="APROVADO",
            competencia=acompanhamento_mensal.competencia,
        ).values_list("id", flat=True)
    )
    if comp_ids:
        fontes_sem = [
            (RegAfcctProjetoPdi, "Projetos de PD&I e Formação", "PDI"),
            (RegFcrhProjeto, "Projetos de PD&I e Formação", "FCRH"),
            (RegAcsProjetoPdi, "Startups", "ACS"),
            (RegAtAtividade, "Ações Estratégicas", "AT"),
        ]
        for modelo_cls, eixo, prefixo in fontes_sem:
            for reg in modelo_cls.objects.filter(competencia_mensal_id__in=comp_ids):
                chave = f"sem:{modelo_cls.__name__}:{reg.pk}"
                if chave in chaves_existentes:
                    continue
                desc = f"{prefixo} - {reg.titulo}".strip()
                if _norm(desc) in descricoes_existentes:
                    continue
                st_raw = _norm(getattr(reg, "status_atual", ""))
                status = "Concluído" if "conclu" in st_raw or "encerr" in st_raw else "Em execução"
                item = ItemKanbanMensal(
                    acompanhamento=acompanhamento_mensal,
                    eixo=eixo,
                    descricao=desc,
                    status=status,
                    prioridade="Alta",
                    observacoes=f"Importado da Prestação Semestral ({acompanhamento_mensal.competencia_mm_aaaa}).",
                    origem_tipo="SEMESTRAL",
                    origem_chave=chave,
                    ordem=proxima_ordem,
                    criado_por=usuario,
                    atualizado_por=usuario,
                )
                item.registrar_data_status(hoje)
                novos.append(item)
                chaves_existentes.add(chave)
                descricoes_existentes.add(_norm(desc))
                proxima_ordem += 1
                adicionados["semestral"] += 1

    if novos:
        ItemKanbanMensal.objects.bulk_create(novos)

    adicionados["total"] = sum(adicionados.values())
    return adicionados
