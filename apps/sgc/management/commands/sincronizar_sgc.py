"""Sincroniza os chamados do site QUIIN a partir da API SGC Plus."""
from datetime import date

from django.core.management.base import BaseCommand, CommandError

from apps.sgc.models import SyncRun
from apps.sgc.sync import SyncEmAndamento, sincronizar


class Command(BaseCommand):
    help = "Sincroniza a base local de chamados SGC (site QUIIN)."

    def add_arguments(self, parser):
        parser.add_argument("--desde", help="Data inicial de abertura (aaaa-mm-dd).")
        parser.add_argument("--ate", help="Data final de abertura (aaaa-mm-dd).")
        parser.add_argument("--site", default=None, help="Site SGC (padrão: QUIIN).")
        parser.add_argument("--page-size", type=int, default=None, help="Tamanho da página (1-500).")
        parser.add_argument(
            "--allow-partial", action="store_true",
            help="Não falha o processo quando a sincronização termina PARCIAL.",
        )

    def handle(self, *args, **options):
        desde = self._data(options.get("desde"), "desde")
        ate = self._data(options.get("ate"), "ate")
        try:
            run = sincronizar(
                origem=SyncRun.Origem.COMANDO,
                site=options.get("site"),
                data_abertura=desde,
                data_fechamento=ate,
                page_size=options.get("page_size"),
            )
        except SyncEmAndamento as exc:
            raise CommandError(str(exc)) from exc

        resumo = (
            f"status={run.status} páginas={run.paginas} "
            f"recebidos={run.registros_recebidos} upserts={run.registros_upsert}"
        )
        if run.status == SyncRun.Status.OK:
            self.stdout.write(self.style.SUCCESS(f"Sincronização SGC concluída ({resumo})."))
            return
        if run.status == SyncRun.Status.PARCIAL:
            self.stdout.write(self.style.WARNING(f"Sincronização SGC parcial ({resumo})."))
            if not options.get("allow_partial"):
                raise CommandError(f"Sincronização parcial: {run.mensagem}")
            return
        raise CommandError(f"Sincronização SGC falhou ({resumo}): {run.mensagem}")

    def _data(self, valor, nome):
        if not valor:
            return None
        try:
            return date.fromisoformat(valor)
        except ValueError as exc:
            raise CommandError(f"--{nome} inválido; use aaaa-mm-dd.") from exc
