#!/usr/bin/env python3
"""Measure the response time of the time budget (requirement NFR-01).

Builds a trip with 3 legs and 10 confirmed stops in a temporary in-memory database, then measures
  * compute_budget() with a cold and with a warm routing cache,
  * the HTTP request to the budget box (including the shortening suggestion),
  * the size of the HTML pages.
Routing uses the offline estimate, so no network is needed. With a live routing service the first
request per route section additionally contains the latency of that service.

Run:  python tools/measure_performance.py [--runs 60]
Pass criterion of NFR-01: 95th percentile <= 2000 ms.
"""
import argparse
import datetime as dt
import os
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings_test"
os.environ.setdefault("DJANGO_ALLOWED_HOSTS", "testserver,localhost")

import django  # noqa: E402

django.setup()
from django.conf import settings  # noqa: E402

settings.ALLOWED_HOSTS = ["testserver", "localhost"]
from django.core.cache import cache  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.test import Client  # noqa: E402
from django.utils import timezone  # noqa: E402

from pois.models import POI  # noqa: E402
from trips.access import SESSION_KEY  # noqa: E402
from trips.models import Leg, Member, Stop, Trip  # noqa: E402
from trips.services.budget import compute_budget  # noqa: E402
from trips.services.voting import cast_vote  # noqa: E402


def build_trip():
    trip = Trip.objects.create(
        title="Performance", start_name="Willich", start_lat=51.2634, start_lon=6.5471, dest_name="Trier",
        dest_lat=49.7499, dest_lon=6.6371, start_datetime=timezone.make_aware(dt.datetime(2026, 7, 1, 9, 0)),
        days=3, daily_hours=10)
    a = Member.objects.create(trip=trip, display_name="A", is_organizer=True)
    b = Member.objects.create(trip=trip, display_name="B")
    points = [("Willich", 51.2634, 6.5471), ("Köln", 50.9375, 6.9603), ("Cochem", 50.1461, 7.1667), ("Trier", 49.7499, 6.6371)]
    legs = [Leg.objects.create(trip=trip, order=i + 1, from_name=points[i][0], from_lat=points[i][1], from_lon=points[i][2],
                               to_name=points[i + 1][0], to_lat=points[i + 1][1], to_lon=points[i + 1][2]) for i in range(3)]
    for i, poi in enumerate(POI.objects.filter(active=True)[:10]):
        stop = Stop.objects.create(leg=legs[i % 3], poi=poi, position=0.1 + 0.08 * i)
        cast_vote(stop, a, 1)
        cast_vote(stop, b, 1)
    return trip, a


def summary(values):
    values = sorted(values)
    return statistics.median(values), values[max(int(0.95 * len(values)) - 1, 0)], values[-1]


def timed(fn, runs, before=None):
    out = []
    for _ in range(runs):
        if before:
            before()
        start = time.perf_counter()
        fn()
        out.append((time.perf_counter() - start) * 1000)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=60)
    runs = ap.parse_args().runs
    call_command("migrate", verbosity=0)
    call_command("load_pois", verbosity=0)
    trip, organiser = build_trip()
    result = compute_budget(trip)
    print(f"Trip: 3 legs, {result.stop_count} confirmed stops, status '{result.status}', {runs} runs each\n")

    rows = [("compute_budget, cold routing cache", timed(lambda: compute_budget(trip), runs, cache.clear)),
            ("compute_budget, warm routing cache", timed(lambda: compute_budget(trip), runs))]
    client = Client()
    session = client.session
    session[SESSION_KEY] = {trip.code: organiser.pk}
    session.save()
    rows.append(("HTTP budget box (with shortening suggestion)",
                 timed(lambda: client.get(f"/t/{trip.code}/budget/partial/", HTTP_HX_REQUEST="true"), runs)))
    print(f"{'measurement':48s} {'median':>8s} {'p95':>8s} {'max':>8s}   (ms)")
    for name, values in rows:
        med, p95, mx = summary(values)
        print(f"{name:48s} {med:8.1f} {p95:8.1f} {mx:8.1f}")
    for label, url in (("plan page", "plan/"), ("stops page", "stops/")):
        print(f"HTML size of the {label}: {len(client.get(f'/t/{trip.code}/{url}').content) / 1024:.1f} KB")
    p95 = summary(rows[2][1])[1]
    print(f"\nNFR-01 (p95 <= 2000 ms): {'PASSED' if p95 <= 2000 else 'FAILED'} (p95 = {p95:.1f} ms)")
    return 0 if p95 <= 2000 else 1


if __name__ == "__main__":
    sys.exit(main())
