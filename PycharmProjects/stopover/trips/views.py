from django.contrib import messages
from django.db import transaction
from django.db.models import F
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .access import (current_member, get_trip_or_404, member_required, rate_limited,
                     remember_member)
from .forms import (CodeForm, InterestForm, JoinForm, ManualStopForm, ModeForm, SplitLegForm,
                    TripForm)
from .models import Leg, Member, Stop, Trip
from .services import budget as budget_service
from .services.suggestions import generate_suggestions, recompute_leg_stops
from .services.voting import annotate_stops, cast_vote
from django.conf import settings


def is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def home(request):
    return render(request, "trips/home.html", {"code_form": CodeForm()})


def trip_create(request):
    form = TripForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            trip = Trip.objects.create(
                title=d["title"], days=d["days"], daily_hours=d["daily_hours"], start_datetime=d["start_datetime"],
                start_name=d["start_place"].name, start_lat=d["start_place"].lat, start_lon=d["start_place"].lon,
                dest_name=d["dest_place"].name, dest_lat=d["dest_place"].lat, dest_lon=d["dest_place"].lon,
            )
            member = Member.objects.create(trip=trip, display_name=d["organizer_name"], is_organizer=True)
            Leg.objects.create(
                trip=trip, order=1, from_name=trip.start_name, from_lat=trip.start_lat, from_lon=trip.start_lon,
                to_name=trip.dest_name, to_lat=trip.dest_lat, to_lon=trip.dest_lon,
            )
        remember_member(request, member)
        messages.success(request, "Trip created. Next step: invite your group and choose interests.")
        return redirect("trips:detail", code=trip.code)
    return render(request, "trips/trip_form.html", {"form": form})


@require_POST
def join_code(request):
    if rate_limited(request, "join"):
        messages.error(request, "Too many attempts. Please wait a few minutes.")
        return redirect("trips:home")
    form = CodeForm(request.POST)
    if form.is_valid() and Trip.objects.filter(code=form.cleaned_data["code"]).exists():
        return redirect("trips:join", code=form.cleaned_data["code"])
    messages.error(request, "This invitation code is not valid.")
    return redirect("trips:home")


def join(request, code):
    if rate_limited(request, "join"):
        messages.error(request, "Too many attempts. Please wait a few minutes.")
        return redirect("trips:home")
    trip = Trip.objects.filter(code=code).first()
    if trip is None or trip.is_expired:
        messages.error(request, "This invitation code is not valid or the trip has expired.")
        return redirect("trips:home")
    if current_member(request, trip):
        return redirect("trips:detail", code=code)
    if not trip.invite_active:
        messages.error(request, "The organiser has closed the invitation for this trip.")
        return redirect("trips:home")
    full = trip.members.count() >= settings.STOPOVER["MAX_MEMBERS"]
    form = JoinForm(request.POST or None)
    if request.method == "POST" and not full and form.is_valid():
        member = Member.objects.create(trip=trip, display_name=form.cleaned_data["display_name"])
        remember_member(request, member)
        messages.success(request, f"Welcome, {member.display_name}! Please choose your interests.")
        return redirect("trips:interests", code=code)
    return render(request, "trips/join.html", {"trip": trip, "form": form, "full": full})


def rejoin(request, token):
    """Personal link: continue as the same member on another device."""
    member = get_object_or_404(Member.objects.select_related("trip"), token=token)
    if member.trip.is_expired:
        raise Http404
    remember_member(request, member)
    return redirect("trips:detail", code=member.trip.code)


@member_required()
def trip_detail(request, code):
    trip, member = request.trip, request.member
    members = list(trip.members.prefetch_related("interests"))
    stops = Stop.objects.filter(leg__trip=trip)
    voted = trip.members.filter(votes__isnull=False).distinct().count()
    def link(name, fragment=""):
        return reverse(name, args=[trip.code]) + fragment

    steps = [  # (label, done, url, button text)  - no url = no button
        ("Trip created", True, "", ""),
        (f"Invite the group ({len(members)}/{settings.STOPOVER['MAX_MEMBERS']} members)", len(members) > 1,
         "#invite", "Show link"),
        (f"Interests chosen ({sum(1 for m in members if m.interests.all())}/{len(members)} members)",
         all(m.interests.all() for m in members), link("trips:interests"), "Open"),
        (f"Legs & transport ({trip.legs.count()} leg(s))", True, link("trips:legs"), "Open"),
        (f"Stop suggestions ({stops.count()})", stops.exists(), link("trips:suggestions"), "Open"),
        (f"Voting ({voted}/{len(members)} members voted)", voted == len(members), link("trips:suggestions"), "Open"),
        ("Time budget check", stops.exists(), link("trips:budget"), "Open"),
        ("Final plan", False, link("trips:plan"), "Open"),
    ]
    invite_url = request.build_absolute_uri(reverse("trips:join", args=[trip.code]))
    own_link = request.build_absolute_uri(reverse("trips:rejoin", args=[member.token]))
    return render(request, "trips/detail.html", {
        "trip": trip, "member": member, "members": members, "steps": steps,
        "invite_url": invite_url, "own_link": own_link, "nav": "detail",
    })


@member_required(organizer_only=True)
@require_POST
def invite_toggle(request, code):
    trip = request.trip
    trip.invite_active = not trip.invite_active
    trip.save(update_fields=["invite_active"])
    messages.success(request, "Invitation is now " + ("open." if trip.invite_active else "closed."))
    return redirect("trips:detail", code=code)


@member_required(organizer_only=True)
@require_POST
def trip_delete(request, code):
    request.trip.delete()
    messages.success(request, "Trip deleted.")
    return redirect("trips:home")


@member_required()
def interests(request, code):
    trip, member = request.trip, request.member
    form = InterestForm(request.POST or None, initial={"interests": member.interests.all()})
    if request.method == "POST" and form.is_valid():
        member.interests.set(form.cleaned_data["interests"])
        messages.success(request, "Interests saved.")
        return redirect("trips:detail", code=code)
    members = trip.members.prefetch_related("interests")
    return render(request, "trips/interests.html", {"trip": trip, "member": member, "form": form,
                                                     "members": members, "nav": "interests"})


@member_required()
def legs(request, code):
    trip = request.trip
    return render(request, "trips/legs.html", {
        "trip": trip, "member": request.member, "legs": trip.legs.all(),
        "split_form": SplitLegForm(trip=trip), "nav": "legs",
    })


@member_required(organizer_only=True)
@require_POST
def leg_mode(request, code, leg_id):
    leg = get_object_or_404(Leg, pk=leg_id, trip=request.trip)
    form = ModeForm(request.POST)
    if form.is_valid():
        leg.mode = form.cleaned_data["mode"]
        leg.save(update_fields=["mode"])
        recompute_leg_stops(leg)
        messages.success(request, f"Transport for “{leg.from_name} → {leg.to_name}” changed to {leg.get_mode_display()}.")
    return redirect("trips:legs", code=code)


@member_required(organizer_only=True)
@require_POST
def leg_split(request, code):
    trip = request.trip
    form = SplitLegForm(request.POST, trip=trip)
    if not form.is_valid():
        for errs in form.errors.values():
            messages.error(request, " ".join(errs))
        return redirect("trips:legs", code=code)
    leg, place = form.cleaned_data["leg"], form.cleaned_data["place"]
    with transaction.atomic():
        Leg.objects.filter(trip=trip, order__gt=leg.order).update(order=F("order") + 1000)  # avoid unique clashes
        for later in Leg.objects.filter(trip=trip, order__gt=1000).order_by("-order"):
            later.order -= 999
            later.save(update_fields=["order"])
        Leg.objects.create(trip=trip, order=leg.order + 1, from_name=place.name, from_lat=place.lat,
                           from_lon=place.lon, to_name=leg.to_name, to_lat=leg.to_lat, to_lon=leg.to_lon,
                           mode=leg.mode)
        leg.to_name, leg.to_lat, leg.to_lon = place.name, place.lat, place.lon
        leg.save(update_fields=["to_name", "to_lat", "to_lon"])
        leg.stops.all().delete()  # positions are no longer valid; suggestions can be regenerated
    messages.success(request, f"Leg split at {place.name}. Suggestions of the changed leg were reset.")
    return redirect("trips:legs", code=code)


@member_required(organizer_only=True)
@require_POST
def leg_merge(request, code, leg_id):
    trip = request.trip
    leg = get_object_or_404(Leg, pk=leg_id, trip=trip)
    nxt = trip.legs.filter(order__gt=leg.order).first()
    if nxt is None:
        messages.error(request, "There is no following leg to merge with.")
        return redirect("trips:legs", code=code)
    with transaction.atomic():
        leg.to_name, leg.to_lat, leg.to_lon = nxt.to_name, nxt.to_lat, nxt.to_lon
        leg.save(update_fields=["to_name", "to_lat", "to_lon"])
        leg.stops.all().delete()
        nxt.delete()
        for later in Leg.objects.filter(trip=trip, order__gt=leg.order).order_by("order"):
            later.order -= 1
            later.save(update_fields=["order"])
    messages.success(request, "Legs merged. Suggestions of the merged leg were reset.")
    return redirect("trips:legs", code=code)


def stop_groups(trip, member):
    legs_qs = trip.legs.prefetch_related("stops__votes", "stops__poi__categories")
    groups = []
    for leg in legs_qs:
        stops = annotate_stops(list(leg.stops.all()), member)
        groups.append((leg, stops))
    return groups


@member_required()
def suggestions(request, code):
    trip, member = request.trip, request.member
    return render(request, "trips/suggestions.html", {
        "trip": trip, "member": member, "groups": stop_groups(trip, member),
        "manual_form": ManualStopForm(trip=trip), "nav": "suggestions",
        "need": settings.STOPOVER["ACCEPT_MIN_NET_VOTES"],
    })


@member_required()
def stops_partial(request, code):
    return render(request, "trips/_stop_list.html", {
        "trip": request.trip, "member": request.member, "groups": stop_groups(request.trip, request.member),
        "need": settings.STOPOVER["ACCEPT_MIN_NET_VOTES"],
    })


@member_required()
@require_POST
def generate(request, code):
    trip = request.trip
    from .services.suggestions import group_interest_ids
    if not group_interest_ids(trip):
        messages.warning(request, "Nobody has chosen interests yet. Please choose at least one interest first.")
        return redirect("trips:interests", code=code)
    created = generate_suggestions(trip)
    if created:
        messages.success(request, f"{created} new stop suggestion(s) added. Now vote!")
    else:
        messages.info(request, "No new matching POIs found near your route. Try other interests, a different "
                               "transport mode, or add POIs to data/pois.csv.")
    return redirect("trips:suggestions", code=code)


@member_required()
@require_POST
def vote(request, code, stop_id):
    trip, member = request.trip, request.member
    stop = get_object_or_404(Stop.objects.select_related("poi", "leg"), pk=stop_id, leg__trip=trip)
    value = {"up": 1, "down": -1}.get(request.POST.get("value"))
    if value is None:
        return HttpResponse(status=400)
    cast_vote(stop, member, value)
    if is_htmx(request):
        stop = Stop.objects.select_related("poi", "leg").prefetch_related("votes", "poi__categories").get(pk=stop.pk)
        annotate_stops([stop], member)
        response = render(request, "trips/_stop_card.html", {
            "trip": trip, "member": member, "stop": stop, "need": settings.STOPOVER["ACCEPT_MIN_NET_VOTES"]})
        response["HX-Trigger"] = "votesChanged"  # makes the budget box refresh itself
        return response
    return redirect(f"{reverse('trips:suggestions', args=[code])}#stop-{stop.pk}")


@member_required(organizer_only=True)
@require_POST
def stop_add(request, code):
    form = ManualStopForm(request.POST, trip=request.trip)
    if form.is_valid():
        from .services.geo import point_to_segment
        from .services.suggestions import detour_minutes
        leg, poi = form.cleaned_data["leg"], form.cleaned_data["poi"]
        if Stop.objects.filter(leg__trip=request.trip, poi=poi).exists():
            messages.info(request, f"{poi.name} is already on the list.")
        else:
            offset, t = point_to_segment(poi.latlon, leg.start, leg.end)
            Stop.objects.create(leg=leg, poi=poi, position=t, offset_km=round(offset, 2),
                                detour_min=detour_minutes(offset, leg.mode), manual=True)
            messages.success(request, f"{poi.name} added.")
    else:
        messages.error(request, "Could not add this stop.")
    return redirect("trips:suggestions", code=code)


@member_required(organizer_only=True)
@require_POST
def stop_remove(request, code, stop_id):
    stop = get_object_or_404(Stop, pk=stop_id, leg__trip=request.trip)
    stop.delete()
    messages.success(request, "Stop removed.")
    return redirect(request.POST.get("next") or reverse("trips:suggestions", args=[code]))


def budget_context(trip):
    result = budget_service.compute_budget(trip)
    shortening, after = budget_service.suggest_shortening(trip, result)
    return {"trip": trip, "result": result, "shortening": shortening, "after": after}


@member_required()
def budget(request, code):
    ctx = budget_context(request.trip)
    ctx.update({"member": request.member, "nav": "budget"})
    return render(request, "trips/budget.html", ctx)


@member_required()
def budget_partial(request, code):
    ctx = budget_context(request.trip)
    ctx["member"] = request.member
    return render(request, "trips/_budget.html", ctx)


@member_required()
def plan(request, code):
    trip = request.trip
    result = budget_service.compute_budget(trip)
    share_url = request.build_absolute_uri(reverse("trips:plan_public", args=[trip.plan_token]))
    return render(request, "trips/plan.html", {
        "trip": trip, "member": request.member, "result": result, "share_url": share_url, "nav": "plan",
    })


def plan_public(request, token):
    """Read-only plan for people without access to the trip (anyone with the link)."""
    trip = get_object_or_404(Trip, plan_token=token)
    if trip.is_expired:
        raise Http404
    return render(request, "trips/plan.html", {
        "trip": trip, "result": budget_service.compute_budget(trip), "public": True,
    })
