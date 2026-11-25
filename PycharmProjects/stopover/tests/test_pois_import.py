import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from pois.importer import export_pois, load_categories, load_pois
from pois.models import POI, Category


@pytest.fixture
def cat_file(tmp_path):
    f = tmp_path / "categories.csv"
    f.write_text("slug,name,icon,sort_order\nnature,Nature,🌲,1\nfood,Food,🍽️,2\n", encoding="utf-8")
    return f


def write(tmp_path, text, name="pois.csv"):
    f = tmp_path / name
    f.write_text(text, encoding="utf-8-sig")
    return f


def test_import_create_update_and_relink(db, tmp_path, cat_file):
    load_categories(cat_file)
    f = write(tmp_path, "slug,name,categories,latitude,longitude,dwell_minutes,description,active\n"
                        "a,Alpha,nature|food,50.1,7.1,30,First,1\n")
    res = load_pois(f)
    assert res.ok and res.created == 1
    f = write(tmp_path, "slug,name,categories,latitude,longitude,dwell_minutes,description,active\n"
                        "a,Alpha Renamed,food,50.1,7.1,45,First,1\n")
    res = load_pois(f)
    poi = POI.objects.get(slug="a")
    assert res.updated == 1 and poi.name == "Alpha Renamed" and poi.dwell_minutes == 45
    assert [c.slug for c in poi.categories.all()] == ["food"]


def test_semicolon_and_decimal_comma_from_german_excel(db, tmp_path, cat_file):
    load_categories(cat_file)
    f = write(tmp_path, "slug;name;categories;latitude;longitude;dwell_minutes;description;active\n"
                        "b;Bravo;nature;50,9413;6,9583;60;Text, mit Komma;ja\n")
    assert load_pois(f).ok
    poi = POI.objects.get(slug="b")
    assert poi.latitude == pytest.approx(50.9413) and poi.description == "Text, mit Komma"


def test_errors_are_reported_and_nothing_is_saved(db, tmp_path, cat_file):
    load_categories(cat_file)
    f = write(tmp_path, "slug,name,categories,latitude,longitude,dwell_minutes,description,active\n"
                        "ok,Fine,nature,50,7,30,,1\n"
                        "bad1,Bad Cat,spaceships,50,7,30,,1\n"
                        "bad2,Bad Lat,nature,95,7,30,,1\n"
                        "bad3,Bad Dwell,nature,50,7,1,,1\n")
    res = load_pois(f)
    assert not res.ok and len(res.errors) == 3
    assert "line 3" in res.errors[0] and "spaceships" in res.errors[0]
    assert POI.objects.count() == 0                      # all-or-nothing


def test_deactivate_missing_and_dry_run(db, tmp_path, cat_file):
    load_categories(cat_file)
    header = "slug,name,categories,latitude,longitude,dwell_minutes,description,active\n"
    load_pois(write(tmp_path, header + "a,A,nature,50,7,30,,1\nb,B,nature,50,7,30,,1\n"))
    res = load_pois(write(tmp_path, header + "a,A,nature,50,7,30,,1\n"), deactivate_missing=True, dry_run=True)
    assert res.deactivated == 1 and POI.objects.get(slug="b").active is True     # dry run: not saved
    load_pois(write(tmp_path, header + "a,A,nature,50,7,30,,1\n"), deactivate_missing=True)
    assert POI.objects.get(slug="b").active is False


def test_export_roundtrip(db, tmp_path, cat_file):
    load_categories(cat_file)
    header = "slug,name,categories,latitude,longitude,dwell_minutes,description,active\n"
    load_pois(write(tmp_path, header + 'a,A,nature|food,50.5,7.5,30,"Hello, world",1\n'))
    out = tmp_path / "out.csv"
    export_pois(out)
    POI.objects.all().delete()
    assert load_pois(out).ok and POI.objects.get(slug="a").description == "Hello, world"


def test_shipped_sample_data_is_valid(db):
    """data/pois.csv that ships with the project must always import cleanly."""
    call_command("load_pois")
    assert Category.objects.count() == 4 and POI.objects.count() >= 50
    with pytest.raises(CommandError):
        call_command("load_pois", pois="does-not-exist.csv")
