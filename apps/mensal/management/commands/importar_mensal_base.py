from pathlib import Path

from django.core.management.base import BaseCommand

from apps.mensal.importer import importar_base_planilha_mensal


class Command(BaseCommand):
    help = "Importa a carga inicial do Acompanhamento Mensal EMBRAPII (Outubro/2026 + Kanban Estratégico)."

    def add_arguments(self, parser):
        parser.add_argument("--arquivo", type=str, default="", help="Caminho opcional de planilha .xlsx.")
        parser.add_argument("--forcar-kanban", action="store_true", help="Reimporta os itens base do Kanban.")

    def handle(self, *args, **options):
        caminho = Path(options["arquivo"]) if options["arquivo"] else None
        res = importar_base_planilha_mensal(caminho=caminho, forcar_kanban=options["forcar_kanban"])
        self.stdout.write(
            self.style.SUCCESS(
                f"Carga inicial concluída (id={res['acompanhamento_id']}, "
                f"indicadores={res['indicadores_salvos']}, kanban={res['kanban_importados']})."
            )
        )
