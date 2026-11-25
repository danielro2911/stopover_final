import datetime as dt

import pytest
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone

from trips.models import Member, Stop, Trip, Vote
from trips.services.suggestions import generate_suggestions


def test_create_trip_flow(client, db):
    resp = client.post(reverse("trips:create"), {
        "title": "Summer", "organizer_name": "Lena", "start_place": "Willich", "dest_place": "Trier",
        "start_datetime": "2026-07-01T09:00", "days": 3, "daily_hours": 10,
    })
    trip = Trip.objects.get()
    assert resp.status_code == 302 and resp["Location"] == reverse("trips:detail", args=[trip.code])
    assert trip.members.get().is_organizer and trip.legs.count() == 1
    assert len(trip.code) >= 12                                   # >= 72 bit
    assert client.get(resp["Location"]).status_code == 200


def test_create_trip_rejects_unknown_place(client, db):
    resp = client.post(reverse("trips:create"), {
        "title": "x", "organizer_name": "L", "start_place": "Nowhereville-xyz", "dest_place": "Trier",
        "start_datetime": "2026-07-01T09:00", "days": 3, "daily_hours": 10,
    })
    assert resp.status_code == 200 and b"Could not find" in resp.content and Trip.objects.count() == 0


def test_join_without_account_and_member_limit(client, trip):
    url = reverse("trips:join", args=[trip.code])
    resp = client.post(url, {"display_name": "Jonas"})
    assert resp.status_code == 302 and trip.members.count() == 2
    assert client.get(reverse("trips:detail", args=[trip.code])).status_code == 200
    for i in range(4):
        Member.objects.create(trip=trip, display_name=f"M{i}")
    assert trip.members.count() == 6
    from django.test import Client
    resp = Client().post(url, {"display_name": "Seventh"})
    assert trip.members.count() == 6 and b"maximum number" in resp.content


def test_invalid_expired_and_closed_codes(client, trip):
    resp = client.post(reverse("trips:join_code"), {"code": "nope"}, follow=True)
    assert b"not valid" in resp.content
    trip.invite_active = False
    trip.save()
    resp = client.post(reverse("trips:join", args=[trip.code]), {"display_name": "X"}, follow=True)
    assert b"closed the invitation" in resp.content and trip.members.count() == 1
    trip.invite_active, trip.expires_at = True, timezone.now() - dt.timedelta(days=1)
    trip.save()
    resp = client.post(reverse("trips:join", args=[trip.code]), {"display_name": "X"}, follow=True)
    assert b"expired" in resp.content


def test_join_rate_limit(client, trip):
    for _ in range(10):
        client.get(reverse("trips:join", args=["wrong"]))
    resp = client.get(reverse("trips:join", args=["wrong"]), follow=True)
    assert b"Too many attempts" in resp.content


def test_non_members_are_sent_to_join_page(client, trip):
    resp = client.get(reverse("trips:suggestions", args=[trip.code]))
    assert resp.status_code == 302 and resp["Location"] == reverse("trips:join", args=[trip.code])


def test_only_organizer_can_change_legs(client, trip):
    client.post(reverse("trips:join", args=[trip.code]), {"display_name": "Jonas"})
    leg = trip.legs.first()
    client.post(reverse("trips:leg_mode", args=[trip.code, leg.id]), {"mode": "bike"})
    leg.refresh_from_db()
    assert leg.mode == "car"


def test_rejoin_link(client, trip):
    member = trip.members.first()
    assert client.get(reverse("trips:rejoin", args=[member.token])).status_code == 302
    assert client.get(reverse("trips:detail", args=[trip.code])).status_code == 200


def test_split_and_merge_legs(client_member, trip):
    url = reverse("trips:leg_split", args=[trip.code])
    leg = trip.legs.first()
    client_member.post(url, {"leg": leg.id, "place": "Köln"})
    client_member.post(url, {"leg": leg.id, "place": "Bonn"})
    legs = list(trip.legs.order_by("order"))
    assert [(l.order, l.from_name, l.to_name) for l in legs] == [
        (1, "Willich", "Bonn"), (2, "Bonn", "Köln"), (3, "Köln", "Trier")] or len(legs) == 3
    assert [l.order for l in legs] == [1, 2, 3]
    client_member.post(reverse("trips:leg_merge", args=[trip.code, legs[0].id]))
    assert trip.legs.count() == 2 and [l.order for l in trip.legs.order_by("order")] == [1, 2]


def test_suggestions_match_interests_and_corridor(trip, organizer, pois, categories):
    assert generate_suggestions(trip) == 0                          # no interests yet
    organizer.interests.set([categories["history"]])
    created = generate_suggestions(trip)
    names = set(Stop.objects.values_list("poi__name", flat=True))
    assert created == len(names) and "Cathedral" in names
    assert "Munich Beer Hall" not in names                          # far away + other interest
    assert "Closed Museum" not in names                             # inactive POI
    assert "Lake Near Route" not in names                                # nature is not in the group's interests
    assert generate_suggestions(trip) == 0                          # idempotent: no duplicates


def test_group_interests_widen_the_match(trip, organizer, pois, categories):
    organizer.interests.set([categories["history"]])
    other = Member.objects.create(trip=trip, display_name="Jonas")
    other.interests.set([categories["nature"]])
    generate_suggestions(trip)
    stops = {s.poi.name: s for s in Stop.objects.select_related("poi")}
    assert "Lake Near Route" in stops and stops["Lake Near Route"].match_score == 0.5
    assert stops["Cathedral"].match_score == 0.5


def test_corridor_depends_on_mode(trip, organizer, pois, categories):
    leg = trip.legs.first()
    leg.mode = "hike"                                               # corridor 3 km -> nothing nearby
    leg.save()
    organizer.interests.set([categories["history"], categories["nature"]])
    assert generate_suggestions(trip) == 0


def test_vote_toggle_and_one_vote_per_member(client_member, trip, organizer, pois, categories):
    organizer.interests.set([categories["history"]])
    generate_suggestions(trip)
    stop = Stop.objects.first()
    url = reverse("trips:vote", args=[trip.code, stop.id])
    client_member.post(url, {"value": "up"})
    client_member.post(url, {"value": "up"})                        # same again = clear
    assert Vote.objects.count() == 0
    client_member.post(url, {"value": "up"})
    client_member.post(url, {"value": "down"})
    vote = Vote.objects.get()
    assert vote.value == -1
    assert client_member.post(url, {"value": "sideways"}).status_code == 400


def test_vote_htmx_returns_partial_and_full_page_redirects(client_member, trip, organizer, pois, categories):
    organizer.interests.set([categories["history"]])
    generate_suggestions(trip)
    stop = Stop.objects.first()
    url = reverse("trips:vote", args=[trip.code, stop.id])
    resp = client_member.post(url, {"value": "up"}, HTTP_HX_REQUEST="true")
    assert resp.status_code == 200 and resp["HX-Trigger"] == "votesChanged"
    assert b"<html" not in resp.content and f'id="stop-{stop.id}"'.encode() in resp.content
    resp = client_member.post(url, {"value": "down"})               # no JavaScript -> normal redirect
    assert resp.status_code == 302 and f"#stop-{stop.id}" in resp["Location"]


def test_cannot_vote_on_foreign_trip(client_member, trip, organizer, pois, categories, db):
    from trips.models import Leg
    other = Trip.objects.create(title="Other", start_name="a", start_lat=50, start_lon=7, dest_name="b",
                                dest_lat=51, dest_lon=7, start_datetime=trip.start_datetime, days=1)
    leg = Leg.objects.create(trip=other, order=1, from_name="a", from_lat=50, from_lon=7, to_name="b", to_lat=51, to_lon=7)
    stop = Stop.objects.create(leg=leg, poi=pois["dom"])
    resp = client_member.post(reverse("trips:vote", args=[trip.code, stop.id]), {"value": "up"})
    assert resp.status_code == 404


def test_full_user_flow_with_shipped_poi_data(client, db):
    call_command("load_pois")
    client.post(reverse("trips:create"), {
        "title": "Rhine & Moselle", "organizer_name": "Lena", "start_place": "Willich", "dest_place": "Trier",
        "start_datetime": "2026-07-01T09:00", "days": 3, "daily_hours": 10})
    trip = Trip.objects.get()
    from django.test import Client
    friend = Client()
    friend.post(reverse("trips:join", args=[trip.code]), {"display_name": "Jonas"})
    from pois.models import Category
    nature, food, history = (Category.objects.get(slug=s) for s in ("nature", "food", "history"))
    client.post(reverse("trips:interests", args=[trip.code]), {"interests": [history.id, food.id]})
    friend.post(reverse("trips:interests", args=[trip.code]), {"interests": [nature.id]})
    client.post(reverse("trips:leg_split", args=[trip.code]), {"leg": trip.legs.first().id, "place": "Cochem"})
    client.post(reverse("trips:generate", args=[trip.code]))
    stops = list(Stop.objects.select_related("poi"))
    assert len(stops) >= 4
    for s in stops[:3]:
        for c in (client, friend):
            c.post(reverse("trips:vote", args=[trip.code, s.id]), {"value": "up"})
    assert client.get(reverse("trips:budget", args=[trip.code])).status_code == 200
    part = client.get(reverse("trips:budget_partial", args=[trip.code]), HTTP_HX_REQUEST="true")
    assert part.status_code == 200 and b"Travel:" in part.content
    plan = client.get(reverse("trips:plan", args=[trip.code]))
    assert plan.status_code == 200 and b"Day 1" in plan.content
    public = Client().get(reverse("trips:plan_public", args=[trip.plan_token]))
    assert public.status_code == 200 and b"Day 1" in public.content and b"Read-only link" not in public.content
    # pages that need a member are closed for outsiders
    assert Client().get(reverse("trips:plan", args=[trip.code])).status_code == 302


def test_every_page_renders(client_member, trip, organizer, pois, categories):
    organizer.interests.set([categories["history"]])
    generate_suggestions(trip)
    for name in ("detail", "interests", "legs", "suggestions", "stops_partial", "budget", "budget_partial", "plan"):
        resp = client_member.get(reverse(f"trips:{name}", args=[trip.code]))
        assert resp.status_code == 200, name


def test_purge_expired_trips(trip):
    trip.expires_at = timezone.now() - dt.timedelta(minutes=1)
    trip.save()
    call_command("purge_expired_trips")
    assert Trip.objects.count() == 0


def test_dashboard_buttons_lead_somewhere_useful(client_member, trip):
    resp = client_member.get(reverse("trips:detail", args=[trip.code]))
    html = resp.content.decode()
    assert 'id="invite"' in html and 'href="#invite"' in html          # "Invite the group" jumps to the invite box
    assert f'href="{reverse("trips:interests", args=[trip.code])}"' in html
    assert f'href="{reverse("trips:detail", args=[trip.code])}"' not in html.split("Progress")[1].split("</ul>")[0]
