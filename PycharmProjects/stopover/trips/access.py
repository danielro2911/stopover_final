"""Guest access: members are identified by the Django session; no passwords."""
from functools import wraps

from django.contrib import messages
from django.core.cache import cache
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.conf import settings

from .models import Member, Trip

SESSION_KEY = "stopover_members"  # {trip_code: member_id}


def get_trip_or_404(code):
    trip = get_object_or_404(Trip, code=code)
    if trip.is_expired:
        raise Http404("This trip has expired.")
    return trip


def current_member(request, trip):
    member_id = request.session.get(SESSION_KEY, {}).get(trip.code)
    return Member.objects.filter(pk=member_id, trip=trip).first() if member_id else None


def remember_member(request, member):
    data = dict(request.session.get(SESSION_KEY, {}))
    data[member.trip.code] = member.pk
    request.session[SESSION_KEY] = data


def member_required(organizer_only=False):
    """Decorator: loads request.trip / request.member or redirects to the join page."""
    def decorator(view):
        @wraps(view)
        def wrapper(request, code, *args, **kwargs):
            trip = get_trip_or_404(code)
            member = current_member(request, trip)
            if member is None:
                messages.info(request, "Please join this trip first.")
                return redirect("trips:join", code=code)
            if organizer_only and not member.is_organizer:
                messages.error(request, "Only the organiser can do this.")
                return redirect("trips:detail", code=code)
            request.trip, request.member = trip, member
            return view(request, code, *args, **kwargs)
        return wrapper
    return decorator


def client_ip(request):
    return request.META.get("REMOTE_ADDR", "unknown")


def rate_limited(request, scope):
    """Very small per-IP rate limiter (NFR-04) to make guessing invitation codes impractical."""
    limit, window = settings.STOPOVER["JOIN_RATE_LIMIT"]
    key = f"rate:{scope}:{client_ip(request)}"
    cache.add(key, 0, window)
    try:
        return cache.incr(key) > limit
    except ValueError:
        cache.set(key, 1, window)
        return False
