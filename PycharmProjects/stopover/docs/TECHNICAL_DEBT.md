# Technical debt and open points

Status: end of the 8-week MVP. This list records everything that is **deliberately not done**, **not measured yet** or
**simplified**, so that it is a conscious decision and not a surprise. Priority: H = should be done next, M = useful, L = nice to have.
Effort is a rough estimate for one developer.

## A. Non-functional requirements – status

| Requirement | Status | Evidence / remark |
|---|---|---|
| NFR-01 time budget < 2 s for 10 stops | **Not measured** | Calculation is pure Python plus cached routing; see TD-02 |
| NFR-02 page load < 3 s | **Not measured** | Bootstrap + HTMX only, no build step; see TD-02 |
| NFR-03 usability, responsive | **Partly** | Bootstrap grid; checked in one desktop browser only, no usability test with real users yet (TD-05) |
| NFR-04 security (codes, rate limiting) | **Done, with limits** | 72-bit random codes, per-IP rate limit on joining, CSRF, session cookies; limit is per process (TD-01) |
| NFR-05 data protection | **Done** | No real names required, trips expire after 90 days (`purge_expired_trips`), organiser can delete a trip |
| NFR-06 routing fallback | **Done** | Estimate with visible notice; live OpenRouteService call not tested (TD-03) |
| NFR-07 maintainability | **Done** | Service layer, adapter for routing/geocoding, 89 % test coverage (time calculation 99 %) |
| NFR-08 browser compatibility | **Partly** | Browser test runs in Chromium only (TD-05) |
| NFR-09 accessibility | **Not audited** | Labels and `aria-label` on vote buttons only (TD-04) |

## B. Technical debt list

| ID | Topic | Description | Related | Impact | Proposed action | Effort | Prio |
|---|---|---|---|---|---|---|---|
| TD-01 | Shared cache | Rate limit and route cache use `LocMemCache`, i.e. they are per gunicorn worker. Limits are weaker with several workers. | NFR-04 | Medium | Switch `CACHES` to Redis or the Django database cache | 2 h | M |
| TD-02 | Performance unmeasured | No load test. The budget box recomputes the whole plan on every poll (every 15 s per open page). | NFR-01/02 | Medium | Locust/k6 test; cache the budget result per trip keyed by last vote/leg change; `ETag` on partials | 6 h | M |
| TD-03 | External services untested live | OpenRouteService and Nominatim are only tested via the fallback path and mocks. | NFR-06 | Medium | Contract tests with recorded responses (e.g. `responses`/`vcr`), manual run with a real key | 4 h | H |
| TD-04 | Accessibility | No audit (contrast, keyboard use, screen reader). | NFR-09 | Low–Medium | Run axe/Lighthouse, fix findings | 4 h | M |
| TD-05 | Cross-browser / mobile | Browser test only in Chromium; no real phone test. | NFR-03/08 | Medium | Add Firefox and WebKit to the Playwright matrix; test on a phone; small user test with 3–5 people | 4 h | H |
| TD-06 | Map view | Not implemented (FR-14, Won't in MVP). Stops only link to OpenStreetMap. | FR-14 | Medium | Leaflet or MapLibre on the stops and plan pages | 8–12 h | M |
| TD-07 | PDF export | Not implemented (FR-15, Won't in MVP). Workaround: browser print of the plan page. | FR-15 | Low | WeasyPrint or print stylesheet | 4 h | L |
| TD-08 | Polling instead of push | Updates arrive after ≤ 10–15 s. | FR-16 | Low | Server-Sent Events or Django Channels | 8 h | L |
| TD-09 | Single language | UI is English only, strings are hard-coded in templates. | – | Low | Django i18n (`{% translate %}`), add German | 6 h | L |
| TD-10 | Guest identity | Identity lives in the session cookie; clearing cookies needs the personal link. The organiser cannot remove or rename members or hand over the trip. | FR-03 | Low | Member management page, organiser transfer | 4 h | L |
| TD-11 | Time model simplifications | No overnight stays, lunch breaks, opening hours, traffic; later days always start at 09:00; detour is estimated from straight-line distance. | FR-09 | Medium | Opening hours column in POI data, configurable day start per trip, real detour routing for the top stops | 8–12 h | M |
| TD-12 | POI data quality | 59 hand-entered sample POIs, coordinates approximate, one pilot region, no review process. | O4 | Medium | Verify coordinates (OpenStreetMap), add a `source`/`checked` column, grow the data set | 4 h + data work | H |
| TD-13 | Production hardening | `DEBUG` defaults to on, default secret key for development, no `SECURE_*`/HSTS/secure-cookie settings, no logging configuration. | NFR-04 | High before deployment | Production settings module, `check --deploy`, logging, error pages | 3 h | H |
| TD-14 | Docker not verified | `Dockerfile` and `docker-compose.yml` were written but not run. | – | Low | Build and run once, add a health check | 2 h | M |
| TD-15 | Dependency pinning | `requirements.txt` uses version ranges, no lock file. | NFR-07 | Low | `pip-compile` or `uv lock` | 1 h | M |
| TD-16 | Test coverage gaps | Views 81 %, geocoding 69 % (online part), CSV importer 86 %. | NFR-07 | Low | Tests for error branches (leg merge/split edge cases, importer errors, Nominatim mock) | 4 h | M |
| TD-17 | CI not yet run | `.github/workflows/tests.yml` exists but has not run on GitHub. | – | Low | Push, check the Actions tab, fix | 1 h | H |
| TD-18 | CDN assets (single-file setup only) | The `setup_stopover.py` variant loads Bootstrap/HTMX from a CDN; the repository version ships them in `static/vendor`. | – | Low | Use the vendored files everywhere, or add SRI hashes | 1 h | L |
| TD-19 | Ticket script untested against GitHub | `tools/create_github_tickets.py` was only tested against a local mock of the GitHub API. | – | Low | First run with `--dry-run`, then with a real token on the repository | 1 h | M |

## C. Decisions that look like debt but are intentional
* No REST API / SPA: server-rendered Django templates with HTMX were chosen to fit the 8-week, single-developer scope.
* SQLite fallback in settings: only for trying the project out; PostgreSQL is the target database.
* Only confirmed stops (👍 > 👎) count in the budget: this is the agreed rule, see requirement FR-09.
