"""Cria chamados SGC fictícios para demonstração local/E2E (nunca em produção)."""
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from apps.sgc.models import Chamado, SyncRun

AREAS = ("Infraestrutura", "Redes", "Sistemas", "Suporte", "Segurança")
CLASSIFICACOES = ("Incidente", "Requisição", "Melhoria", "Problema")
PRODUTOS = ("Rede", "Wi-Fi", "Portal", "Servidores", "Backup", "VPN", "E-mail")
TECNICOS = ("Ana Fictícia", "Bruno Fictício", "Carla Fictícia", "Diego Fictício")
ANDAMENTOS = ("Em andamento", "Aguardando solicitante", "Em análise", "Encerrado")


class Command(BaseCommand):
    help = "Cria chamados SGC fictícios e idempotentes para demonstração."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force", action="store_true",
            help="Permite rodar mesmo com DEBUG=False (use apenas em ambiente de teste).",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "seed_sgc_demo é exclusivo de desenvolvimento; use --force em ambiente de teste."
            )
        agora = timezone.now()
        criados = 0
        atualizados = 0
        for indice in range(1, 25):
            ocor_id = 900000 + indice
            area = AREAS[indice % len(AREAS)]
            classificacao = CLASSIFICACOES[indice % len(CLASSIFICACOES)]
            produto = PRODUTOS[indice % len(PRODUTOS)]
            tecnico = TECNICOS[indice % len(TECNICOS)]
            abertura = agora - timedelta(days=indice * 4 + 2, hours=indice)
            if indice % 5 == 0:
                status = Chamado.Status.CANCELADO
                fim = None
                cancelamento = abertura + timedelta(days=2)
                andamento = "Cancelado"
            elif indice % 3 == 0:
                status = Chamado.Status.ENCERRADO
                fim = abertura + timedelta(days=3 + indice % 7)
                cancelamento = None
                andamento = "Encerrado"
            else:
                status = Chamado.Status.ABERTO
                fim = None
                cancelamento = None
                andamento = ANDAMENTOS[indice % 3]
            dados = {
                "numero": f"SGC-DEMO-{indice:04d}",
                "site": "QUIIN",
                "titulo": f"Chamado fictício de {produto.lower()} #{indice:02d}",
                "area": area,
                "andamento": andamento,
                "classificacao": classificacao,
                "produto": produto,
                "solicitante_nome": f"Solicitante Fictício {indice:02d}",
                "solicitante_email": f"solicitante{indice:02d}@exemplo.test",
                "po_nome": "PO Fictício",
                "po_email": "po@exemplo.test",
                "tecnico_nome": tecnico,
                "tecnico_email": f"tecnico{indice % len(TECNICOS)}@exemplo.test",
                "tempo_aberto": None,
                "data_abertura": abertura,
                "data_fim": fim,
                "data_cancelamento": cancelamento,
                "status": status,
                "payload": {"seed": True, "OcorId": ocor_id},
            }
            _obj, criado = Chamado.objects.update_or_create(ocor_id=ocor_id, defaults=dados)
            criados += int(criado)
            atualizados += int(not criado)

        run = SyncRun.objects.filter(mensagem="seed_sgc_demo").first()
        if run is None:
            # Primeiro save define `iniciado_em` (auto_now_add); o segundo
            # grava `finalizado_em` depois dele, sem duração negativa.
            run = SyncRun.objects.create(mensagem="seed_sgc_demo")
        run.status = SyncRun.Status.OK
        run.origem = SyncRun.Origem.COMANDO
        run.paginas = 1
        run.registros_recebidos = 24
        run.registros_upsert = 24
        run.finalizado_em = timezone.now()
        run.save()

        self.stdout.write(self.style.SUCCESS(
            f"seed_sgc_demo: {criados} criados, {atualizados} atualizados."
        ))
