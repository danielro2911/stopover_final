"""Time budget calculation (the core of the app).

compute_budget(trip) -> BudgetResult
    1. Collects the route: for every leg  start -> confirmed stops (ordered along the leg) -> end.
    2. Asks the routing adapter for the travel time of every section (+ breaks for car/bike).
    3. build_schedule() distributes travel and visits over the days. This function is pure
       (no database, no network), so it is easy to unit-test.

Rules (see requirements "Assumptions for the time calculation"):
    * planned time = travel + breaks + dwell time of confirmed stops
    * every day has `daily_hours` of active time; a buffer (default 10 %) is kept free at the end of each day
    * utilisation = planned time x (1 + buffer) / available time
    * status: <= 90 % "fits", <= 100 % "tight", otherwise "too_much"
"""
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .routing import get_route

FITS, TIGHT, TOO_MUCH = "fits", "tight", "too_much"


@dataclass
class Event:
    kind: str                 # "travel" (can be split over days) or "stop" (cannot)
    minutes: int
    label: str
    detail: str = ""
    mode: str = ""
    break_minutes: int = 0
    leg_id: int | None = None
    stop_id: int | None = None


@dataclass
class Item:
    kind: str
    label: str
    detail: str
    mode: str
    start: int                # minutes since midnight
    end: int
    continued: bool = False   # travel that continues from the previous day


@dataclass
class DayPlan:
    index: int
    date: object
    window_minutes: int
    items: list = field(default_factory=list)
    planned_minutes: int = 0

    @property
    def utilisation(self):
        return self.planned_minutes * (1 + settings.STOPOVER["BUFFER"]) / self.window_minutes if self.window_minutes else 0

    @property
    def day_start(self):
        return self.items[0].start if self.items else 0


@dataclass
class BudgetResult:
    days: list
    days_available: int
    available_minutes: int
    travel_minutes: int
    break_minutes: int
    dwell_minutes: int
    planned_minutes: int
    total_with_buffer: int
    utilisation: float
    status: str
    estimated: bool = False
    stop_count: int = 0

    @property
    def days_used(self):
        return len(self.days)

    @property
    def percent(self):
        return round(self.utilisation * 100)

    @property
    def over_minutes(self):
        return max(0, self.total_with_buffer - self.available_minutes)


def fmt_minutes(minutes):
    h, m = divmod(int(round(minutes)), 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def build_schedule(events, *, windows, start_dates, first_day_start, later_day_start, buffer, warn):
    """Distribute events over days.

    windows: list with the active minutes of day 1, 2, ... (the last value is reused for extra days)
    first_day_start / later_day_start: minutes since midnight at which the day begins
    Returns (days, status_inputs) - see compute_budget for the aggregation.
    """
    def window(i):
        return windows[min(i, len(windows) - 1)]

    def capacity(i):
        return max(1, int(window(i) / (1 + buffer)))

    days = []

    def new_day():
        i = len(days)
        start = first_day_start if i == 0 else later_day_start
        day = DayPlan(index=i + 1, date=start_dates(i), window_minutes=window(i))
        day._cursor = start
        days.append(day)
        return day

    def place(day, ev, minutes, continued=False):
        item = Item(ev.kind, ev.label, ev.detail, ev.mode, day._cursor, day._cursor + minutes, continued)
        day.items.append(item)
        day._cursor += minutes
        day.planned_minutes += minutes

    day = None
    for ev in events:
        if day is None:
            day = new_day()
        if ev.kind == "stop":
            if day.planned_minutes > 0 and day.planned_minutes + ev.minutes > capacity(day.index - 1):
                day = new_day()
            place(day, ev, ev.minutes)
        else:
            left, continued = ev.minutes, False
            while left > 0:
                free = capacity(day.index - 1) - day.planned_minutes
                if free <= 0:
                    day = new_day()
                    continue
                chunk = min(left, free)
                place(day, ev, chunk, continued)
                left -= chunk
                continued = True
    return days


def summarise(days, events, *, days_available, windows, buffer, warn, estimated=False):
    travel = sum(e.minutes - e.break_minutes for e in events if e.kind == "travel")
    breaks = sum(e.break_minutes for e in events if e.kind == "travel")
    dwell = sum(e.minutes for e in events if e.kind == "stop")
    planned = travel + breaks + dwell
    available = sum(windows[min(i, len(windows) - 1)] for i in range(days_available))
    total = round(planned * (1 + buffer))
    utilisation = total / available if available else 0
    too_much = (
        utilisation > 1
        or len(days) > days_available
        or any(d.utilisation > 1 + 1e-9 for d in days)
    )
    status = TOO_MUCH if too_much else (TIGHT if utilisation > warn else FITS)
    return BudgetResult(
        days=days, days_available=days_available, available_minutes=available,
        travel_minutes=travel, break_minutes=breaks, dwell_minutes=dwell, planned_minutes=planned,
        total_with_buffer=total, utilisation=utilisation, status=status, estimated=estimated,
        stop_count=sum(1 for e in events if e.kind == "stop"),
    )


def confirmed_stops(leg, exclude=()):
    """Stops whose net votes reach the threshold (default: more thumbs up than down), ordered along the leg."""
    need = settings.STOPOVER["ACCEPT_MIN_NET_VOTES"]
    stops = [s for s in leg.stops.all() if s.id not in exclude and s.net_votes >= need]
    return sorted(stops, key=lambda s: s.position)


def build_events(trip, exclude=()):
    cfg = settings.STOPOVER
    events, estimated = [], False
    legs = trip.legs.prefetch_related("stops__votes", "stops__poi").order_by("order")
    for leg in legs:
        points = [(leg.from_name, leg.start, None)]
        points += [(s.poi.name, s.poi.latlon, s) for s in confirmed_stops(leg, exclude)]
        points.append((leg.to_name, leg.end, None))
        for i in range(len(points) - 1):
            (n1, p1, _), (n2, p2, stop) = points[i], points[i + 1]
            route = get_route(leg.mode, p1, p2)
            estimated = estimated or route.estimated
            travel = int(round(route.duration_min))
            breaks = (travel // cfg["BREAK_EVERY_MIN"]) * cfg["BREAK_MIN"] if leg.mode in cfg["BREAK_MODES"] else 0
            if travel + breaks > 0:
                detail = f"{route.distance_km:.0f} km by {leg.get_mode_display().lower()}"
                if breaks:
                    detail += f", incl. {breaks} min break"
                events.append(Event("travel", travel + breaks, f"{n1} → {n2}", detail, leg.mode, breaks, leg.id))
            if stop is not None:
                events.append(Event("stop", stop.poi.dwell_minutes, stop.poi.name,
                                    f"visit, about {stop.poi.dwell_minutes} min", leg.mode, 0, leg.id, stop.id))
    return events, estimated


def compute_budget(trip, exclude=()):
    cfg = settings.STOPOVER
    events, estimated = build_events(trip, exclude)
    start = timezone.localtime(trip.start_datetime)
    first_start = start.hour * 60 + start.minute
    first_window = min(trip.daily_minutes, 24 * 60 - first_start)
    windows = [max(first_window, 1)] + [trip.daily_minutes] * max(trip.days - 1, 0) or [trip.daily_minutes]
    days = build_schedule(
        events, windows=windows,
        start_dates=lambda i: start.date() + timedelta(days=i),
        first_day_start=first_start, later_day_start=cfg["DAILY_START_HOUR"] * 60,
        buffer=cfg["BUFFER"], warn=cfg["WARN_THRESHOLD"],
    )
    return summarise(days, events, days_available=trip.days, windows=windows,
                     buffer=cfg["BUFFER"], warn=cfg["WARN_THRESHOLD"], estimated=estimated)


def suggest_shortening(trip, current):
    """If the plan is too long, propose which confirmed stops to drop.

    Rule: remove the stop with the fewest net votes first (ties: the one that costs the most time, i.e. dwell
    time + detour), recompute, and repeat until the plan no longer exceeds the time window.
    Returns (suggestions, resulting_budget); each suggestion is {"stop": Stop, "saved_min": int}.
    """
    if current.status != TOO_MUCH:
        return [], current
    legs = trip.legs.prefetch_related("stops__votes", "stops__poi")
    candidates = [s for leg in legs for s in confirmed_stops(leg)]
    excluded, suggestions, result = set(), [], current
    while result.status == TOO_MUCH:
        remaining = [s for s in candidates if s.id not in excluded]
        if not remaining:
            break
        worst = min(remaining, key=lambda s: (s.net_votes, -(s.poi.dwell_minutes + s.detour_min)))
        excluded.add(worst.id)
        after = compute_budget(trip, excluded)
        suggestions.append({"stop": worst, "saved_min": result.planned_minutes - after.planned_minutes})
        result = after
    return suggestions, result
