from django.contrib import admin

from apps.core.permissions import pode_ver_pii_bi_sgc

from .models import Chamado, SyncRun


@admin.register(Chamado)
class ChamadoAdmin(admin.ModelAdmin):
    list_display = ("numero", "titulo", "area", "status", "data_abertura", "tecnico_nome")
    list_filter = ("status", "area", "classificacao")
    search_fields = ("numero", "titulo", "tecnico_nome")
    readonly_fields = ("sincronizado_em", "ocor_id")
    exclude = ("payload",)
    date_hierarchy = "data_abertura"

    def has_module_permission(self, request):
        return pode_ver_pii_bi_sgc(request.user)

    def has_view_permission(self, request, obj=None):
        return (
            request.user.is_active
            and request.user.is_staff
            and pode_ver_pii_bi_sgc(request.user)
        )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(SyncRun)
class SyncRunAdmin(admin.ModelAdmin):
    list_display = (
        "iniciado_em", "finalizado_em", "status", "origem",
        "paginas", "registros_recebidos", "registros_upsert", "disparado_por",
    )
    list_filter = ("status", "origem")
    readonly_fields = (
        "iniciado_em", "finalizado_em", "status", "paginas", "registros_recebidos",
        "registros_upsert", "mensagem", "origem", "disparado_por",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
