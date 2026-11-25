import datetime as dt

import pytest
from django.core.cache import cache
from django.utils import timezone

from pois.models import POI, Category
from trips.models import Leg, Member, Trip


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()


@pytest.fixture
def categories(db):
    return {s: Category.objects.create(slug=s, name=s.title()) for s in ("nature", "food", "history", "photo")}


@pytest.fixture
def trip(db):
    """Willich -> Trier, 3 days x 10 h, starting 09:00."""
    start = timezone.make_aware(dt.datetime(2026, 7, 1, 9, 0))
    t = Trip.objects.create(
        title="Test trip", start_name="Willich", start_lat=51.2634, start_lon=6.5471,
        dest_name="Trier", dest_lat=49.7499, dest_lon=6.6371, start_datetime=start, days=3, daily_hours=10,
    )
    Member.objects.create(trip=t, display_name="Lena", is_organizer=True)
    Leg.objects.create(trip=t, order=1, from_name="Willich", from_lat=51.2634, from_lon=6.5471,
                       to_name="Trier", to_lat=49.7499, to_lon=6.6371, mode="car")
    return t


@pytest.fixture
def organizer(trip):
    return trip.members.get(is_organizer=True)


@pytest.fixture
def pois(categories):
    """Two POIs within the car corridor of the Willich-Trier line, two outside it, one inactive."""
    def mk(slug, name, cats, lat, lon, dwell=60, active=True):
        p = POI.objects.create(slug=slug, name=name, latitude=lat, longitude=lon, dwell_minutes=dwell, active=active)
        p.categories.set([categories[c] for c in cats])
        return p
    return {
        "dom": mk("dom", "Cathedral", ["history"], 50.60, 6.75),                           # ~10 km from the route
        "eltz": mk("eltz", "Castle Eltz", ["history", "photo"], 50.2056, 7.3367),   # ~50 km east of the route: outside
        "lake": mk("lake", "Lake Near Route", ["nature"], 50.50, 6.70),                    # ~7 km from the route
        "far": mk("far", "Munich Beer Hall", ["food"], 48.1351, 11.5820),
        "off": mk("off", "Closed Museum", ["history"], 50.9, 6.8, active=False),
    }


@pytest.fixture
def client_member(client, trip, organizer):
    """A test client that is logged in as the organiser."""
    from trips.access import SESSION_KEY
    session = client.session
    session[SESSION_KEY] = {trip.code: organizer.pk}
    session.save()
    return client
