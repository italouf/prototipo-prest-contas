"""Rotas do BI de chamados SGC: dashboard, tabela, drawer, CSV e sync manual."""
from __future__ import annotations

import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.audit.services import registrar_auditoria
from apps.core.permissions import (
    pode_sincronizar_bi_sgc,
    pode_ver_bi_sgc,
    pode_ver_pii_bi_sgc,
    sem_permissao,
)

from .client import SgcError
from .kanban import COLUNAS, agrupar_kanban
from .metrics import filtrar_chamados, resumo_dashboard
from .models import Chamado, SyncRun
from .sync import SyncEmAndamento, sincronizar

PAGINA_TAMANHO = 25
ORDENACAO = {
    "abertura": "data_abertura",
    "-abertura": "-data_abertura",
    "numero": "numero",
    "-numero": "-numero",
    "status": "status",
    "-status": "-status",
    "area": "area",
    "-area": "-area",
    "tecnico": "tecnico_nome",
    "-tecnico": "-tecnico_nome",
}


def _hx_parcial(request) -> bool:
    return bool(request.headers.get("HX-Request")) and not request.headers.get("HX-Boosted")


def _query_limpa(params):
    """Remove página e campos vazios para links/URLs compartilháveis."""
    consulta = params.copy()
    consulta.pop("page", None)
    for chave in list(consulta.keys()):
        if not consulta.get(chave):
            consulta.pop(chave)
    return consulta


def _ordenar(qs, params):
    escolha = (params.get("ordenar") or "-abertura").strip()
    campo = ORDENACAO.get(escolha, "-data_abertura")
    return qs.order_by(campo, "-ocor_id"), escolha if escolha in ORDENACAO else "-abertura"


def _query_sem(params, *chaves):
    consulta = _query_limpa(params)
    for chave in chaves:
        consulta.pop(chave, None)
    return consulta.urlencode()


def contexto_dashboard(request):
    visao = (request.GET.get("visao") or "").strip().lower()
    if visao not in ("tabela", "quadro"):
        visao = "tabela"

    parametros = request.GET
    if visao == "quadro":
        parametros = request.GET.copy()
        parametros.pop("coluna", None)
        parametros.pop("page", None)

    dados = resumo_dashboard(parametros)
    qs, ordenar = _ordenar(filtrar_chamados(parametros), parametros)
    page_obj = Paginator(qs, PAGINA_TAMANHO).get_page(parametros.get("page"))
    consulta = _query_limpa(parametros)
    coluna = dados["filtros"].get("coluna", "")
    rotulos = dict(COLUNAS)
    dados.update(
        {
            "page_obj": page_obj,
            "query_sem_page": consulta.urlencode(),
            "query_sem_visao": _query_sem(request.GET, "visao", "page", "coluna"),
            "query_sem_coluna": _query_sem(request.GET, "coluna", "page"),
            "visao": visao,
            "kanban": (
                agrupar_kanban(qs, hoje=timezone.localdate())
                if visao == "quadro"
                else None
            ),
            "coluna_rotulo": rotulos.get(coluna),
            "ordenar": ordenar,
            "pode_sincronizar": pode_sincronizar_bi_sgc(request.user),
            "pode_ver_pii": pode_ver_pii_bi_sgc(request.user),
        }
    )
    return dados


@login_required
def dashboard(request):
    if not pode_ver_bi_sgc(request.user):
        return sem_permissao(request)
    contexto = contexto_dashboard(request)
    if _hx_parcial(request):
        return render(request, "sgc/_painel.html", contexto)
    return render(request, "sgc/dashboard.html", contexto)


@login_required
def tabela(request):
    if not pode_ver_bi_sgc(request.user):
        return sem_permissao(request)
    return render(request, "sgc/_tabela.html", contexto_dashboard(request))


@login_required
@require_GET
def solicitantes(request):
    """Autocomplete de solicitantes; retorna apenas nomes e contagem."""
    if not pode_ver_bi_sgc(request.user):
        return JsonResponse({"erro": "Sem permissão."}, status=403)
    consulta = Chamado.objects.exclude(solicitante_nome="")
    termo = (request.GET.get("q") or "").strip()
    if termo:
        consulta = consulta.filter(solicitante_nome__icontains=termo)
    linhas = (
        consulta.values("solicitante_nome")
        .annotate(total=Count("pk"))
        .order_by("solicitante_nome")[:12]
    )
    return JsonResponse(
        {
            "resultados": [
                {"nome": linha["solicitante_nome"], "total": linha["total"]}
                for linha in linhas
            ]
        }
    )


@login_required
def chamado(request, ocor_id: int):
    if not pode_ver_bi_sgc(request.user):
        return sem_permissao(request)
    objeto = get_object_or_404(Chamado, ocor_id=ocor_id)
    return render(
        request,
        "sgc/_drawer.html",
        {
            "chamado": objeto,
            "pode_ver_pii": pode_ver_pii_bi_sgc(request.user),
            "status_exibicao": objeto.get_status_display(),
        },
    )


def _data_csv(valor) -> str:
    if valor is None:
        return ""
    if timezone.is_aware(valor):
        valor = timezone.localtime(valor)
    return valor.strftime("%d/%m/%Y %H:%M")


def _celula(valor) -> str:
    texto = "" if valor is None else str(valor)
    # Excel pode interpretar fórmulas mesmo após TAB/CR/espaços iniciais.
    if texto[:1] in ("\t", "\r", "\n") or texto.lstrip(" \t\r\n").startswith(
        ("=", "+", "-", "@")
    ):
        return "'" + texto
    return texto


@login_required
def exportar(request):
    if not pode_ver_bi_sgc(request.user):
        return sem_permissao(request)
    qs = filtrar_chamados(request.GET).order_by("-data_abertura", "-ocor_id")
    incluir_pii = pode_ver_pii_bi_sgc(request.user)

    resposta = HttpResponse(content_type="text/csv; charset=utf-8")
    resposta["Content-Disposition"] = (
        f'attachment; filename="chamados_sgc_{timezone.localdate():%Y%m%d}.csv"'
    )
    resposta.write("\ufeff")
    escritor = csv.writer(resposta, delimiter=";")
    cabecalho = [
        "Número", "Título", "Site", "Área", "Classificação", "Produto", "Andamento",
        "Status", "Abertura", "Encerramento", "Cancelamento", "Técnico",
    ]
    if incluir_pii:
        cabecalho += ["Solicitante", "E-mail do solicitante", "PO", "E-mail do PO",
                       "E-mail do técnico"]
    escritor.writerow(cabecalho)
    for item in qs.iterator():
        linha = [
            item.numero, item.titulo, item.site, item.area, item.classificacao,
            item.produto, item.andamento, item.get_status_display(),
            _data_csv(item.data_abertura), _data_csv(item.data_fim),
            _data_csv(item.data_cancelamento), item.tecnico_nome,
        ]
        if incluir_pii:
            linha += [
                item.solicitante_nome, item.solicitante_email, item.po_nome,
                item.po_email, item.tecnico_email,
            ]
        escritor.writerow([_celula(valor) for valor in linha])

    registrar_auditoria(
        request.user,
        "EXPORTAR_BI_SGC",
        "Chamado",
        valor_novo=f"{qs.count()} registros",
        origem="BI SGC",
    )
    return resposta


@login_required
@require_POST
def sincronizar_view(request):
    if not pode_sincronizar_bi_sgc(request.user):
        return sem_permissao(request)

    run = None
    aviso = ""
    try:
        run = sincronizar(origem=SyncRun.Origem.BOTAO, usuario=request.user)
    except SyncEmAndamento as exc:
        aviso = str(exc)
        messages.warning(request, aviso)
    except SgcError as exc:
        aviso = f"Falha ao sincronizar: {exc}"
        messages.error(request, aviso)
    else:
        if run.status == SyncRun.Status.OK:
            messages.success(
                request,
                f"Sincronização concluída: {run.registros_upsert} chamados atualizados.",
            )
        elif run.status == SyncRun.Status.PARCIAL:
            messages.warning(
                request,
                f"Sincronização parcial ({run.registros_recebidos} recebidos). "
                "A base anterior foi preservada.",
            )
        else:
            messages.error(request, f"Falha na sincronização: {run.mensagem}")

    if _hx_parcial(request):
        contexto = contexto_dashboard(request)
        contexto.update({"sync_run": run, "sync_aviso": aviso})
        return render(request, "sgc/_painel.html", contexto)
    consulta = _query_limpa(request.GET).urlencode()
    return redirect(reverse("sgc:dashboard") + (f"?{consulta}" if consulta else ""))
