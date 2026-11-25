from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from pois.importer import load_categories, load_pois


class Command(BaseCommand):
    help = "Load categories and POIs from the CSV files in data/ (create or update by slug)."

    def add_arguments(self, parser):
        parser.add_argument("--pois", default=str(settings.STOPOVER["POI_CSV"]), help="POI CSV file")
        parser.add_argument("--categories", default=str(settings.STOPOVER["CATEGORY_CSV"]), help="Category CSV file")
        parser.add_argument("--deactivate-missing", action="store_true",
                            help="Deactivate POIs that are in the database but not in the CSV")
        parser.add_argument("--dry-run", action="store_true", help="Validate and report, but do not save")

    def handle(self, *args, **opts):
        try:
            self._run(opts)
        except FileNotFoundError as exc:
            raise CommandError(f"File not found: {exc.filename}")

    def _run(self, opts):
        cats = load_categories(opts["categories"])
        if not cats.ok:
            raise CommandError("\n".join(cats.errors))
        self.stdout.write(f"Categories: {cats.created} new, {cats.updated} updated")

        res = load_pois(opts["pois"], deactivate_missing=opts["deactivate_missing"], dry_run=opts["dry_run"])
        if not res.ok:
            self.stderr.write(self.style.ERROR(f"{len(res.errors)} problem(s) found - nothing was imported:"))
            for err in res.errors:
                self.stderr.write("  - " + err)
            raise CommandError("POI import failed")
        suffix = " (dry run, nothing saved)" if opts["dry_run"] else ""
        self.stdout.write(self.style.SUCCESS(
            f"POIs: {res.created} new, {res.updated} updated, {res.deactivated} deactivated{suffix}"))
