# Module and endpoint reference


## 1. URL endpoints (`trips/urls.py`)

| URL | Name | View | Method | Access |
|---|---|---|---|---|
| `/` | `home` | `home` | GET | public |
| `/trips/new/` | `create` | `trip_create` | GET/POST | public |
| `/join/` | `join_code` | `join_code` | POST | public |
| `/join/<code>/` | `join` | `join` | GET/POST | public |
| `/rejoin/<token>/` | `rejoin` | `rejoin` | GET | public |
| `/p/<token>/` | `plan_public` | `plan_public` | GET | public |
| `/t/<code>/` | `detail` | `trip_detail` | GET | members |
| `/t/<code>/invite/toggle/` | `invite_toggle` | `invite_toggle` | POST | organiser only |
| `/t/<code>/delete/` | `delete` | `trip_delete` | POST | organiser only |
| `/t/<code>/interests/` | `interests` | `interests` | GET/POST | members |
| `/t/<code>/legs/` | `legs` | `legs` | GET | members |
| `/t/<code>/legs/split/` | `leg_split` | `leg_split` | POST | organiser only |
| `/t/<code>/legs/<leg_id>/mode/` | `leg_mode` | `leg_mode` | POST | organiser only |
| `/t/<code>/legs/<leg_id>/merge/` | `leg_merge` | `leg_merge` | POST | organiser only |
| `/t/<code>/stops/` | `suggestions` | `suggestions` | GET | members |
| `/t/<code>/stops/list/` | `stops_partial` | `stops_partial` | GET | members |
| `/t/<code>/stops/generate/` | `generate` | `generate` | POST | members |
| `/t/<code>/stops/add/` | `stop_add` | `stop_add` | POST | organiser only |
| `/t/<code>/stops/<stop_id>/vote/` | `vote` | `vote` | POST | members |
| `/t/<code>/stops/<stop_id>/remove/` | `stop_remove` | `stop_remove` | POST | organiser only |
| `/t/<code>/budget/` | `budget` | `budget` | GET | members |
| `/t/<code>/budget/partial/` | `budget_partial` | `budget_partial` | GET | members |
| `/t/<code>/plan/` | `plan` | `plan` | GET | members |

"Members" = anybody who joined the trip (session). "Organiser only" additionally requires the organiser flag.

## 2. Modules

### `config/settings.py`

Django settings for StopOver.

* `env(name, default='')` – –

### `pois/admin.py`

* **class `CategoryAdmin(admin.ModelAdmin)`** – –
* **class `POIAdmin(admin.ModelAdmin)`** – –

### `pois/apps.py`

* **class `PoisConfig(AppConfig)`** – –

### `pois/importer.py`

CSV import/export for categories and POIs.

* **class `ImportResult()`** – –
* `load_categories(path)` – –
* `load_pois(path, deactivate_missing=False, dry_run=False)` – Create/update POIs from a CSV file (matched by slug). All-or-nothing: any error aborts the import.
* `export_pois(path, delimiter=',')` – –

### `pois/management/commands/export_pois.py`

* **class `Command(BaseCommand)`** – –

### `pois/management/commands/load_pois.py`

* **class `Command(BaseCommand)`** – –

### `pois/models.py`

* **class `Category(models.Model)`** – Interest category (nature, food, ...). Maintained in data/categories.csv or the admin.
* **class `POI(models.Model)`** – A curated point of interest that can be suggested as a stop.

### `trips/access.py`

Guest access: members are identified by the Django session; no passwords.

* `get_trip_or_404(code)` – –
* `current_member(request, trip)` – –
* `remember_member(request, member)` – –
* `member_required(organizer_only=False)` – Decorator: loads request.trip / request.member or redirects to the join page.
* `client_ip(request)` – –
* `rate_limited(request, scope)` – Very small per-IP rate limiter (NFR-04) to make guessing invitation codes impractical.

### `trips/admin.py`

* **class `MemberInline(admin.TabularInline)`** – –
* **class `LegInline(admin.TabularInline)`** – –
* **class `TripAdmin(admin.ModelAdmin)`** – –

### `trips/apps.py`

* **class `TripsConfig(AppConfig)`** – –

### `trips/forms.py`

* **class `PlaceField(forms.CharField)`** – Text field that resolves to a `Place` (name + coordinates).
* **class `TripForm(forms.Form)`** – –
* **class `CodeForm(forms.Form)`** – –
* **class `JoinForm(forms.Form)`** – –
* **class `InterestForm(forms.Form)`** – –
* **class `ModeForm(forms.Form)`** – –
* **class `SplitLegForm(forms.Form)`** – –
* **class `ManualStopForm(forms.Form)`** – –

### `trips/management/commands/purge_expired_trips.py`

* **class `Command(BaseCommand)`** – –

### `trips/models.py`

* `make_code()` – Random, URL-safe code with 72 bits of entropy (requirement NFR-04: at least 64 bit).
* **class `Mode(models.TextChoices)`** – –
* **class `Trip(models.Model)`** – –
* **class `Member(models.Model)`** – –
* **class `Leg(models.Model)`** – –
* **class `Stop(models.Model)`** – A suggested (or manually added) stop on a leg that the group votes on.
* **class `Vote(models.Model)`** – –

### `trips/services/budget.py`

Time budget calculation (the core of the app).

* **class `Event()`** – –
* **class `Item()`** – –
* **class `DayPlan()`** – –
* **class `BudgetResult()`** – –
* `fmt_minutes(minutes)` – –
* `build_schedule(events, *, windows, start_dates, first_day_start, later_day_start, buffer, warn)` – Distribute events over days.
* `summarise(days, events, *, days_available, windows, buffer, warn, estimated=False)` – –
* `confirmed_stops(leg, exclude=())` – Stops whose net votes reach the threshold (default: more thumbs up than down), ordered along the leg.
* `build_events(trip, exclude=())` – –
* `compute_budget(trip, exclude=())` – –
* `suggest_shortening(trip, current)` – If the plan is too long, propose which confirmed stops to drop.

### `trips/services/geo.py`

Small geometry helpers (no external dependencies).

* `haversine_km(a, b)` – Great-circle distance between two (lat, lon) points in km.
* `point_to_segment(p, a, b)` – Distance (km) from point p to the segment a-b and the relative position t (0..1) of the closest point.

### `trips/services/geocoding.py`

Place name -> coordinates.

* **class `Place()`** – –
* **class `PlaceNotFound(Exception)`** – –
* `parse_latlon(text)` – –
* `geocode(query)` – –

### `trips/services/routing.py`

Routing adapter (port) with an OpenRouteService implementation and an offline estimate.

* **class `RouteResult()`** – –
* `estimate_route(mode, a, b)` – –
* `get_route(mode, a, b)` – –

### `trips/services/suggestions.py`

Interest matching: pick POIs from the curated database that fit the route and the group.

* `group_interest_ids(trip)` – Return {category_id: number_of_members_interested}.
* `detour_minutes(offset_km, mode)` – –
* `generate_suggestions(trip, per_leg=None)` – Create Stop rows for POIs that match the group's interests and lie near a leg.
* `recompute_leg_stops(leg)` – After a transport mode change: refresh position/offset/detour of the leg's stops.

### `trips/services/voting.py`

* `cast_vote(stop, member, value)` – Set, change or (when the same value is sent again) clear a member's vote. Returns the new value or 0.
* `annotate_stops(stops, member=None)` – Attach ups/downs/net/my_vote to each stop (expects votes to be prefetched).

### `trips/templatetags/trips_extras.py`

* `minutes(value)` – 90 -> '1 h 30 min'
* `clock(value)` – Minutes since midnight -> 'HH:MM'
* `pct(value)` – –
* `bar_width(value)` – Utilisation (0..1+) -> width 0..100 for progress bars.

### `trips/views.py`

* `is_htmx(request)` – –
* `home(request)` – –
* `trip_create(request)` – –
* `join_code(request)` – –
* `join(request, code)` – –
* `rejoin(request, token)` – Personal link: continue as the same member on another device.
* `trip_detail(request, code)` – –
* `invite_toggle(request, code)` – –
* `trip_delete(request, code)` – –
* `interests(request, code)` – –
* `legs(request, code)` – –
* `leg_mode(request, code, leg_id)` – –
* `leg_split(request, code)` – –
* `leg_merge(request, code, leg_id)` – –
* `stop_groups(trip, member)` – –
* `suggestions(request, code)` – –
* `stops_partial(request, code)` – –
* `generate(request, code)` – –
* `vote(request, code, stop_id)` – –
* `stop_add(request, code)` – –
* `stop_remove(request, code, stop_id)` – –
* `budget_context(trip)` – –
* `budget(request, code)` – –
* `budget_partial(request, code)` – –
* `plan(request, code)` – –
* `plan_public(request, token)` – Read-only plan for people without access to the trip (anyone with the link).

