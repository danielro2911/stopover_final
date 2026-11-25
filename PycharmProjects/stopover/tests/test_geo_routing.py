import pytest
from django.test import override_settings

from trips.services.geo import haversine_km, point_to_segment
from trips.services.geocoding import PlaceNotFound, geocode, parse_latlon
from trips.services.routing import estimate_route, get_route


def test_haversine_cologne_bonn():
    assert haversine_km((50.9375, 6.9603), (50.7374, 7.0982)) == pytest.approx(24.3, abs=0.5)


def test_point_to_segment_on_and_off_route():
    a, b = (50.0, 7.0), (51.0, 7.0)
    d, t = point_to_segment((50.5, 7.0), a, b)
    assert d == pytest.approx(0, abs=0.01) and t == pytest.approx(0.5, abs=0.01)
    d, t = point_to_segment((50.5, 7.1), a, b)          # ~7 km east of the line
    assert 6 < d < 8 and t == pytest.approx(0.5, abs=0.01)
    d, t = point_to_segment((52.0, 7.0), a, b)          # beyond the end -> clamped to t = 1
    assert t == 1.0 and d == pytest.approx(111, abs=2)


def test_estimate_depends_on_mode():
    a, b = (50.0, 7.0), (50.5, 7.0)
    car, bike, hike = (estimate_route(m, a, b) for m in ("car", "bike", "hike"))
    assert car.duration_min < bike.duration_min < hike.duration_min
    assert car.estimated is True


def test_get_route_is_cached_and_falls_back(monkeypatch):
    calls = {"n": 0}

    def boom(*args):
        calls["n"] += 1
        raise RuntimeError("service down")

    monkeypatch.setattr("trips.services.routing._ors", boom)
    from django.conf import settings
    with override_settings(STOPOVER={**settings.STOPOVER, "ORS_API_KEY": "x"}):
        r1 = get_route("car", (50, 7), (51, 7))
        r2 = get_route("car", (50, 7), (51, 7))
    assert r1.estimated and r1 == r2 and calls["n"] == 1


def test_geocode_local_latlon_and_unknown():
    assert geocode("Willich").lat == pytest.approx(51.26, abs=0.01)
    assert geocode("  köln ").name == "Köln"
    assert parse_latlon("50.94, 6.96").lon == pytest.approx(6.96)
    assert parse_latlon("200, 6") is None
    with pytest.raises(PlaceNotFound):
        geocode("Nowhereville-xyz")
