"""Auditoria somente-leitura das invariantes do BI SGC."""
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Count
from django.utils import timezone

from apps.sgc.models import Chamado, SyncRun
from apps.sgc.sync import derivar_status


class Command(BaseCommand):
    help = "Audita invariantes do BI SGC (somente leitura)."

    def handle(self, *args, **options):
        falhas = []
        avisos = []

        def relatar(nome, ok, detalhe=""):
            self.stdout.write(f"[{'OK ' if ok else 'FALHA'}] {nome} {detalhe}".rstrip())
            if not ok:
                falhas.append(nome)

        total = Chamado.objects.count()
        if total:
            relatar("base-com-registros", True, f"({total} chamados)")
        else:
            avisos.append("base-vazia")
            self.stdout.write("[AVISO] base-vazia (nenhum chamado sincronizado)")

        divergentes = []
        sem_abertura = 0
        for item in Chamado.objects.only(
            "ocor_id", "status", "data_abertura", "data_fim", "data_cancelamento"
        ).iterator():
            esperado = derivar_status(item.data_fim, item.data_cancelamento)
            if item.status != esperado:
                divergentes.append(item.ocor_id)
            if item.data_abertura is None:
                sem_abertura += 1
                continue
            if item.data_fim and item.data_fim < item.data_abertura:
                divergentes.append(item.ocor_id)
            if item.data_cancelamento and item.data_cancelamento < item.data_abertura:
                divergentes.append(item.ocor_id)
        relatar("status-derivado-por-datas", not divergentes,
                f"({len(divergentes)} divergentes: {divergentes[:5]})")
        if sem_abertura:
            avisos.append("sem-data-abertura")
            self.stdout.write(
                f"[AVISO] sem-data-abertura ({sem_abertura} registros sem abertura)"
            )

        duplicados = list(
            Chamado.objects.values("ocor_id").annotate(total=Count("pk")).filter(total__gt=1)
        )
        relatar("ocor-id-unico", not duplicados, f"({len(duplicados)} duplicados)")

        antigos = timezone.now() - timedelta(hours=2)
        travados = SyncRun.objects.filter(
            status=SyncRun.Status.EXECUTANDO, iniciado_em__lt=antigos
        )
        relatar("sync-sem-execucao-travada", not travados.exists(),
                f"({travados.count()} execuções antigas em EXECUTANDO)")

        # A comparação campo-a-campo é feita em Python para funcionar em SQLite.
        invertidos = [
            run.pk for run in SyncRun.objects.filter(finalizado_em__isnull=False)
            if run.finalizado_em < run.iniciado_em
        ]
        relatar("sync-duracao-nao-negativa", not invertidos,
                f"({len(invertidos)} execuções invertidas)")

        if falhas:
            raise CommandError(f"Auditoria BI SGC com {len(falhas)} falha(s): {falhas}")
        self.stdout.write(self.style.SUCCESS(
            f"Auditoria BI SGC concluída ({len(avisos)} aviso(s))."
        ))
