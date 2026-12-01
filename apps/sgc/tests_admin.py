"""Testes do admin do BI SGC: PII e acesso restrito."""
from django.contrib.admin.sites import AdminSite
from django.contrib.auth.models import Permission
from django.test import RequestFactory, TestCase

from apps.accounts.models import User
from apps.core.permissions import adicionar_grupo, garantir_grupos
from apps.sgc.admin import ChamadoAdmin
from apps.sgc.models import Chamado


class ChamadoAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        garantir_grupos()
        cls.master = adicionar_grupo(
            User.objects.create(username="admin_master", is_staff=True, is_superuser=True),
            "Master",
        )
        cls.staff = User.objects.create(username="admin_staff", is_staff=True)
        cls.staff.user_permissions.add(
            Permission.objects.get(codename="view_chamado", content_type__app_label="sgc")
        )

    def setUp(self):
        self.admin = ChamadoAdmin(Chamado, AdminSite())

    def request_para(self, usuario):
        request = RequestFactory().get("/admin/sgc/chamado/")
        request.user = usuario
        return request

    def test_staff_sem_perfil_gestor_nao_ve_chamados(self):
        self.assertFalse(self.admin.has_view_permission(self.request_para(self.staff)))
        self.assertFalse(self.admin.has_module_permission(self.request_para(self.staff)))

    def test_master_ve_chamados(self):
        self.assertTrue(self.admin.has_view_permission(self.request_para(self.master)))
        self.assertTrue(self.admin.has_module_permission(self.request_para(self.master)))

    def test_payload_com_pii_nao_aparece_no_admin(self):
        self.assertIn("payload", self.admin.get_exclude(self.request_para(self.master)))
