"""Edição auditada e exportações do plano anual (L7, RF-113/RF-114/RN-021)."""
from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.audit.services import registrar_auditoria
from apps.core.decimals import para_decimal_seguro
from apps.accountability import overrides as overrides_prestacao
from apps.accountability import panel as painel_prestacao
from apps.accountability.models import Acompanhamento, KpiAcompanhamento
from apps.core.permissions import (
    FONTES_CAPTACAO,
    fontes_captacao_visiveis,
    pilares_editaveis_painel,
    pode_editar_painel,
    sem_permissao,
    usuario_pode_dashboard_pilar,
)
from apps.core.templatetags.core_extras import milhoes_ptbr, numero_curto
from apps.pillars.models import Pilar

from .charts import geometria_fonte, geometria_pilares_ppi
from .forms import BASE_FIN, PainelFiltroForm
from .models import PlanoAnual
from .services import ANOS, BASES, PILARES_PPI, grade_edicao, painel as painel_anual, painel_pilar

LIMITE_VALOR = Decimal(10) ** 10
ACAO_BAIXAR = "baixar"
ACAO_RESTAURAR = "restaurar"


def _decimal_series(values):
    """Preserva séries financeiras em ``Decimal`` (mantendo ``None`` como indisponível)."""
    return [None if value is None else (value if isinstance(value, Decimal) else Decimal(str(value))) for value in values]


def contexto_painel(ano_param, base_param, usuario, acompanhamento=None, pilares_selecionados=None, periodo=None):
    """Contexto completo do painel anual (usado pela view `/` e pelo export).

    Com acompanhamento importado (o mais recente quando não indicado), o painel
    lê os snapshots via `apps.accountability.panel` (SDD §8) e a grade de
    edição traz os valores **efetivos** de
    `apps.accountability.overrides.grade_edicao_overrides` (SDD §9). Sem nenhum
    acompanhamento no banco, o fluxo legado sobre `PlanoAnual` segue inalterado.
    """
    ano = None if ano_param == "todos" else int(ano_param)
    if periodo:
        ano = periodo["ano"] if not periodo["ciclo"] and base_param == "fis" else None
        ano_param = str(ano) if ano is not None else "todos"
    if acompanhamento is None:
        acompanhamento = painel_prestacao.acompanhamento_padrao()
    from apps.entries.effective import limitar
    limitar(periodo)
    if (acompanhamento is not None and base_param == BASE_FIN
            and acompanhamento.resumos.filter(origem="TAB. 1").exists()):
        ano = None
        ano_param = "todos"
    editaveis = (
        set(pilares_editaveis_painel(usuario).values_list("codigo", flat=True))
        if usuario and usuario.is_authenticated else set()
    )
    if acompanhamento is not None:
        painel = painel_prestacao.painel_acompanhamento(
            ano, base_param, acompanhamento, pilares_selecionados,
            anos=periodo["anos"] if periodo and not periodo["ciclo"] and base_param == "fis" and len(periodo["anos"]) > 1 else None)
        grade = overrides_prestacao.grade_edicao_overrides(
            acompanhamento, base_param, editaveis or None)
        from apps.accountability.overview_edit import grade_dashboard
        grade_geral = grade_dashboard(acompanhamento, painel["base"], editaveis if pilares_selecionados is None else editaveis & set(pilares_selecionados))
    else:
        painel = painel_anual(ano, base_param, pilares_selecionados)
        grade = grade_edicao(base_param, editaveis or None)
        grade_geral = []
    destaque = None if ano is None else ANOS.index(ano)
    bloco_ppi = painel.get("graficos_ciclo", {}).get("ppi")
    from apps.core.overview import contexto_visao_geral

    contexto = {
        "painel": painel,
        "ano_param": ano_param,
        "base_param": base_param,
        "geo_fonte": {
            chave: geometria_fonte(
                _decimal_series(bloco["serie_previsto"]),
                _decimal_series(bloco["serie_executado"]),
                destaque,
            )
            for chave, bloco in painel["graficos"].items()
        },
        "geo_ppi": geometria_pilares_ppi(
            _decimal_series(bloco_ppi["serie_previsto"]),
            _decimal_series(bloco_ppi["serie_executado"]),
        ) if bloco_ppi and len(bloco_ppi["serie_previsto"]) == len(PILARES_PPI) else None,
        "grade_edicao": grade,
        "grade_edicao_geral": grade_geral,
        "base_plano": painel["base"],
        "pode_editar_painel": pode_editar_painel(usuario),
        "acompanhamento": acompanhamento,
        "acompanhamentos": painel_prestacao.lista_acompanhamentos(),
    }
    from apps.core.overview_period import aplicar_periodo, resolver_periodo
    aplicar_periodo(contexto, periodo or resolver_periodo({}, ano_param))
    return contexto_visao_geral(contexto, pilares_selecionados)


def _resolver_acomp_exportacao(request):
    """Acompanhamento da exportação (Ruling 25): parâmetro explícito senão o mais recente.

    Mesma resolução do painel da tela (`contexto_painel`); `None` mantém o
    fluxo legado sobre `PlanoAnual`. Lê GET ou POST (o editor envia o pk por
    POST ao "Aplicar e baixar"). pk malformado/desconhecido ⇒ 404, como no
    painel — link obsoleto nunca exporta silenciosamente outro acompanhamento.
    """
    bruto = (request.GET.get("acompanhamento")
             or request.POST.get("acompanhamento") or "").strip()
    if not bruto:
        return painel_prestacao.acompanhamento_padrao()
    if not bruto.isdigit():
        raise Http404("Acompanhamento inválido.")
    return get_object_or_404(Acompanhamento, pk=int(bruto))


def _painel_exportacao(ano, base_param, acomp, pilares_selecionados=None):
    """DTO da exportação — a mesma fonte do painel da tela (Ruling 25)."""
    if acomp is not None:
        return painel_prestacao.painel_acompanhamento(ano, base_param, acomp, pilares_selecionados)
    return painel_anual(ano, base_param, pilares_selecionados)


def _filtros_ou_padrao(params):
    form = PainelFiltroForm(params or None)
    if params and not form.is_valid():
        return None
    ano = form.cleaned_data["ano"] if params else "todos"
    base = form.cleaned_data["base"] if params else BASE_FIN
    return ano, base


def _resolver_pilar_escopo(request, fonte):
    """Resolve `?pilar=<pk>` (ou campo POST): (pilar|None, resposta_erro|None).

    404 se o pk não existe; 403 se o usuário não enxerga o pilar.
    """
    pk = (fonte.get("pilar") or "").strip()
    if not pk:
        return None, None
    pilar = get_object_or_404(Pilar, pk=pk)
    if not usuario_pode_dashboard_pilar(request.user, pilar):
        return None, sem_permissao(request)
    if pilar.codigo == "OUTRASFONTES":
        pilar = get_object_or_404(Pilar, codigo="AT", ativo=True)
    return pilar, None


def contexto_pilar(pilar, ano_param, base_param, usuario, acompanhamento=None, periodo=None):
    """Contexto do painel anual do pilar, legado ou importado."""
    ano = None if ano_param == "todos" else int(ano_param)
    novo = pilar.codigo in ("PDI", "FORMACAO", "STARTUPS", "INFRA", "AT")
    if novo:
        from apps.core.overview_period import resolver_periodo
        periodo = periodo or resolver_periodo({}, ano_param)
        ano = periodo["ano"] if base_param == "fis" and not periodo["ciclo"] else None
        ano_param = str(ano) if ano is not None else "todos"
    anos = periodo["anos"] if novo and base_param == "fis" and not periodo["ciclo"] and len(periodo["anos"]) > 1 else None
    from apps.entries.effective import limitar
    limitar(periodo)
    if acompanhamento is None:
        acompanhamento = painel_prestacao.acompanhamento_padrao()
    editaveis = (
        set(pilares_editaveis_painel(usuario).values_list("codigo", flat=True))
        if usuario and usuario.is_authenticated else set()
    )
    combinado = pilar.codigo in FONTES_CAPTACAO
    fontes = fontes_captacao_visiveis(usuario) if combinado else (pilar.codigo,)
    from apps.core.permissions import pilares_visiveis
    pilar_operacao = pilares_visiveis(usuario).filter(codigo__in=fontes).order_by("ordem").first()
    codigos_edicao = set(fontes) & editaveis
    if combinado:
        pp = painel_prestacao.painel_captacao(
            pilar, ano, base_param, acompanhamento, fontes_autorizadas=fontes, anos=anos)
        if base_param == BASE_FIN:
            ano_param = "todos"
            grade = []
            if novo:
                # Preserva a origem no PE e seus overrides; só muda a base de exibição.
                indicadores = painel_prestacao.painel_captacao(
                    pilar, None, "fis", acompanhamento, fontes_autorizadas=fontes)
                pp["blocos_recursos_percentuais"] = [
                    b for b in indicadores["blocos_fisicos"]
                    if b.get("unidade_indicador") == "Percentual"]
        elif acompanhamento is None:
            grade = grade_edicao(base_param, codigos_edicao or {"__nenhum__"})
        else:
            grade = overrides_prestacao.grade_edicao_overrides(
                acompanhamento, base_param, codigos_edicao or {"__nenhum__"})
    elif acompanhamento is None:
        pp = (painel_prestacao.painel_financeiro_pilar(pilar, None)
              if pilar.codigo in painel_prestacao.PILARES_TABELAS_FINANCEIRAS and base_param == BASE_FIN
              else painel_pilar(pilar, ano, base_param))
        grade = grade_edicao(base_param, ({pilar.codigo} & editaveis) or {"__nenhum__"})
    else:
        pp = painel_prestacao.painel_pilar_acompanhamento(
            pilar, ano, base_param, acompanhamento, anos=anos
        )
        grade = overrides_prestacao.grade_edicao_overrides(
            acompanhamento, base_param, ({pilar.codigo} & editaveis) or {"__nenhum__"}
        )
    destaque = None if ano is None else ANOS.index(ano)
    contexto = {
        "painel_pilar": pp,
        "ano_param": ano_param,
        "base_param": base_param,
        "geo_pilar": None if pp.get("visao_financeira_pilar") or combinado else geometria_fonte(
            _decimal_series(pp["serie_previsto"]),
            _decimal_series(pp["serie_executado"]),
            destaque,
        ),
        "grade_edicao": grade,
        "base_plano": pp["base"],
        "pilar_pk": pilar.pk,
        "pilar_operacao_pk": pilar_operacao.pk if pilar_operacao else pilar.pk,
        "pode_editar_pilar": pode_editar_painel(usuario) and bool(codigos_edicao) and (novo or not (combinado and base_param == BASE_FIN)),
        "acompanhamento": acompanhamento,
        "acompanhamentos": painel_prestacao.lista_acompanhamentos(),
    }
    if novo:
        from apps.accountability.overview_edit import grade_dashboard, grade_dashboard_fontes
        from apps.core.pillar_overview import apresentar_pilar
        if base_param == "fis" and pilar.codigo in ("PDI", "FORMACAO", "STARTUPS"):
            from apps.projects.presentation import quadro_entregaveis
            from apps.core.permissions import eh_gestor
            contexto["quadro_entregaveis"] = quadro_entregaveis(contexto)
            contexto["pode_gerenciar_book"] = eh_gestor(usuario)
        if base_param == "fis" and combinado and "AT" in fontes:
            from apps.projects.at_services import quadro_at
            contexto["quadro_entregaveis_at"] = quadro_at(contexto)
            contexto["pode_editar_produtos_at"] = "AT" in codigos_edicao
        montar_grade = grade_dashboard_fontes if combinado else grade_dashboard
        contexto.update(pilar_overview=True, grade_edicao_geral=montar_grade(acompanhamento, pp["base"], codigos_edicao) if acompanhamento else [], editor_codigos=sorted(codigos_edicao))
        if combinado and acompanhamento and not contexto["grade_edicao_geral"]:
            contexto["pode_editar_pilar"] = False
        return apresentar_pilar(contexto, periodo)
    return contexto


def _parse_grade(post, codigos_permitidos):
    """Devolve [(ano, pilar, base, campo, valor)] ou levanta ValueError/PermissionError."""
    pilares = {p.codigo: p for p in Pilar.objects.filter(ativo=True)}
    itens = []
    for chave, bruto in post.items():
        if not chave.startswith("v__"):
            continue
        partes = chave.split("__")
        if len(partes) != 5:
            raise ValueError(f"campo inválido: {chave}")
        _, ano_s, base, codigo, campo = partes
        if not ano_s.isdigit() or int(ano_s) not in ANOS:
            raise ValueError(f"ano inválido: {chave}")
        if base not in BASES:
            raise ValueError(f"base inválida: {chave}")
        if codigo not in pilares:
            raise ValueError(f"pilar inválido: {chave}")
        if campo not in ("previsto", "executado"):
            raise ValueError(f"campo inválido: {chave}")
        if codigo not in codigos_permitidos:
            raise PermissionError(codigo)
        try:
            valor = para_decimal_seguro(bruto)
        except InvalidOperation:
            raise ValueError(f"valor inválido: {chave}")
        if valor is None:
            raise ValueError(f"valor inválido: {chave}")
        if valor < 0 or valor >= LIMITE_VALOR:
            raise ValueError(f"valor fora do intervalo: {chave}")
        if base == "fisico" and valor != valor.to_integral_value():
            raise ValueError(f"base física exige inteiro: {chave}")
        itens.append((int(ano_s), pilares[codigo], base, campo, valor))
    return itens


def _parse_grade_overrides(post, acomp=None):
    """Itens de override do POST: [(ano, codigo, base, campo, valor|None)].

    Ano 0 representa o ciclo completo; os demais anos pertencem a `ANOS`.
    A unidade do KPI determina a precisão validada pelo serviço. Valores
    percentuais de Outras fontes são convertidos à fração usada na base.
    Valor vazio remove o ajuste e restaura o valor importado.
    """
    itens = []
    percentuais = set(KpiAcompanhamento.objects.filter(acompanhamento=acomp,
        pilar__codigo__in=("AT", "OUTRASFONTES"), unidade="Percentual").values_list("codigo", flat=True)) if acomp and post.get("edicao_dashboard") else set()
    for chave, bruto in post.items():
        if not chave.startswith("v__"):
            continue
        partes = chave.split("__")
        if len(partes) != 5:
            raise ValueError(f"campo inválido: {chave}")
        _, ano_s, base, codigo, campo = partes
        if not ano_s.isdigit() or int(ano_s) not in (0, *ANOS):
            raise ValueError(f"ano inválido: {chave}")
        if base not in BASES:
            raise ValueError(f"base inválida: {chave}")
        if campo not in overrides_prestacao.CAMPOS:
            raise ValueError(f"campo inválido: {chave}")
        if str(bruto).strip() == "":
            itens.append((int(ano_s), codigo, base, campo, None))
            continue
        try:
            valor = para_decimal_seguro(bruto)
        except InvalidOperation:
            raise ValueError(f"valor inválido: {chave}")
        if valor is None:
            itens.append((int(ano_s), codigo, base, campo, None))
            continue
        if not valor.is_finite() or valor < 0 or valor >= LIMITE_VALOR:
            raise ValueError(f"valor fora do intervalo: {chave}")
        if base == "fisico" and codigo in percentuais:
            valor /= 100
        itens.append((int(ano_s), codigo, base, campo, valor))
    return itens


def _aplicar_overrides(request, acomp):
    """POST do editor com `acompanhamento`: override manual auditado (SDD §9).

    Valor vazio remove o override (restaura o importado); `acao=restaurar` limpa
    todos os overrides do acompanhamento; `acao=baixar` aplica e devolve o HTML.
    O conjunto inteiro do submit vai numa transação única, com auditoria em
    `apps.accountability.overrides`.
    """
    filtros = _filtros_ou_padrao({"ano": request.POST.get("ano", "todos"), "base": request.POST.get("base", "fin")})
    ano_param, base_param = filtros or ("todos", "fin")
    pilar_escopo, erro = _resolver_pilar_escopo(request, request.POST)
    if erro is not None:
        return erro
    combinado = pilar_escopo is not None and pilar_escopo.codigo in FONTES_CAPTACAO
    if combinado and base_param == BASE_FIN and not request.POST.get("edicao_dashboard"):
        return sem_permissao(request)
    destino = (f"/pilar/{pilar_escopo.pk}/?ano={ano_param}&base={base_param}&acompanhamento={acomp.pk}"
               if pilar_escopo is not None else f"/?ano={ano_param}&base={base_param}&acompanhamento={acomp.pk}")
    if request.POST.get("edicao_dashboard"):
        from django.http import QueryDict
        filtros_destino = QueryDict(mutable=True)
        for campo in ("ano", "base", "mes_inicial", "mes_final", "filtrar_pilares"):
            filtros_destino[campo] = request.POST.get(campo, "")
        filtros_destino["acompanhamento"] = str(acomp.pk)
        filtros_destino.setlist("pilares", request.POST.getlist("pilares"))
        destino = (f"/pilar/{pilar_escopo.pk}/" if pilar_escopo else "/") + "?" + filtros_destino.urlencode()
    if request.POST.get("acao") == ACAO_RESTAURAR:
        escopo = ({"codigos": fontes_captacao_visiveis(request.user), "base": "fisico"}
                  if combinado else {})
        if request.POST.get("edicao_dashboard"):
            codigos = fontes_captacao_visiveis(request.user) if combinado else [pilar_escopo.codigo] if pilar_escopo else request.POST.getlist("pilares")
            escopo = {"base": "financeiro" if base_param == "fin" else "fisico", "codigos": codigos}
        if combinado and request.POST.get("edicao_dashboard"):
            from apps.accountability.overview_edit import escopos_edicao_fontes
            with transaction.atomic():
                removidos = sum(overrides_prestacao.restaurar_tudo(
                    acomp, request.user, codigos=codigos, base=origem, kpis=kpis)
                    for origem, kpis in escopos_edicao_fontes(acomp, escopo["base"], codigos))
        else:
            removidos = overrides_prestacao.restaurar_tudo(acomp, request.user, **escopo)
        messages.success(
            request, f"Valores importados restaurados ({removidos} ajuste(s) removido(s)).")
        return redirect(destino)
    try:
        itens = _parse_grade_overrides(request.POST, acomp)
    except ValueError as exc:
        messages.error(request, f"Edição rejeitada: {exc}")
        return redirect(destino)
    from apps.entries.models import BaseOperacional
    if BaseOperacional.objects.filter(acompanhamento=acomp).exists() and any(
        campo == "executado" or base == "financeiro" and codigo in ("AT", "OUTRASFONTES") and campo in ("previsto", "captado_anos_1_2", "captado_ano3_ytd")
        for _ano, codigo, base, campo, _valor in itens):
        messages.error(request, "Execução e captação devem ser atualizadas pela Operação, por indicador ou projeto.")
        return redirect(destino)
    if request.POST.get("edicao_dashboard"):
        base_editor = "financeiro" if base_param == "fin" else "fisico"
        if combinado:
            from apps.accountability.overview_edit import escopos_edicao_fontes
            escopos = dict(escopos_edicao_fontes(acomp, base_editor, fontes_captacao_visiveis(request.user)))
            if any(base not in escopos or (escopos[base] is not None and codigo not in escopos[base])
                   for _ano, codigo, base, _campo, _valor in itens):
                return sem_permissao(request)
        elif any(item[2] != base_editor for item in itens):
            return sem_permissao(request)
    if combinado:
        fontes = set(fontes_captacao_visiveis(request.user))
        fontes_kpis = dict(KpiAcompanhamento.objects.filter(
            acompanhamento=acomp, codigo__in=[item[1] for item in itens],
        ).values_list("codigo", "pilar__codigo"))
        if any((base == "fisico" and fontes_kpis.get(codigo) not in fontes) or (base == "financeiro" and codigo not in fontes)
               for _ano, codigo, base, _campo, _valor in itens):
            return sem_permissao(request)
    elif pilar_escopo is not None and request.POST.get("edicao_dashboard"):
        kpis = dict(KpiAcompanhamento.objects.filter(acompanhamento=acomp).values_list("codigo", "pilar__codigo"))
        if any((codigo if base == "financeiro" else kpis.get(codigo)) != pilar_escopo.codigo
               for _ano, codigo, base, _campo, _valor in itens):
            return sem_permissao(request)
    por_base = {}
    for item in itens:
        por_base.setdefault(item[2], []).append(item)
    try:
        with transaction.atomic():
            total = 0
            for base, sub in por_base.items():
                total += overrides_prestacao.aplicar_overrides(
                    acomp, base,
                    [(ano, codigo, campo, valor) for ano, codigo, _b, campo, valor in sub],
                    request.user)
    except PermissionDenied:
        return sem_permissao(request)
    except ValidationError as exc:
        messages.error(request, f"Edição rejeitada: {'; '.join(exc.messages)}")
        return redirect(destino)
    if request.POST.get("acao") == ACAO_BAIXAR:
        return exportar_html(request, ano_param, base_param,
                             pilar_pk=pilar_escopo.pk if pilar_escopo else None)
    messages.success(request, f"Valores do acompanhamento atualizados ({total} ajuste(s)).")
    return redirect(destino)


@login_required
@require_POST
def aplicar(request):
    """Aplica a grade de edição (atômico + auditado) ou aplica e baixa o HTML."""
    if not pode_editar_painel(request.user):
        return sem_permissao(request)
    if (request.POST.get("acompanhamento") or "").strip():
        # Editor sobre acompanhamento importado: destino é o override manual
        # (SDD §9); sem esse campo o fluxo legado abaixo segue idêntico.
        return _aplicar_overrides(request, _resolver_acomp_exportacao(request))
    pilar_escopo, erro = _resolver_pilar_escopo(request, request.POST)
    if erro is not None:
        return erro
    filtros = _filtros_ou_padrao({"ano": request.POST.get("ano", "todos"), "base": request.POST.get("base", "fin")})
    ano_param, base_param = filtros or ("todos", "fin")
    if pilar_escopo is not None and pilar_escopo.codigo in FONTES_CAPTACAO and base_param == BASE_FIN:
        return sem_permissao(request)
    destino = (
        f"/pilar/{pilar_escopo.pk}/?ano={ano_param}&base={base_param}"
        if pilar_escopo is not None
        else f"/?ano={ano_param}&base={base_param}"
    )
    permitidos = set(pilares_editaveis_painel(request.user).values_list("codigo", flat=True))
    if pilar_escopo is not None:
        escopo = (set(fontes_captacao_visiveis(request.user))
                  if pilar_escopo.codigo in FONTES_CAPTACAO else {pilar_escopo.codigo})
        if not permitidos & escopo:
            return sem_permissao(request)
        permitidos &= escopo
    try:
        itens = _parse_grade(request.POST, permitidos)
    except PermissionError:
        return sem_permissao(request)
    except ValueError as exc:
        messages.error(request, f"Edição rejeitada: {exc}")
        return redirect(destino)
    if (pilar_escopo is not None and pilar_escopo.codigo in FONTES_CAPTACAO
            and any(base != "fisico" for _ano, _pilar, base, _campo, _valor in itens)):
        return sem_permissao(request)
    with transaction.atomic():
        for ano, pilar, base, campo, valor in itens:
            obj, _ = PlanoAnual.objects.get_or_create(
                ano=ano, pilar=pilar, base=base, defaults={"previsto": 0, "executado": 0})
            anterior = getattr(obj, campo)
            if anterior == valor:
                continue
            setattr(obj, campo, valor)
            obj.atualizado_por = request.user
            obj.save(update_fields=[campo, "atualizado_em", "atualizado_por"])
            registrar_auditoria(
                request.user, "EDITAR_PLANO_ANUAL", "PlanoAnual", registro_id=str(obj.pk),
                campo=campo, valor_anterior=str(anterior), valor_novo=str(valor),
            )
    if request.POST.get("acao") == ACAO_BAIXAR:
        return exportar_html(request, ano_param, base_param,
                             pilar_pk=pilar_escopo.pk if pilar_escopo else None)
    messages.success(request, "Plano anual atualizado.")
    return redirect(destino)


@login_required
def exportar_csv(request):
    """CSV da visão corrente (ano × base), opcionalmente recortado por pilar."""
    filtros = _filtros_ou_padrao(request.GET)
    if filtros is None:
        return redirect("/?ano=todos&base=fin")
    ano_param, base_param = filtros
    pilar_escopo, erro = _resolver_pilar_escopo(request, request.GET)
    if erro is not None:
        return erro
    if pilar_escopo is not None:
        return _csv_pilar(request, pilar_escopo, ano_param, base_param)
    ano = None if ano_param == "todos" else int(ano_param)
    from apps.core.overview import resolver_pilares

    from apps.core.overview_period import resolver_periodo
    painel = contexto_painel(ano_param, base_param, request.user,
        _resolver_acomp_exportacao(request), resolver_pilares(request.GET), resolver_periodo(request.GET, ano_param))["painel"]
    unidade = "R$ milhoes" if painel["base"] == "financeiro" else "metas"
    periodo = painel["rotulo_periodo"]
    linhas = ["Bloco;Item;Indicador;Unidade;Período;Valor"]
    for grupo in painel["tabela"]["grupos"]:
        bloco = grupo["bloco"]
        captacao = bloco != "4.1 PPI"
        for linha in grupo["linhas"]:
            if linha.get("total"):
                continue
            ref = "Captado" if captacao else "Projetado"
            unidade_linha = unidade
            previsto, executado = linha["previsto"], linha["executado"]
            formatar = numero_curto
            if painel["base"] == "financeiro" and painel.get("valores_em_reais"):
                formatar = milhoes_ptbr
            elif linha.get("valores_percentuais"):
                unidade_linha = "%"
                previsto = None if previsto is None else previsto * 100
                executado = None if executado is None else executado * 100
            linhas.append(f"{bloco};{linha['rotulo']};{ref};{unidade_linha};{periodo};{formatar(previsto)}")
            linhas.append(f"{bloco};{linha['rotulo']};Executado;{unidade_linha};{periodo};{formatar(executado)}")
    hoje = date.today().isoformat()
    resposta = HttpResponse("﻿" + "\n".join(linhas) + "\n", content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = f"attachment; filename=dados_quiin_{base_param}_{ano_param}_{hoje}.csv"
    return resposta


def _csv_pilar(request, pilar, ano_param, base_param):
    """CSV do pilar usando o acompanhamento importado quando disponível."""
    from .services import ROTULOS_PAINEL

    acompanhamento = _resolver_acomp_exportacao(request)
    from apps.core.overview_period import resolver_periodo
    contexto = contexto_pilar(pilar, ano_param, base_param, request.user, acompanhamento, resolver_periodo(request.GET, ano_param))
    pp = contexto["painel_pilar"]
    ano_param = contexto["ano_param"]
    rotulo = ROTULOS_PAINEL.get(pilar.codigo, pilar.nome)
    linhas = ["Pilar;Ano;Previsto;Executado;Saldo;% Executado"]
    for linha in pp["tabela"]:
        pct = f"{linha['pct']}%" if linha["pct"] is not None else "—"
        linhas.append(
            f"{rotulo};{linha['rotulo']};{numero_curto(linha['previsto'])};"
            f"{numero_curto(linha['executado'])};{numero_curto(linha['saldo'])};{pct}"
        )
    hoje = date.today().isoformat()
    if pp.get("visao_captacao") and base_param != BASE_FIN:
        import csv
        from io import StringIO

        documento = StringIO(newline="")
        writer = csv.writer(documento, delimiter=";")
        writer.writerow(["Fonte", "Unidade", "Ano", "Meta", "Executado", "Saldo", "% Executado"])
        for bloco in pp["blocos_fisicos"]:
            for linha in bloco["tabela"]:
                valores = [linha[campo] for campo in ("previsto", "executado", "saldo")]
                if bloco.get("valores_percentuais"):
                    valores = [valor * 100 if valor is not None else None for valor in valores]
                writer.writerow([
                    bloco["rotulo"], "%" if bloco.get("valores_percentuais") else bloco["unidade_indicador"], linha["rotulo"],
                    *(numero_curto(valor) for valor in valores),
                    f"{linha['pct']}%" if linha["pct"] is not None else "—",
                ])
        conteudo = documento.getvalue()
    elif pp.get("visao_financeira_pilar"):
        import csv
        from io import StringIO

        documento = StringIO(newline="")
        writer = csv.writer(documento, delimiter=";")
        tabelas = ([pp["tabela_captacao"]] if pp.get("visao_captacao") else
                   [pp["tabela_visao_financeira"], pp["tabela_projetos_financeiros"]])
        for tabela in tabelas:
            writer.writerow([tabela["nome"]])
            writer.writerow(tabela["cabecalhos"])
            for linha in tabela["linhas"]:
                valores = []
                for celula in linha["celulas"]:
                    valor = celula["valor"]
                    if valor is None:
                        valor = "—"
                    elif celula["tipo"] == "data":
                        valor = valor.strftime("%d/%m/%Y")
                    elif celula["tipo"] in ("dinheiro", "percentual"):
                        valor = numero_curto(valor)
                        if celula["tipo"] == "percentual":
                            valor += "%"
                    valores.append(valor)
                writer.writerow(valores)
            writer.writerow([])
        for bloco in pp.get("blocos_recursos_percentuais", []):
            writer.writerow([bloco["titulo_indicador"]])
            writer.writerow(["Fonte", "Unidade", "Ano", "Meta", "Executado", "Saldo", "% Executado"])
            for linha in bloco["tabela"]:
                writer.writerow([
                    bloco["rotulo"], "%", linha["rotulo"],
                    *(numero_curto(linha[campo] * 100 if linha[campo] is not None else None)
                      for campo in ("previsto", "executado", "saldo")),
                    f"{linha['pct']}%" if linha["pct"] is not None else "—",
                ])
            writer.writerow([])
        if pp.get("carteira_fontes"):
            writer.writerow(["Carteira financeira por projeto"])
            writer.writerow(["Fonte", "Projeto", "Captado acumulado", "Realizado acumulado"])
            for projeto in pp["carteira_fontes"]:
                writer.writerow([projeto["codigo"], projeto["nome"], numero_curto(projeto.get("captado")), numero_curto(projeto.get("realizado"))])
        conteudo = documento.getvalue()
    else:
        conteudo = "\n".join(linhas) + "\n"
    resposta = HttpResponse("﻿" + conteudo, content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = (
        f"attachment; filename=dados_quiin_{base_param}_{ano_param}_{pilar.codigo}_{hoje}.csv"
    )
    return resposta


def _html_standalone(ano_param, base_param, usuario, pilar=None, acompanhamento=None, parametros=None):
    import re

    from django.contrib.staticfiles.finders import find
    from django.template.loader import render_to_string
    from apps.core.overview_period import resolver_periodo

    if pilar is None:
        from apps.core.overview import resolver_pilares
        parametros = parametros or {}
        contexto = contexto_painel(ano_param, base_param, usuario, acompanhamento,
            resolver_pilares(parametros), resolver_periodo(parametros, ano_param))
        template = "dashboard/standalone.html"
    else:
        contexto = contexto_pilar(
            pilar, ano_param, base_param, usuario, acompanhamento,
            resolver_periodo(parametros or {}, ano_param)
        )
        template = "dashboard/standalone_pilar.html"
    caminho_css = find("css/tailwind.css")
    contexto["standalone_css"] = open(caminho_css, encoding="utf-8").read() if caminho_css else ""
    caminho_overview = find("css/overview.css")
    if caminho_overview:
        with open(caminho_overview, encoding="utf-8") as arquivo:
            contexto["standalone_css"] += "\n" + arquivo.read()
    caminho_sprite = find("icons/sprite.svg")
    sprite = open(caminho_sprite, encoding="utf-8").read() if caminho_sprite else ""
    contexto["standalone_sprite"] = re.sub(r"<\?xml.*?\?>", "", sprite)
    contexto["standalone"] = True
    html = render_to_string(template, contexto)
    html = re.sub(r"/static/icons/sprite[^\"'#]*\.svg", "", html)
    return html


def exportar_html(request, ano_param="todos", base_param="fin", pilar_pk=None):
    """HTML standalone da visão corrente (RF-114/RF-126)."""
    filtros = _filtros_ou_padrao({"ano": ano_param, "base": base_param})
    ano_param, base_param = filtros or ("todos", "fin")
    pilar = None
    if pilar_pk is not None:
        pilar, erro = _resolver_pilar_escopo(request, {"pilar": str(pilar_pk)})
        if erro is not None:
            return erro
    # O painel geral e o painel do pilar exportam a visão corrente importada.
    acompanhamento = _resolver_acomp_exportacao(request)
    html = _html_standalone(ano_param, base_param, request.user, pilar, acompanhamento,
                            request.GET if request.method == "GET" else request.POST)
    hoje = date.today().isoformat()
    sufixo = f"_{pilar.codigo}" if pilar is not None else ""
    resposta = HttpResponse(html, content_type="text/html; charset=utf-8")
    resposta["Content-Disposition"] = (
        f"attachment; filename=dashboard_quiin_{base_param}_{ano_param}{sufixo}_{hoje}.html"
    )
    return resposta


@login_required
def download_html(request):
    filtros = _filtros_ou_padrao(request.GET)
    if filtros is None:
        return redirect("/?ano=todos&base=fin")
    pilar_pk = (request.GET.get("pilar") or "").strip() or None
    return exportar_html(request, *filtros, pilar_pk=pilar_pk)
