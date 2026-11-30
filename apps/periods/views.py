"""Ações de período: abrir, fechar e reabrir (RF-043 a RF-045)."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.core.permissions import pode_gerenciar_periodos, sem_permissao
from .models import Periodo
from .services import abrir_periodo, fechar_periodo, reabrir_periodo


def _destino_seguro(request, fallback: str = "core:dashboard") -> str:
    destino = (request.POST.get("next") or "").strip()
    if not destino:
        return fallback
    if destino.startswith("/") and url_has_allowed_host_and_scheme(
        destino,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return destino
    if ":" in destino and "://" not in destino and not destino.startswith("//"):
        return destino
    return fallback


@login_required
@require_POST
def acao_periodo(request, pk, acao):
    if not pode_gerenciar_periodos(request.user):
        return sem_permissao(request)
    periodo = get_object_or_404(Periodo, pk=pk)
    try:
        if acao == "abrir":
            abrir_periodo(periodo, request.user)
            messages.success(request, f"Período {periodo.rotulo} aberto para lançamentos.")
        elif acao == "fechar":
            fechar_periodo(periodo, request.user)
            messages.success(request, f"Período {periodo.rotulo} fechado com snapshot.")
        elif acao == "reabrir":
            reabrir_periodo(periodo, request.user, request.POST.get("justificativa", ""))
            messages.success(request, f"Período {periodo.rotulo} reaberto para lançamentos.")
        else:
            raise ValidationError("Ação desconhecida.")
    except ValidationError as exc:
        messages.error(request, "; ".join(exc.messages))
    return redirect(_destino_seguro(request))
