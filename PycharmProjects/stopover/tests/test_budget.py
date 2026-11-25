import pytest

from trips.models import Stop, Vote
from trips.services import budget as b
from trips.services.budget import Event, build_schedule, compute_budget, summarise, suggest_shortening

BUF, WARN = 0.10, 0.90


def run(events, days=3, window=600, first_start=9 * 60):
    windows = [window] * days
    sched = build_schedule(events, windows=windows, start_dates=lambda i: i, first_day_start=first_start,
                           later_day_start=9 * 60, buffer=BUF, warn=WARN)
    return summarise(sched, events, days_available=days, windows=windows, buffer=BUF, warn=WARN)


def travel(minutes, brk=0):
    return Event("travel", minutes, "A → B", break_minutes=brk)


def stop(minutes):
    return Event("stop", minutes, "POI")


def test_tc01_simple_car_leg_fits():
    r = run([travel(240)], days=1)
    assert r.status == b.FITS and r.percent == 44  # 240 * 1.1 / 600


def test_tc02_hike_with_two_stops_fits():
    r = run([travel(180), stop(60), stop(60)], days=1)
    assert r.planned_minutes == 300 and r.total_with_buffer == 330 and r.status == b.FITS


def test_tc03_tight_warning():
    r = run([travel(500)], days=1)                      # 550 / 600 = 92 %
    assert r.status == b.TIGHT


def test_tc04_too_much():
    r = run([travel(540), stop(60)], days=1)            # 600 * 1.1 = 660 > 600
    assert r.status == b.TOO_MUCH and r.over_minutes == 60


def test_buffer_is_kept_free_every_day():
    r = run([travel(1000)], days=3)
    assert all(d.planned_minutes <= int(600 / 1.1) for d in r.days)


def test_travel_continues_on_next_day():
    r = run([travel(900)], days=3)
    assert r.days_used == 2 and r.days[1].items[0].continued is True
    assert r.days[1].items[0].start == 9 * 60            # day 2 starts at 09:00


def test_stop_is_not_split_and_moves_to_next_day():
    r = run([travel(500), stop(120)], days=3)           # day 1 capacity 545 -> stop does not fit
    assert r.days_used == 2 and r.days[1].items[0].kind == "stop"


def test_more_days_than_available_is_too_much():
    r = run([travel(600)] * 4, days=2)
    assert r.status == b.TOO_MUCH


def test_empty_plan():
    r = run([], days=2)
    assert r.days_used == 0 and r.status == b.FITS and r.planned_minutes == 0


@pytest.mark.parametrize("planned,status", [(490, b.FITS), (492, b.TIGHT), (545, b.TIGHT), (546, b.TOO_MUCH)])
def test_threshold_edges(planned, status):
    # window 600, buffer 10 %: 90 % <=> 490.9 min, 100 % <=> 545.45 min of planned time
    r = run([stop(planned)], days=1)
    assert r.status == status


def test_compute_budget_without_stops(trip):
    r = compute_budget(trip)
    assert r.stop_count == 0 and r.travel_minutes > 120 and r.estimated is True
    assert r.break_minutes >= 15                         # long car leg -> at least one break


def test_only_confirmed_stops_count(trip, organizer, pois):
    leg = trip.legs.first()
    s = Stop.objects.create(leg=leg, poi=pois["dom"], position=0.2)
    assert compute_budget(trip).stop_count == 0          # no votes yet
    Vote.objects.create(stop=s, member=organizer, value=1)
    with_stop = compute_budget(trip)
    assert with_stop.stop_count == 1 and with_stop.dwell_minutes == 60
    Vote.objects.filter(stop=s).update(value=-1)
    assert compute_budget(trip).stop_count == 0          # TC-05: down-voted stops are ignored


def test_changing_mode_changes_time(trip):
    car = compute_budget(trip).travel_minutes
    leg = trip.legs.first()
    leg.mode = "bike"
    leg.save()
    from django.core.cache import cache
    cache.clear()
    assert compute_budget(trip).travel_minutes > car


def test_shortening_removes_worst_stop_first(trip, organizer, pois, categories):
    from pois.models import POI
    leg = trip.legs.first()
    trip.days, trip.daily_hours = 1, 6
    trip.save()
    stops = []
    for i in range(3):
        p = POI.objects.create(slug=f"p{i}", name=f"P{i}", latitude=50.5, longitude=6.9, dwell_minutes=90)
        p.categories.add(categories["nature"])
        stops.append(Stop.objects.create(leg=leg, poi=p, position=0.4 + i / 10))
    # P0 has 2 up-votes, P1 one, P2 one -> P1/P2 are weaker (tie -> same cost, either is fine)
    other = trip.members.create(display_name="Jonas")
    Vote.objects.create(stop=stops[0], member=organizer, value=1)
    Vote.objects.create(stop=stops[0], member=other, value=1)
    Vote.objects.create(stop=stops[1], member=organizer, value=1)
    Vote.objects.create(stop=stops[2], member=organizer, value=1)
    current = compute_budget(trip)
    assert current.status == b.TOO_MUCH
    suggestions, after = suggest_shortening(trip, current)
    assert suggestions and suggestions[0]["stop"].net_votes == 1   # weakest first
    assert suggestions[0]["saved_min"] >= 90
    assert after.planned_minutes < current.planned_minutes
