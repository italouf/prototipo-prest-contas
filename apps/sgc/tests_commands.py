"""Testes dos comandos de operação do BI SGC (T05, T21, T23)."""
from datetime import datetime
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django.utils import timezone

from apps.sgc.models import Chamado, SyncRun
from apps.sgc.sync import SyncEmAndamento


@override_settings(DEBUG=True)
class SeedSgcDemoTests(TestCase):
    def test_seed_e_idempotente(self):
        call_command("seed_sgc_demo", stdout=StringIO())
        chamados = Chamado.objects.count()
        runs = SyncRun.objects.count()
        self.assertEqual(chamados, 24)

        call_command("seed_sgc_demo", stdout=StringIO())

        self.assertEqual(Chamado.objects.count(), chamados)
        self.assertEqual(SyncRun.objects.count(), runs)

    def test_seed_deixa_auditoria_verde(self):
        call_command("seed_sgc_demo", stdout=StringIO())
        saida = StringIO()
        call_command("auditar_bi_sgc", stdout=saida)
        self.assertIn("Auditoria BI SGC concluída", saida.getvalue())

    @override_settings(DEBUG=False)
    def test_seed_recusa_producao_sem_force(self):
        with self.assertRaises(CommandError):
            call_command("seed_sgc_demo", stdout=StringIO())


class AuditarBiSgcTests(TestCase):
    def test_auditoria_ok_com_base_consistente(self):
        Chamado.objects.create(
            ocor_id=1,
            status=Chamado.Status.ABERTO,
            data_abertura=timezone.make_aware(datetime(2026, 11, 1, 9, 0)),
        )
        saida = StringIO()
        call_command("auditar_bi_sgc", stdout=saida)
        self.assertIn("OK", saida.getvalue())

    def test_auditoria_avisa_andamento_desconhecido_sem_exit_code(self):
        Chamado.objects.create(
            ocor_id=3,
            status=Chamado.Status.ABERTO,
            andamento="Status novo da API",
            data_abertura=timezone.make_aware(datetime(2026, 11, 1, 9, 0)),
        )
        saida = StringIO()
        call_command("auditar_bi_sgc", stdout=saida)
        self.assertIn("andamento-desconhecido", saida.getvalue())
        self.assertIn("Status novo da API", saida.getvalue())

    def test_auditoria_avisa_divergencia_sem_exit_code(self):
        Chamado.objects.create(
            ocor_id=4,
            status=Chamado.Status.ABERTO,
            andamento="Concluído",
            data_abertura=timezone.make_aware(datetime(2026, 11, 1, 9, 0)),
        )
        saida = StringIO()
        call_command("auditar_bi_sgc", stdout=saida)
        self.assertIn("divergencia-andamento-status", saida.getvalue())
        self.assertIn("4", saida.getvalue())

    def test_auditoria_falha_com_status_divergente(self):
        Chamado.objects.create(
            ocor_id=2,
            status=Chamado.Status.CANCELADO,
            data_abertura=timezone.make_aware(datetime(2026, 11, 1, 9, 0)),
        )
        with self.assertRaises(CommandError):
            call_command("auditar_bi_sgc", stdout=StringIO())


class SincronizarSgcCommandTests(TestCase):
    @patch("apps.sgc.management.commands.sincronizar_sgc.sincronizar")
    def test_comando_ok(self, sincronizar_mock):
        sincronizar_mock.return_value = SyncRun(
            status=SyncRun.Status.OK, paginas=1, registros_recebidos=2, registros_upsert=2
        )
        saida = StringIO()
        call_command("sincronizar_sgc", stdout=saida)
        self.assertIn("concluída", saida.getvalue())
        sincronizar_mock.assert_called_once()

    @patch("apps.sgc.management.commands.sincronizar_sgc.sincronizar")
    def test_comando_parcial_falha_por_padrao(self, sincronizar_mock):
        sincronizar_mock.return_value = SyncRun(
            status=SyncRun.Status.PARCIAL, paginas=1, registros_recebidos=2,
            registros_upsert=2, mensagem="instabilidade",
        )
        with self.assertRaises(CommandError):
            call_command("sincronizar_sgc", stdout=StringIO())

    @patch("apps.sgc.management.commands.sincronizar_sgc.sincronizar")
    def test_comando_parcial_com_allow_partial_nao_falha(self, sincronizar_mock):
        sincronizar_mock.return_value = SyncRun(
            status=SyncRun.Status.PARCIAL, paginas=1, registros_recebidos=2,
            registros_upsert=2, mensagem="instabilidade",
        )
        call_command("sincronizar_sgc", "--allow-partial", stdout=StringIO())

    @patch("apps.sgc.management.commands.sincronizar_sgc.sincronizar")
    def test_comando_lock_em_andamento_falha(self, sincronizar_mock):
        sincronizar_mock.side_effect = SyncEmAndamento("em andamento")
        with self.assertRaises(CommandError):
            call_command("sincronizar_sgc", stdout=StringIO())
