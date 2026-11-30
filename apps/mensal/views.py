"""Views e endpoints da Prestação de Contas Mensal EMBRAPII (Prévia + Kanban + Slides)."""
from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import json
import urllib.parse

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_POST

from apps.audit.services import registrar_auditoria
from apps.core.permissions import (
    eh_gestor,
    pode_editar_mensal_embrapii,
    pode_exportar_mensal_xlsx,
    sem_permissao,
)
from apps.periods.models import Periodo
from apps.reports.models import ApresentacaoMensal
from apps.reports.presentation import compor_apresentacao

from .catalog import INDICADORES_POR_CODIGO, INDICADORES_PREVIA
from .models import (
    MESES_PT,
    AcompanhamentoMensalEmbrapii,
    IndicadorMensalEmbrapii,
    ItemKanbanMensal,
)
from .reconciler import (
    calcular_previa_mensal,
    obter_ou_criar_acompanhamento,
    resumir_contadores_kanban,
    sincronizar_sugestoes_kanban,
)
from .xlsx_exporter import exportar_planilha_mensal_embrapii

ABAS_VALIDAS = ("previa", "kanban", "slides")
TOLERANCIA_DIF = Decimal("0.01")


def _json_str(valor) -> str:
    if valor is None or valor == "":
        return ""
    if isinstance(valor, str):
        return valor
    return json.dumps(valor, ensure_ascii=False, default=str)


def _parse_competencia(bruto: str, estrito: bool = False) -> date | None:
    txt = (bruto or "").strip()
    if not txt:
        return None
    try:
        if not estrito and len(txt) == 7 and "-" in txt:
            ano_s, mes_s = txt.split("-", 1)
            return date(int(ano_s), int(mes_s), 1)
        d = date.fromisoformat(txt)
        if estrito and (d.day != 1 or d.isoformat() != txt):
            return None
        return d.replace(day=1)
    except (ValueError, TypeError):
        return None


def _parse_decimal_ptbr(bruto: str, tipo: str) -> Decimal | None:
    txt = (bruto or "").strip().replace("R$", "").replace(" ", "")
    if not txt or txt == "-":
        return None
    if "," in txt:
        txt = txt.replace(".", "").replace(",", ".")
    val = Decimal(txt)
    if not val.is_finite() or val < 0:
        raise InvalidOperation("Valor negativo ou inválido.")
    if tipo == "INT":
        return val.quantize(Decimal("1"))
    if tipo == "MON":
        return val.quantize(Decimal("0.01"))
    return val


def _url_mensal(competencia: date, aba: str = "previa", extras: dict | None = None) -> str:
    params = {"periodo": competencia.isoformat(), "aba": aba}
    if extras:
        params.update({k: v for k, v in extras.items() if v})
    return f"{reverse('core:mensal')}?{urllib.parse.urlencode(params)}"


def _listar_competencias_disponiveis(competencia_atual: date | None) -> list[dict]:
    datas: set[date] = set(
        AcompanhamentoMensalEmbrapii.objects.values_list("competencia", flat=True)
    )
    datas.update(ApresentacaoMensal.objects.values_list("competencia", flat=True))
    datas.update(
        Periodo.objects.filter(competencia__year__gte=2026).values_list("competencia", flat=True)
    )
    if competencia_atual:
        datas.add(competencia_atual)

    configurados = set(
        AcompanhamentoMensalEmbrapii.objects.values_list("competencia", flat=True)
    )
    return [
        {
            "competencia": d,
            "iso": d.isoformat(),
            "mm_aaaa": d.strftime("%m/%Y"),
            "configurado": d in configurados,
        }
        for d in sorted(datas, reverse=True)
    ]


@login_required
@require_GET
def painel_mensal(request):
    """Página unificada Prestação de Contas → Mensal (Prévia EMBRAPII | Kanban | Slides)."""
    if "print-pdf" in request.GET:
        from apps.reports.presentation_views import apresentacao_mensal
        return apresentacao_mensal(request)

    acomps_mensais = list(AcompanhamentoMensalEmbrapii.objects.order_by("-competencia"))
    apresentacoes = list(ApresentacaoMensal.objects.select_related("acompanhamento__centro"))

    aba_param = (request.GET.get("aba") or "").strip().lower()
    if aba_param in ABAS_VALIDAS:
        aba = aba_param
    else:
        aba = "previa" if acomps_mensais else "slides"

    bruto_periodo = request.GET.get("periodo", "")
    competencia_apresentacao = None
    if bruto_periodo:
        competencia = _parse_competencia(bruto_periodo, estrito=True)
        if competencia is None:
            fallback = (
                acomps_mensais[0].competencia
                if acomps_mensais
                else (apresentacoes[0].competencia if apresentacoes else None)
            )
            if fallback:
                if aba_param in ABAS_VALIDAS:
                    return redirect(_url_mensal(fallback, aba=aba_param))
                return redirect(f"{reverse('core:mensal')}?periodo={fallback.isoformat()}")
            return redirect("core:mensal")
        competencia_apresentacao = competencia
    else:
        if acomps_mensais:
            competencia = acomps_mensais[0].competencia
            competencia_apresentacao = competencia
        elif apresentacoes:
            competencia = apresentacoes[0].competencia
            competencia_apresentacao = competencia
        else:
            competencia = date(2026, 10, 1)
            competencia_apresentacao = None

    acomp_mensal = next((a for a in acomps_mensais if a.competencia == competencia), None)
    apresentacao = next((a for a in apresentacoes if a.competencia == competencia_apresentacao), None)

    previa = None
    kanban_contadores = []
    kanban_colunas = []
    kanban_itens = []
    filtro_eixo = (request.GET.get("eixo") or "").strip()
    filtro_prioridade = (request.GET.get("prioridade") or "").strip()
    filtro_q = (request.GET.get("q") or "").strip()
    kanban_modo = (request.GET.get("modo") or "cards").strip()

    if acomp_mensal:
        previa = calcular_previa_mensal(acomp_mensal)
        kanban_contadores = resumir_contadores_kanban(acomp_mensal)
        qs = acomp_mensal.itens_kanban.all()
        if filtro_eixo:
            qs = qs.filter(eixo=filtro_eixo)
        if filtro_prioridade:
            qs = qs.filter(prioridade=filtro_prioridade)
        if filtro_q:
            qs = qs.filter(Q(descricao__icontains=filtro_q) | Q(observacoes__icontains=filtro_q))
        kanban_itens = list(qs.order_by("ordem", "id"))
        for st_val, st_label in ItemKanbanMensal.STATUS_CHOICES:
            kanban_colunas.append({
                "status": st_val,
                "label": st_label,
                "itens": [i for i in kanban_itens if i.status == st_val],
            })

    contexto = {
        "aba": aba,
        "competencia_atual": competencia,
        "competencia_mm_aaaa": competencia.strftime("%m/%Y"),
        "competencias_disponiveis": _listar_competencias_disponiveis(competencia),
        "acomp_mensal": acomp_mensal,
        "previa": previa,
        "kanban_contadores": kanban_contadores,
        "kanban_colunas": kanban_colunas,
        "kanban_itens": kanban_itens,
        "kanban_total": acomp_mensal.itens_kanban.count() if acomp_mensal else 0,
        "kanban_modo": kanban_modo,
        "filtro_eixo": filtro_eixo,
        "filtro_prioridade": filtro_prioridade,
        "filtro_q": filtro_q,
        "eixos_choices": ItemKanbanMensal.EIXO_CHOICES,
        "status_choices": ItemKanbanMensal.STATUS_CHOICES,
        "prioridades_choices": ItemKanbanMensal.PRIORIDADE_CHOICES,
        "meses_choices": list(MESES_PT.items()),
        "pode_editar_mensal": pode_editar_mensal_embrapii(request.user),
        "pode_exportar_xlsx": pode_exportar_mensal_xlsx(request.user),
        # Contexto da Aba 3 — Apresentação Mensal (Reveal.js)
        "apresentacoes": apresentacoes,
        "apresentacao": apresentacao,
        "competencia_apresentacao": competencia_apresentacao,
        "pode_editar_apresentacao": eh_gestor(request.user),
        "modo_impressao": False,
    }
    if apresentacao and aba == "slides":
        contexto.update(compor_apresentacao(apresentacao, request.user))

    return render(request, "mensal/painel.html", contexto)


@login_required
@require_POST
def abrir_competencia_mensal(request):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    bruto = request.POST.get("competencia") or request.POST.get("mes_novo") or ""
    comp = _parse_competencia(bruto)
    aba = request.POST.get("aba") or "previa"
    if not comp:
        messages.error(request, "Informe uma competência válida (AAAA-MM).")
        return redirect("core:mensal")

    herdar = request.POST.get("herdar", "1") != "0"
    obj, criado = obter_ou_criar_acompanhamento(comp, usuario=request.user, herdar=herdar)
    if criado:
        registrar_auditoria(
            usuario=request.user,
            acao="CRIAR_ACOMPANHAMENTO_MENSAL",
            entidade="AcompanhamentoMensalEmbrapii",
            registro_id=obj.pk,
            campo="competencia",
            valor_novo=_json_str({
                "competencia": obj.competencia_iso,
                "mes_reuniao": obj.mes_reuniao,
                "itens_kanban": obj.itens_kanban.count(),
            }),
            justificativa=f"Criado acompanhamento mensal EMBRAPII {obj.competencia_mm_aaaa} (herdar={herdar}).",
        )
        messages.success(
            request,
            f"Acompanhamento de {obj.competencia_mm_aaaa} criado com sucesso "
            f"({obj.itens_kanban.count()} ação(ões) no Kanban Estratégico).",
        )
    else:
        messages.info(request, f"Acompanhamento de {obj.competencia_mm_aaaa} já estava configurado.")
    return redirect(_url_mensal(obj.competencia, aba=aba))


@login_required
@require_POST
def atualizar_config_mensal(request, pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    antes = {
        "mes_reuniao": acomp.mes_reuniao,
        "centro_competencia": acomp.centro_competencia,
        "observacao_geral": acomp.observacao_geral,
    }
    try:
        mes_reuniao = int(request.POST.get("mes_reuniao", acomp.mes_reuniao))
        if not 1 <= mes_reuniao <= 12:
            raise ValueError
    except ValueError:
        messages.error(request, "Mês da reunião inválido (deve ser entre 1 e 12).")
        return redirect(_url_mensal(acomp.competencia, aba="previa"))

    acomp.mes_reuniao = mes_reuniao
    acomp.centro_competencia = (request.POST.get("centro_competencia") or "QuIIN").strip() or "QuIIN"
    acomp.observacao_geral = (request.POST.get("observacao_geral") or "").strip()
    acomp.atualizado_por = request.user
    acomp.save()

    registrar_auditoria(
        usuario=request.user,
        acao="EDITAR_CONFIG_MENSAL",
        entidade="AcompanhamentoMensalEmbrapii",
        registro_id=acomp.pk,
        campo="configuracao",
        valor_anterior=_json_str(antes),
        valor_novo=_json_str({
            "mes_reuniao": acomp.mes_reuniao,
            "centro_competencia": acomp.centro_competencia,
            "observacao_geral": acomp.observacao_geral,
        }),
        justificativa=f"Configuração da reunião mensal {acomp.competencia_mm_aaaa} atualizada.",
    )
    messages.success(request, "Cabeçalho da reunião mensal atualizado.")
    return redirect(_url_mensal(acomp.competencia, aba="previa"))


@login_required
@require_POST
def salvar_previa_mensal(request, pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    previa_atual = calcular_previa_mensal(acomp)["linhas_por_codigo"]

    alterados = []
    erros = []

    for spec in INDICADORES_PREVIA:
        cod = spec.codigo
        obs_key = f"obs_{cod}"
        val_key = f"val_{cod}"
        just_key = f"just_{cod}"

        obs_nova = (request.POST.get(obs_key, "") or "").strip()
        just_nova = (request.POST.get(just_key, "") or "").strip()
        linha_atual = previa_atual[cod]
        valor_auto = linha_atual["valor_auto"]

        registro = IndicadorMensalEmbrapii.objects.filter(acompanhamento=acomp, codigo=cod).first()
        obs_antiga = registro.observacao if registro else ""
        val_antigo = registro.valor_manual if registro else None
        usar_antigo = registro.usar_valor_manual if registro else False

        if spec.is_formula_h:
            if obs_nova != obs_antiga:
                IndicadorMensalEmbrapii.objects.update_or_create(
                    acompanhamento=acomp,
                    codigo=cod,
                    defaults={
                        "observacao": obs_nova,
                        "atualizado_por": request.user,
                    },
                )
                alterados.append(cod)
            continue

        if val_key not in request.POST and obs_key not in request.POST:
            continue

        bruto_val = request.POST.get(val_key, "")
        try:
            novo_val = _parse_decimal_ptbr(bruto_val, spec.tipo)
        except InvalidOperation:
            erros.append(f"{spec.descricao}: valor inválido ('{bruto_val}').")
            continue

        if spec.fonte_primaria in ("DASHBOARD_FIN", "DASHBOARD_KPI"):
            if novo_val is None or (valor_auto is not None and abs(novo_val - valor_auto) <= TOLERANCIA_DIF):
                usar_manual = False
                valor_gravar = None
                just_gravar = ""
            else:
                usar_manual = True
                valor_gravar = novo_val
                just_gravar = just_nova or (registro.justificativa_override if registro else "")
        else:
            if novo_val is None:
                usar_manual = False
                valor_gravar = None
                just_gravar = ""
            elif valor_auto is not None and abs(novo_val - valor_auto) <= TOLERANCIA_DIF and not usar_antigo:
                usar_manual = False
                valor_gravar = novo_val if spec.fonte_primaria == "MANUAL" else val_antigo
                just_gravar = ""
            else:
                usar_manual = True
                valor_gravar = novo_val
                just_gravar = just_nova

        mudou = (
            valor_gravar != val_antigo
            or usar_manual != usar_antigo
            or obs_nova != obs_antiga
            or (registro and just_gravar != registro.justificativa_override)
        )
        if mudou:
            IndicadorMensalEmbrapii.objects.update_or_create(
                acompanhamento=acomp,
                codigo=cod,
                defaults={
                    "valor_manual": valor_gravar,
                    "usar_valor_manual": usar_manual,
                    "justificativa_override": just_gravar,
                    "observacao": obs_nova,
                    "atualizado_por": request.user,
                },
            )
            alterados.append(cod)

    if erros:
        for e in erros:
            messages.error(request, e)
    if alterados:
        acomp.atualizado_por = request.user
        acomp.save(update_fields=["atualizado_por", "atualizado_em"])
        registrar_auditoria(
            usuario=request.user,
            acao="EDITAR_PREVIA_MENSAL",
            entidade="AcompanhamentoMensalEmbrapii",
            registro_id=acomp.pk,
            campo="indicadores",
            valor_novo=_json_str({"indicadores_alterados": alterados}),
            justificativa=f"Prévia mensal {acomp.competencia_mm_aaaa} atualizada ({len(alterados)} indicador(es)).",
        )
        messages.success(request, f"Prévia mensal salva ({len(alterados)} indicador(es) atualizado(s)).")
    elif not erros:
        messages.info(request, "Nenhuma alteração detectada na prévia mensal.")

    return redirect(_url_mensal(acomp.competencia, aba="previa"))


@login_required
@require_POST
def restaurar_indicador_previa(request, pk, codigo):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    if codigo not in INDICADORES_POR_CODIGO:
        messages.error(request, "Indicador inválido.")
        return redirect(_url_mensal(acomp.competencia, aba="previa"))

    reg = IndicadorMensalEmbrapii.objects.filter(acompanhamento=acomp, codigo=codigo).first()
    if reg:
        antes = {"valor_manual": str(reg.valor_manual), "usar_valor_manual": reg.usar_valor_manual}
        reg.valor_manual = None
        reg.usar_valor_manual = False
        reg.justificativa_override = ""
        reg.atualizado_por = request.user
        reg.save()
        registrar_auditoria(
            usuario=request.user,
            acao="RESTAURAR_INDICADOR_MENSAL",
            entidade="IndicadorMensalEmbrapii",
            registro_id=reg.pk,
            campo=codigo,
            valor_anterior=_json_str(antes),
            valor_novo=_json_str({"usar_valor_manual": False}),
            justificativa=f"Indicador {codigo} de {acomp.competencia_mm_aaaa} restaurado para conciliação automática.",
        )
        messages.success(request, f"Indicador {INDICADORES_POR_CODIGO[codigo].descricao} restaurado para o valor conciliado.")
    return redirect(_url_mensal(acomp.competencia, aba="previa"))


@login_required
@require_POST
def kanban_criar(request, pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    eixo = (request.POST.get("eixo") or "").strip()
    descricao = (request.POST.get("descricao") or "").strip()
    status = (request.POST.get("status") or "Backlog").strip()
    prioridade = (request.POST.get("prioridade") or "Média").strip()
    observacoes = (request.POST.get("observacoes") or "").strip()

    eixos_validos = {c[0] for c in ItemKanbanMensal.EIXO_CHOICES}
    status_validos = {c[0] for c in ItemKanbanMensal.STATUS_CHOICES}
    prioridades_validas = {c[0] for c in ItemKanbanMensal.PRIORIDADE_CHOICES} | {""}

    if eixo not in eixos_validos or not descricao or status not in status_validos or prioridade not in prioridades_validas:
        messages.error(request, "Preencha eixo, descrição e status válidos para a ação do Kanban.")
        return redirect(_url_mensal(acomp.competencia, aba="kanban"))

    ultima_ordem = acomp.itens_kanban.order_by("-ordem").values_list("ordem", flat=True).first() or 0
    item = ItemKanbanMensal(
        acompanhamento=acomp,
        eixo=eixo,
        descricao=descricao,
        status=status,
        prioridade=prioridade,
        observacoes=observacoes,
        origem_tipo="MANUAL",
        ordem=ultima_ordem + 1,
        criado_por=request.user,
        atualizado_por=request.user,
    )
    item.registrar_data_status()
    item.save()

    registrar_auditoria(
        usuario=request.user,
        acao="KANBAN_CRIAR_ITEM",
        entidade="ItemKanbanMensal",
        registro_id=item.pk,
        campo="kanban",
        valor_novo=_json_str({"eixo": item.eixo, "status": item.status, "prioridade": item.prioridade}),
        justificativa=f"Nova ação no Kanban {acomp.competencia_mm_aaaa}: [{item.eixo}] {item.descricao[:80]}",
    )
    messages.success(request, "Ação adicionada ao Kanban Estratégico.")
    return redirect(_url_mensal(acomp.competencia, aba="kanban"))


@login_required
@require_POST
def kanban_editar(request, pk, item_pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    item = get_object_or_404(ItemKanbanMensal, pk=item_pk, acompanhamento=acomp)
    antes = {
        "eixo": item.eixo,
        "descricao": item.descricao,
        "status": item.status,
        "prioridade": item.prioridade,
        "observacoes": item.observacoes,
    }

    eixo = (request.POST.get("eixo") or item.eixo).strip()
    descricao = (request.POST.get("descricao") or "").strip()
    status = (request.POST.get("status") or item.status).strip()
    prioridade = (request.POST.get("prioridade") or "").strip()
    observacoes = (request.POST.get("observacoes") or "").strip()

    eixos_validos = {c[0] for c in ItemKanbanMensal.EIXO_CHOICES}
    status_validos = {c[0] for c in ItemKanbanMensal.STATUS_CHOICES}
    prioridades_validas = {c[0] for c in ItemKanbanMensal.PRIORIDADE_CHOICES} | {""}

    if eixo not in eixos_validos or not descricao or status not in status_validos or prioridade not in prioridades_validas:
        messages.error(request, "Dados inválidos para atualização do item do Kanban.")
        return redirect(_url_mensal(acomp.competencia, aba="kanban"))

    item.eixo = eixo
    item.descricao = descricao
    item.status = status
    item.prioridade = prioridade
    item.observacoes = observacoes
    item.atualizado_por = request.user
    item.registrar_data_status()
    item.save()

    registrar_auditoria(
        usuario=request.user,
        acao="KANBAN_EDITAR_ITEM",
        entidade="ItemKanbanMensal",
        registro_id=item.pk,
        campo="kanban",
        valor_anterior=_json_str(antes),
        valor_novo=_json_str({"eixo": item.eixo, "status": item.status, "prioridade": item.prioridade}),
        justificativa=f"Ação editada no Kanban {acomp.competencia_mm_aaaa}: {item.descricao[:80]}",
    )
    messages.success(request, "Ação atualizada no Kanban Estratégico.")
    return redirect(_url_mensal(acomp.competencia, aba="kanban", extras={
        "eixo": request.POST.get("filtro_eixo", ""),
        "prioridade": request.POST.get("filtro_prioridade", ""),
        "modo": request.POST.get("modo", ""),
    }))


@login_required
@require_POST
def kanban_mover_status(request, pk, item_pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    item = get_object_or_404(ItemKanbanMensal, pk=item_pk, acompanhamento=acomp)
    novo_status = (request.POST.get("status") or "").strip()
    status_validos = {c[0] for c in ItemKanbanMensal.STATUS_CHOICES}
    if novo_status not in status_validos:
        messages.error(request, "Status inválido.")
        return redirect(_url_mensal(acomp.competencia, aba="kanban"))

    anterior = item.status
    if novo_status != anterior:
        item.status = novo_status
        item.atualizado_por = request.user
        item.registrar_data_status()
        item.save()
        registrar_auditoria(
            usuario=request.user,
            acao="KANBAN_MOVER_STATUS",
            entidade="ItemKanbanMensal",
            registro_id=item.pk,
            campo="status",
            valor_anterior=anterior,
            valor_novo=novo_status,
            justificativa=f"Kanban {acomp.competencia_mm_aaaa}: '{item.descricao[:60]}' movido de {anterior} para {novo_status}.",
        )
        messages.success(request, f"Ação movida para '{novo_status}'.")
    return redirect(_url_mensal(acomp.competencia, aba="kanban", extras={
        "eixo": request.POST.get("filtro_eixo", ""),
        "prioridade": request.POST.get("filtro_prioridade", ""),
        "modo": request.POST.get("modo", ""),
    }))


@login_required
@require_POST
def kanban_excluir(request, pk, item_pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    item = get_object_or_404(ItemKanbanMensal, pk=item_pk, acompanhamento=acomp)
    desc = item.descricao
    eixo = item.eixo
    item_id = item.pk
    item.delete()

    registrar_auditoria(
        usuario=request.user,
        acao="KANBAN_EXCLUIR_ITEM",
        entidade="ItemKanbanMensal",
        registro_id=item_id,
        campo="kanban",
        valor_anterior=_json_str({"eixo": eixo, "descricao": desc}),
        justificativa=f"Ação removida do Kanban {acomp.competencia_mm_aaaa}: [{eixo}] {desc[:80]}",
    )
    messages.success(request, "Ação removida do Kanban Estratégico.")
    return redirect(_url_mensal(acomp.competencia, aba="kanban"))


@login_required
@require_POST
def kanban_sincronizar(request, pk):
    if not pode_editar_mensal_embrapii(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    res = sincronizar_sugestoes_kanban(acomp, usuario=request.user)
    if res["total"]:
        registrar_auditoria(
            usuario=request.user,
            acao="KANBAN_SINCRONIZAR_FONTES",
            entidade="AcompanhamentoMensalEmbrapii",
            registro_id=acomp.pk,
            campo="kanban",
            valor_novo=_json_str(res),
            justificativa=(
                f"Sincronização do Kanban {acomp.competencia_mm_aaaa}: +{res['total']} ação(ões) "
                f"(CRM={res['crm']}, Associados={res['associados']}, Semestral={res['semestral']})."
            ),
        )
        messages.success(
            request,
            f"Sincronização concluída: {res['total']} nova(s) ação(ões) adicionada(s) "
            f"(CRM AT: {res['crm']}, Associados: {res['associados']}, Semestral: {res['semestral']}).",
        )
    else:
        messages.info(request, "Nenhuma ação nova encontrada no CRM AT, Associados ou Prestação Semestral.")
    return redirect(_url_mensal(acomp.competencia, aba="kanban"))


@login_required
@require_GET
def exportar_xlsx_mensal(request, pk):
    """Exportação .xlsx Lossless restrita a Master, Admin e Auditor."""
    if not pode_exportar_mensal_xlsx(request.user):
        return sem_permissao(request)

    acomp = get_object_or_404(AcompanhamentoMensalEmbrapii, pk=pk)
    filename, payload = exportar_planilha_mensal_embrapii(acomp)

    registrar_auditoria(
        usuario=request.user,
        acao="EXPORTAR_XLSX_MENSAL",
        entidade="AcompanhamentoMensalEmbrapii",
        registro_id=acomp.pk,
        campo="xlsx",
        valor_novo=_json_str({"arquivo": filename, "tamanho_bytes": len(payload)}),
        justificativa=f"Exportação oficial EMBRAPII Mensal ({acomp.competencia_mm_aaaa}) gerada: {filename}",
    )
    resp = HttpResponse(
        payload,
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    resp["Content-Disposition"] = f'attachment; filename="{filename}"'
    return resp
