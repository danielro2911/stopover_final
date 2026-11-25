"""Place name -> coordinates.

Order of lookup: 1) "lat,lon" typed by the user, 2) data/places.csv (works offline),
3) OpenStreetMap Nominatim (if ONLINE_GEOCODING is on). Replace this module's `geocode`
to use another provider; the rest of the app only depends on `Place` and `PlaceNotFound`.
"""
import csv
import re
from dataclasses import dataclass
from functools import lru_cache

import requests
from django.conf import settings
from django.core.cache import cache


@dataclass(frozen=True)
class Place:
    name: str
    lat: float
    lon: float

    @property
    def latlon(self):
        return (self.lat, self.lon)


class PlaceNotFound(Exception):
    pass


_LATLON = re.compile(r"^\s*(-?\d{1,2}(?:\.\d+)?)\s*[,;/ ]\s*(-?\d{1,3}(?:\.\d+)?)\s*$")


def _norm(text):
    return " ".join(text.casefold().split())


@lru_cache(maxsize=4)
def _local_places(path):
    places = {}
    try:
        with open(path, newline="", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                places[_norm(row["name"])] = Place(row["name"], float(row["latitude"]), float(row["longitude"]))
    except FileNotFoundError:
        pass
    return places


def parse_latlon(text):
    m = _LATLON.match(text)
    if not m:
        return None
    lat, lon = float(m.group(1)), float(m.group(2))
    if -90 <= lat <= 90 and -180 <= lon <= 180:
        return Place(f"{lat:.4f}, {lon:.4f}", lat, lon)
    return None


def _nominatim(query):
    key = "geocode:" + _norm(query)
    if (hit := cache.get(key)) is not None:
        return hit or None
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": query, "format": "jsonv2", "limit": 1},
            headers={"User-Agent": settings.STOPOVER["USER_AGENT"]},
            timeout=5,
        )
        resp.raise_for_status()
        data = resp.json()
    except (requests.RequestException, ValueError):
        return None
    place = None
    if data:
        place = Place(data[0].get("name") or query, float(data[0]["lat"]), float(data[0]["lon"]))
    cache.set(key, place or False, 60 * 60 * 24 * 30)
    return place


def geocode(query):
    query = (query or "").strip()
    if not query:
        raise PlaceNotFound("Please enter a place.")
    if place := parse_latlon(query):
        return place
    local = _local_places(str(settings.STOPOVER["PLACES_CSV"]))
    if (place := local.get(_norm(query))) is not None:
        return place
    if settings.STOPOVER["ONLINE_GEOCODING"] and (place := _nominatim(query)):
        return Place(query.strip(), place.lat, place.lon)
    raise PlaceNotFound(
        f"Could not find “{query}”. Try a bigger town, add it to data/places.csv, or enter coordinates like 50.94, 6.96."
    )
