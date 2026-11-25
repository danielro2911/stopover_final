# Code documentation – StopOver

Django 5 · PostgreSQL (SQLite for trying out) · Bootstrap 5 · HTMX · Python 3.12 – classical MVC (in Django terms: model – template – view).

## 1. Run it
See the top-level `README.md`. Short version:
```bash
python -m venv .venv && .venv\Scripts\activate        # Mac/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate && python manage.py load_pois && python manage.py runserver
pytest                      # unit + integration + flow tests
pytest -m e2e               # browser test (pip install -r requirements-e2e.txt && playwright install chromium)
```

## 2. Architecture in one picture
```
Browser (Bootstrap pages, HTMX partials)
   │ HTTP
Django views + forms ──► access control (session, invitation code)
   │
Service layer (plain Python, no HTTP):  suggestions · voting · budget · routing · geocoding · geo
   │                                       │
Django ORM models ──► PostgreSQL         external: OpenRouteService, Nominatim (both optional, with fallback)
```
Diagrams: `docs/architecture/diagrams/` (context, use case, component, data model, sequence of the time budget check).

| Layer | Package / file | Responsibility |
|---|---|---|
| Presentation | `templates/`, `trips/templates/trips/` | Pages and HTML partials (`_stop_card.html`, `_budget.html`, ...) |
| Controller | `trips/views.py`, `trips/forms.py`, `trips/urls.py` | Request handling, validation, permissions |
| Access | `trips/access.py` | Guest identity via session, `@member_required`, rate limit |
| Domain services | `trips/services/*.py` | All business rules; unit tested |
| Data | `trips/models.py`, `pois/models.py` | Trip, Member, Leg, Stop, Vote, POI, Category |
| Data import | `pois/importer.py` | CSV import/export for the curated POI database |

## 3. Data model (summary)
* **Category** (slug, name, icon) ←m:n→ **POI** (slug, name, lat/lon, dwell_minutes, description, active)
* **Trip** (code, plan_token, start/destination, start_datetime, days, daily_hours, expires_at)
  * **Member** (display_name, token, is_organizer) ←m:n→ Category (interests)
  * **Leg** (order, from/to, mode car|bike|hike)
    * **Stop** (poi, position along the leg, offset_km, detour_min, match_score) – unique per leg and POI
      * **Vote** (member, value +1/−1) – unique per stop and member

## 4. Key algorithms
**Interest matching** (`services/suggestions.py`): for each active POI with a category the group is interested in, find the closest leg
(point-to-segment distance on a local flat projection). The POI is a candidate if it lies within the corridor of that leg's transport mode
(car 25 km, bike 8 km, hiking 3 km). Score = share of members whose interests match + 0.2 × closeness. The top 6 per leg become stops.

**Voting** (`services/voting.py`): one vote per member and stop; sending the same value again removes the vote. A stop is *confirmed* when
👍 − 👎 ≥ 1.

**Time budget** (`services/budget.py`): route = start → confirmed stops (ordered along the leg) → end for every leg. Travel time per
section from the routing adapter, plus a 15-minute break per 2 h of continuous car/bike travel. Visits use the POI's dwell time.
`build_schedule` (a pure function) places the events into days: every day has `daily_hours` of active time, 10 % of which is kept
free as buffer; travel may continue on the next day, a visit may not be split. Utilisation = planned × 1.10 / available time;
≤ 90 % *fits*, ≤ 100 % *tight*, otherwise *too much*. If too much, `suggest_shortening` drops the stop with the fewest net votes
(ties: dwell time + detour) until the plan fits.

**Routing** (`services/routing.py`): `get_route(mode, a, b)` → cached OpenRouteService result, or an estimate from straight-line distance
(`CIRCUITY` factor, `SPEED_KMH`) flagged as *estimated*; the UI then shows a notice.

## 5. Configuration
All planning assumptions are in `config/settings.py` → `STOPOVER` (speeds, corridors, buffer, break rules, limits, file locations).
Environment variables (`.env`): `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `POSTGRES_*`, `ORS_API_KEY`, `ONLINE_GEOCODING`.

## 6. Management commands
| Command | Purpose |
|---|---|
| `load_pois [--dry-run] [--deactivate-missing]` | Import `data/categories.csv` and `data/pois.csv` (all-or-nothing, line-numbered errors) |
| `export_pois [--semicolon]` | Write the POIs from the database back to CSV |
| `purge_expired_trips` | Delete expired trips (run daily) |

## 7. Tests
| Level | Where | What |
|---|---|---|
| Unit | `tests/test_geo_routing.py`, `tests/test_budget.py` | Geometry, estimates, geocoding, scheduling rules, thresholds, shortening |
| Integration | `tests/test_pois_import.py`, `tests/test_flow.py` | CSV import, joining, permissions, voting, suggestions, HTMX partials |
| Flow | `tests/test_flow.py::test_full_user_flow_with_shipped_poi_data` | Whole user flow with the shipped POI data |
| End-to-end | `tests/e2e/test_browser_flow.py` | Two browsers: create, join, interests, suggestions, vote without reload, budget update, plan |

Results and coverage: `Test-Report.txt`. Test data: fixtures in `tests/conftest.py` (small POI set with near/far/inactive entries) and the
shipped `data/pois.csv`.

## 8. Reference
* `Module-Reference.md` – generated list of URLs, modules, classes and functions (`python tools/gen_code_docs.py`)
* `../TECHNICAL_DEBT.md` – open points and non-functional status
* `../GIT_WORKFLOW.md` – repository and commit plan
