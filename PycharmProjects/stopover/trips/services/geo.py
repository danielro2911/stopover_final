"""Small geometry helpers (no external dependencies)."""
from math import asin, cos, hypot, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0088


def haversine_km(a, b):
    """Great-circle distance between two (lat, lon) points in km."""
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(h))


def point_to_segment(p, a, b):
    """Distance (km) from point p to the segment a-b and the relative position t (0..1) of the closest point.

    Uses a local flat projection around the segment, which is accurate enough for distances of a few hundred km.
    """
    lat0 = radians((a[0] + b[0]) / 2)

    def proj(pt):
        return radians(pt[1]) * cos(lat0) * EARTH_RADIUS_KM, radians(pt[0]) * EARTH_RADIUS_KM

    px, py = proj(p)
    ax, ay = proj(a)
    bx, by = proj(b)
    dx, dy = bx - ax, by - ay
    seg2 = dx * dx + dy * dy
    t = 0.0 if seg2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / seg2))
    return hypot(px - (ax + t * dx), py - (ay + t * dy)), t
