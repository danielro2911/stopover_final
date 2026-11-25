from django.db import transaction

from ..models import Vote


def cast_vote(stop, member, value):
    """Set, change or (when the same value is sent again) clear a member's vote. Returns the new value or 0."""
    if value not in (1, -1):
        raise ValueError("value must be +1 or -1")
    with transaction.atomic():
        vote = Vote.objects.filter(stop=stop, member=member).first()
        if vote and vote.value == value:
            vote.delete()
            return 0
        Vote.objects.update_or_create(stop=stop, member=member, defaults={"value": value})
        return value


def annotate_stops(stops, member=None):
    """Attach ups/downs/net/my_vote to each stop (expects votes to be prefetched)."""
    for stop in stops:
        votes = list(stop.votes.all())
        stop.ups = sum(1 for v in votes if v.value > 0)
        stop.downs = sum(1 for v in votes if v.value < 0)
        stop.net = stop.ups - stop.downs
        stop.my_vote = next((v.value for v in votes if member and v.member_id == member.id), 0)
    return stops
