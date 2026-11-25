from django.conf import settings
from django.core.management.base import BaseCommand

from pois.importer import export_pois


class Command(BaseCommand):
    help = "Export all POIs from the database to a CSV file (e.g. after editing them in the admin)."

    def add_arguments(self, parser):
        parser.add_argument("--out", default=str(settings.STOPOVER["POI_CSV"]))
        parser.add_argument("--semicolon", action="store_true", help="Use ';' (for German Excel)")

    def handle(self, *args, **opts):
        export_pois(opts["out"], delimiter=";" if opts["semicolon"] else ",")
        self.stdout.write(self.style.SUCCESS(f"Exported to {opts['out']}"))
