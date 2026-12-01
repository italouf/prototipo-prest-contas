"""Rotas locais do Portal QuIIN."""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls", namespace="accounts")),
    path("", include("apps.core.urls", namespace="core")),
    path("prestacao/mensal/embrapii/", include("apps.mensal.urls", namespace="mensal")),
    path("prestacao/semestral/", include("apps.semestral.urls", namespace="semestral")),
    path("periodos/", include("apps.periods.urls", namespace="periods")),
    path("", include("apps.entries.urls", namespace="entries")),
    path("financeiro/", include("apps.finance.urls", namespace="finance")),
    path("financeiro/prestacao/", include("apps.accountability.urls", namespace="accountability")),
    path("relatorio/", include("apps.reports.urls", namespace="reports")),
    path("crm-at/", include("apps.crm_at.urls", namespace="crm_at")),
    path("gestao-at/", include("apps.gestao_at.urls", namespace="gestao_at")),
    path("talentos/", include("apps.talentos.urls", namespace="talentos")),
    path("projetos/", include("apps.projects.urls", namespace="projects")),
    path("entregaveis-at/", include("apps.projects.at_urls", namespace="deliverables_at")),
    path("materiais/", include("apps.projects.library_urls", namespace="materials")),
    path("auditoria/", include("apps.audit.urls", namespace="audit")),
    path("plano-anual/", include("apps.planning.urls", namespace="planning")),
    path("bi/sgc/", include("apps.sgc.urls", namespace="sgc")),
]

from apps.core import dev_views

urlpatterns += [path("dev/design-system/", dev_views.design_system, name="dev_design_system")]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
