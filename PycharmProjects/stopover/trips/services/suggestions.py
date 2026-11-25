"""Interest matching: pick POIs from the curated database that fit the route and the group."""
from django.conf import settings

from pois.models import POI

from ..models import Stop
from .geo import point_to_segment


def group_interest_ids(trip):
    """Return {category_id: number_of_members_interested}."""
    counts = {}
    for member in trip.members.prefetch_related("interests"):
        for cat in member.interests.all():
            counts[cat.id] = counts.get(cat.id, 0) + 1
    return counts


def detour_minutes(offset_km, mode):
    cfg = settings.STOPOVER
    road_km = 2 * offset_km * cfg["CIRCUITY"][mode]  # there and back
    return int(round(road_km / cfg["DETOUR_SPEED_KMH"][mode] * 60))


def generate_suggestions(trip, per_leg=None):
    """Create Stop rows for POIs that match the group's interests and lie near a leg.

    Every POI is assigned to the leg it is closest to. Existing stops (and their votes) are kept; calling this
    again only adds new candidates. Returns the number of new stops.
    """
    cfg = settings.STOPOVER
    per_leg = per_leg or cfg["SUGGESTIONS_PER_LEG"]
    legs = list(trip.legs.all())
    members = trip.members.count()
    interests = group_interest_ids(trip)
    if not legs or not interests:
        return 0

    already = set(Stop.objects.filter(leg__trip=trip).values_list("poi_id", flat=True))
    interested_members = {}  # category id -> set(member ids)
    for member in trip.members.prefetch_related("interests"):
        for cat in member.interests.all():
            interested_members.setdefault(cat.id, set()).add(member.id)

    candidates = POI.objects.filter(active=True, categories__id__in=interests.keys()).distinct().prefetch_related("categories")

    per_leg_candidates = {leg.id: [] for leg in legs}
    for poi in candidates:
        if poi.id in already:
            continue
        best = None  # (offset, leg, t)
        for leg in legs:
            offset, t = point_to_segment(poi.latlon, leg.start, leg.end)
            if offset <= cfg["CORRIDOR_KM"][leg.mode] and (best is None or offset < best[0]):
                best = (offset, leg, t)
        if best is None:
            continue
        offset, leg, t = best
        interested = set()
        for cat in poi.categories.all():
            interested |= interested_members.get(cat.id, set())
        match = len(interested) / members if members else 0
        closeness = 1 - offset / cfg["CORRIDOR_KM"][leg.mode]
        per_leg_candidates[leg.id].append((match + 0.2 * closeness, poi, leg, t, offset, match))

    created = 0
    for leg in legs:
        ranked = sorted(per_leg_candidates[leg.id], key=lambda c: c[0], reverse=True)[:per_leg]
        for _, poi, leg_, t, offset, match in ranked:
            Stop.objects.create(
                leg=leg_, poi=poi, position=t, offset_km=round(offset, 2),
                detour_min=detour_minutes(offset, leg_.mode), match_score=round(match, 2),
            )
            created += 1
    return created


def recompute_leg_stops(leg):
    """After a transport mode change: refresh position/offset/detour of the leg's stops."""
    for stop in leg.stops.select_related("poi"):
        offset, t = point_to_segment(stop.poi.latlon, leg.start, leg.end)
        stop.position, stop.offset_km, stop.detour_min = t, round(offset, 2), detour_minutes(offset, leg.mode)
        stop.save(update_fields=["position", "offset_km", "detour_min"])
