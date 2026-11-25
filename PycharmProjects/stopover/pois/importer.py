"""CSV import/export for categories and POIs.

The CSV files in data/ are the easiest way to maintain the POI database:
edit them in Excel/LibreOffice/any editor, then run  `python manage.py load_pois`.
Both comma- and semicolon-separated files are accepted (German Excel writes ";"),
and decimal commas ("50,9413") are understood in semicolon files.
"""
import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction
from django.utils.text import slugify

from .models import POI, Category

POI_COLUMNS = ["slug", "name", "categories", "latitude", "longitude", "dwell_minutes", "description", "active"]
CATEGORY_COLUMNS = ["slug", "name", "icon", "sort_order"]
_TRUE = {"1", "true", "yes", "y", "ja", "j", "x", ""}
_FALSE = {"0", "false", "no", "n", "nein"}


@dataclass
class ImportResult:
    created: int = 0
    updated: int = 0
    deactivated: int = 0
    errors: list = field(default_factory=list)

    @property
    def ok(self):
        return not self.errors


def _read_rows(path):
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")
    first = text.splitlines()[0] if text.strip() else ""
    delimiter = ";" if first.count(";") > first.count(",") else ","
    reader = csv.DictReader(text.splitlines(), delimiter=delimiter)
    rows = []
    for line_no, row in enumerate(reader, start=2):
        clean = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if not any(clean.values()) or clean.get(next(iter(clean), ""), "").startswith("#"):
            continue  # skip empty lines and comment lines starting with '#'
        rows.append((line_no, clean))
    return rows


def _number(value):
    return float(value.replace(",", "."))


def load_categories(path):
    result = ImportResult()
    rows = _read_rows(path)
    with transaction.atomic():
        for order, (line_no, row) in enumerate(rows):
            slug = row.get("slug") or slugify(row.get("name", ""))
            if not slug or not row.get("name"):
                result.errors.append(f"{Path(path).name} line {line_no}: slug and name are required")
                continue
            sort_order = int(row["sort_order"]) if row.get("sort_order", "").isdigit() else order
            _, created = Category.objects.update_or_create(
                slug=slug, defaults={"name": row["name"], "icon": row.get("icon", ""), "sort_order": sort_order}
            )
            result.created += created
            result.updated += not created
        if result.errors:
            transaction.set_rollback(True)
    return result


def load_pois(path, deactivate_missing=False, dry_run=False):
    """Create/update POIs from a CSV file (matched by slug). All-or-nothing: any error aborts the import."""
    result = ImportResult()
    name = Path(path).name
    known_categories = {c.slug: c for c in Category.objects.all()}
    prepared = []
    seen = set()

    for line_no, row in _read_rows(path):
        where = f"{name} line {line_no}"
        poi_name = row.get("name", "")
        slug = row.get("slug") or slugify(poi_name)
        if not poi_name:
            result.errors.append(f"{where}: name is required")
            continue
        if slug in seen:
            result.errors.append(f"{where}: duplicate slug '{slug}'")
            continue
        seen.add(slug)
        try:
            lat, lon = _number(row["latitude"]), _number(row["longitude"])
        except (KeyError, ValueError):
            result.errors.append(f"{where} ({poi_name}): latitude/longitude missing or not a number")
            continue
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            result.errors.append(f"{where} ({poi_name}): coordinates out of range")
            continue
        try:
            dwell = int(float(row.get("dwell_minutes") or 45))
        except ValueError:
            result.errors.append(f"{where} ({poi_name}): dwell_minutes is not a number")
            continue
        if not 5 <= dwell <= 600:
            result.errors.append(f"{where} ({poi_name}): dwell_minutes must be between 5 and 600")
            continue
        cat_slugs = [s.strip() for s in re.split(r"[|;,]", row.get("categories", "")) if s.strip()]
        unknown = [s for s in cat_slugs if s not in known_categories]
        if unknown or not cat_slugs:
            result.errors.append(
                f"{where} ({poi_name}): unknown or missing categories {unknown or ''} "
                f"(known: {', '.join(known_categories) or 'none - load categories first'})"
            )
            continue
        active_raw = row.get("active", "").lower()
        if active_raw not in _TRUE | _FALSE:
            result.errors.append(f"{where} ({poi_name}): active must be 1/0, yes/no or ja/nein")
            continue
        prepared.append((slug, poi_name, cat_slugs, lat, lon, dwell, row.get("description", ""), active_raw in _TRUE))

    if result.errors:
        return result

    with transaction.atomic():
        for slug, poi_name, cat_slugs, lat, lon, dwell, description, active in prepared:
            poi, created = POI.objects.update_or_create(
                slug=slug,
                defaults={"name": poi_name, "latitude": lat, "longitude": lon, "dwell_minutes": dwell,
                          "description": description, "active": active},
            )
            poi.categories.set([known_categories[s] for s in cat_slugs])
            result.created += created
            result.updated += not created
        if deactivate_missing:
            result.deactivated = POI.objects.exclude(slug__in=seen).filter(active=True).update(active=False)
        if dry_run:
            transaction.set_rollback(True)
    return result


def export_pois(path, delimiter=","):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh, delimiter=delimiter)
        writer.writerow(POI_COLUMNS)
        for poi in POI.objects.prefetch_related("categories").order_by("name"):
            writer.writerow([
                poi.slug, poi.name, "|".join(c.slug for c in poi.categories.all()),
                poi.latitude, poi.longitude, poi.dwell_minutes, poi.description, 1 if poi.active else 0,
            ])
