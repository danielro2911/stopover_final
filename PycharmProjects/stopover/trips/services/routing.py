"""Routing adapter (port) with an OpenRouteService implementation and an offline estimate.

The rest of the app only calls `get_route(mode, a, b)`. To switch provider, change `_ors` or add another
function and call it from `get_route`. Results are cached; if the service fails, a clearly flagged
estimate is returned so the planner keeps working (requirement NFR-06).
"""
import logging
from dataclasses import dataclass

import requests
from django.conf import settings
from django.core.cache import cache

from .geo import haversine_km

log = logging.getLogger(__name__)
ORS_PROFILE = {"car": "driving-car", "bike": "cycling-regular", "hike": "foot-hiking"}


@dataclass(frozen=True)
class RouteResult:
    distance_km: float
    duration_min: float
    estimated: bool  # True = fallback estimate, not a real routing result


def estimate_route(mode, a, b):
    cfg = settings.STOPOVER
    distance = haversine_km(a, b) * cfg["CIRCUITY"][mode]
    return RouteResult(distance, distance / cfg["SPEED_KMH"][mode] * 60, True)


def _ors(mode, a, b):
    url = (
        "https://api.heigit.org/openrouteservice/v2/directions/"
        f"{ORS_PROFILE[mode]}"
    )

    resp = requests.post(
        url,
        json={
            "coordinates": [
                [a[1], a[0]],
                [b[1], b[0]]
            ]
        },
        headers={
            "Authorization": settings.STOPOVER["ORS_API_KEY"],
            "Content-Type": "application/json"
        },
        timeout=8,
    )

    resp.raise_for_status()

    summary = resp.json()["routes"][0]["summary"]

    return RouteResult(
        summary["distance"] / 1000,
        summary["duration"] / 60,
        False
    )


def get_route(mode, a, b):
    key = f"route:{mode}:{a[0]:.4f},{a[1]:.4f}:{b[0]:.4f},{b[1]:.4f}"
    if (hit := cache.get(key)) is not None:
        return hit
    result = None
    if settings.STOPOVER["ORS_API_KEY"]:
        try:
            result = _ors(mode, a, b)
        except Exception as exc:  # network, quota, bad response ... never break planning
            log.warning("Routing service failed (%s); using estimate", exc)
    if result is None:
        result = estimate_route(mode, a, b)
    cache.set(key, result, 60 * 60 * 24 * 7 if not result.estimated else 60 * 30)
    return result
