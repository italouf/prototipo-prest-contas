"""Contexto de navegação para o layout base (R1)."""
from django.db.models import Count

from apps.entries.models import LancamentoOperacional as Lancamento
from apps.periods.models import Periodo


def nav(request):
    if not request.user.is_authenticated:
        return {}
    from apps.core.permissions import (
        papel_do_usuario,
        pilares_visiveis,
        pode_aprovar,
        pode_gerenciar_periodos,
        pode_importar_financeiro,
        pode_lancar,
        pode_ver_auditoria,
        pode_ver_bi_sgc,
    )

    pilares = pilares_visiveis(request.user)
    por_codigo = {p.codigo: p for p in pilares}
    try:
        from apps.planning.services import PILARES_COM_PAINEL

        if "AT" not in por_codigo and "OUTRASFONTES" in por_codigo:
            from apps.pillars.models import Pilar

            at = Pilar.objects.filter(codigo="AT", ativo=True).first()
            if at is not None:
                por_codigo["AT"] = at
        pilares_grupo = [por_codigo[c] for c in PILARES_COM_PAINEL if c in por_codigo]
    except Exception:
        pilares_grupo = []
    periodo_aberto = (
        Periodo.objects.filter(status__in=["ABERTO", "REABERTO"]).order_by("-competencia").first()
    )
    ultimo_periodo = Periodo.objects.order_by("-competencia").first()

    pendencias_nav = {}
    total_pendencias = 0
    pendencias_lancamentos = 0
    pendencias_aprovacao = 0
    if periodo_aberto is not None:
        contagens = dict(
            Lancamento.objects.filter(
                periodo=periodo_aberto, status__in=("ENVIADO", "DEVOLVIDO"),
                indicador__pilar__in=pilares,
            ).values("status").annotate(total=Count("pk")).values_list("status", "total")
        )
        if pode_lancar(request.user):
            pendencias_lancamentos = contagens.get("DEVOLVIDO", 0)
        if pode_aprovar(request.user):
            pendencias_aprovacao = contagens.get("ENVIADO", 0)
        if pode_aprovar(request.user):
            status_alvo = "ENVIADO"
        elif pode_lancar(request.user):
            status_alvo = "DEVOLVIDO"
        else:
            status_alvo = None
        if status_alvo:
            linhas = (
                Lancamento.objects.filter(
                    periodo=periodo_aberto, status=status_alvo, indicador__pilar__in=pilares
                )
                .values("indicador__pilar")
                .annotate(total=Count("pk"))
            )
            pendencias_nav = {item["indicador__pilar"]: item["total"] for item in linhas}
            total_pendencias = sum(pendencias_nav.values())

    if pode_aprovar(request.user):
        try:
            from apps.semestral.models import CompetenciaMensalPilar

            pendencias_aprovacao += CompetenciaMensalPilar.objects.filter(
                status_aprovacao="EM_ANALISE",
                configuracao_pilar__ativo=True,
            ).count()
        except Exception:
            pass

    return {
        "pode_ver_associados_at": pilares.filter(codigo="AT").exists(),
        "papel": papel_do_usuario(request.user),
        "pode_lancar": pode_lancar(request.user),
        "pode_aprovar": pode_aprovar(request.user),
        "pode_gerenciar_periodos": pode_gerenciar_periodos(request.user),
        "pode_importar_financeiro": pode_importar_financeiro(request.user),
        "pode_ver_auditoria": pode_ver_auditoria(request.user),
        "pode_ver_bi_sgc": pode_ver_bi_sgc(request.user),
        "pilares_nav": pilares,
        "pilares_grupo": pilares_grupo,
        "periodo_aberto_nav": periodo_aberto,
        "ultimo_periodo_nav": ultimo_periodo,
        "periodos_nav": Periodo.objects.order_by("-competencia"),
        "pendencias_nav": pendencias_nav,
        "total_pendencias": total_pendencias,
        "pendencias_lancamentos": pendencias_lancamentos,
        "pendencias_aprovacao": pendencias_aprovacao,
    }
