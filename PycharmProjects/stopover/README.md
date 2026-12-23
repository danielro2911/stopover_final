# StopOver | Interest-Based Road Trip Planner for Groups

**University Software Engineering Project | Phase 3 Finalization**  
**Author:** Daniel Rohde  
**Stack:** Django 5, Python 3.12, PostgreSQL 16, Bootstrap 5, HTMX, Docker Compose, pytest, Playwright

StopOver lets groups of 2–6 plan multi-day trips without user accounts. Members join through an invitation, select interests, vote on points of interest (POIs), and review a time-budgeted itinerary with travel, visits, breaks and a 10% reserve.

## 1. Quick verification for the examiner

**Live application:** https://stopover-final.onrender.com  
**Source:** this GitHub repository, branch `main` (record the submitted commit SHA below).  
**No login is needed** to create a trip or join as a guest. The Django admin is not required for the normal evaluation.

### Recommended manual walkthrough (10–15 minutes)

1. Open the live application and choose **Create a trip**.
2. Enter a title, organiser name, start (e.g. `Willich`), destination (e.g. `Trier`), start date/time and trip duration; submit.
3. On **Overview**, copy the invitation link or code. Open it in a second browser/private window and join under a different name without registration.
4. In both sessions, select different categories on **Interests**, then save.
5. In **Legs & transport**, inspect or change the transport mode (car, bike, hiking). Organiser-only changes should not be available to a guest.
6. In **Stops & voting**, select **Suggest stops for our interests**. Vote for a stop from both sessions. A confirmed stop should affect the time budget.
7. Open **Time budget** and review travel time, visit duration, breaks, the 10% buffer and FITS/TIGHT/TOO MUCH status.
8. Open **Final plan** to inspect the chronological day plan and the public read-only share link.
9. Reopen the trip link and confirm the trip and interests persist.

The live Render instance may need time to wake up after inactivity. Create disposable test trips and avoid entering personal or confidential data.

## 2. Prerequisites for local reproduction

- Git
- Docker Engine / Docker Desktop with `docker compose` available
- Alternatively: Python 3.12 and PostgreSQL 16 for a non-container setup
- Internet access for initial image/package downloads
- Optional: OpenRouteService (ORS) API key for live routing

**Never use the production Neon credentials locally.** Docker Compose uses its own PostgreSQL container and persistent volume.

## 3. Preferred installation: Docker Compose

Clone the submitted repository:

```bash
git clone <REPOSITORY-HTTPS-URL>
cd <REPOSITORY-DIRECTORY>
```

Create a local environment file:

```bash
cp .env.example .env
```

On Windows PowerShell, use `Copy-Item .env.example .env` instead. Edit `.env` and replace the example `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD` with **non-production test values**. Do not commit `.env`.

Expected local variables (see the committed `.env.example` for the exact template):

```dotenv
DJANGO_SECRET_KEY=<UNIQUE-LOCAL-SECRET>
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=http://localhost:8000
POSTGRES_DB=stopover
POSTGRES_USER=stopover
POSTGRES_PASSWORD=<UNIQUE-LOCAL-PASSWORD>
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_SSLMODE=disable
ORS_API_KEY=
ONLINE_GEOCODING=1
```

The Compose file must pass the local database host `db` to the web container. Do **not** add a production `DATABASE_URL` to the local test environment. In the supplied `settings.py`, PostgreSQL is selected when `POSTGRES_DB` is set; otherwise Django falls back to SQLite.

Start the stack:

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
```

Expected: the `db` service is healthy and the `web` service is running. The Dockerfile performs migrations and loads the sample POIs before starting Gunicorn.

**Application:** http://localhost:8000  
**Admin:** http://localhost:8000/admin (only if an admin account is created)

Inspect logs and check migrations:

```bash
docker compose logs --tail=100 web
docker compose exec web python manage.py migrate --check
```

Check the imported POIs:

```bash
docker compose exec web python manage.py shell -c "from pois.models import POI; from pois.models import Category; print('POIs:', POI.objects.count()); print('Active:', POI.objects.filter(active=True).count()); print('Categories:', Category.objects.count())"
```

Expected from the shipped CSV: **60 POIs, 60 active, 4 categories**. If the `Category` model is not exported from `pois.models` in the submitted version, inspect the model definition and adjust only that import.

### Persistence test

1. Create a test trip and save an interest selection at http://localhost:8000.
2. Record its trip link.
3. Restart the services (without removing volumes):

   ```bash
   docker compose restart
   docker compose ps
   ```

4. Reopen the link and verify that trip details and interests remain saved.

To stop the containers while retaining data:

```bash
docker compose down
```

**Warning:** `docker compose down -v` deletes the local database volume. Do not use it during the persistence test.

## 4. Alternative: Python and local PostgreSQL (Windows PowerShell)

```powershell
git clone <REPOSITORY-HTTPS-URL>
cd <REPOSITORY-DIRECTORY>
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env
docker compose up -d db
```

For this **host-based Django process**, set `POSTGRES_HOST=localhost` in `.env`, keep `POSTGRES_PORT=5432`, and use the same local database password as Compose. If the submitted Compose configuration does not publish PostgreSQL port 5432 to the host, add a temporary local-only port mapping or use the full Compose workflow in Section 3 instead.

```powershell
python manage.py migrate
python manage.py load_pois
python manage.py runserver
```

Open http://127.0.0.1:8000. For a quick SQLite-only trial, omit `POSTGRES_DB` from the local environment; this does **not** test PostgreSQL deployment.

## 5. Automated verification

Install development dependencies if running Python directly:

```bash
pip install -r requirements-dev.txt
```

Run unit and integration tests:

```bash
pytest -v
pytest --cov=trips --cov=pois --cov-report=term-missing
```

Install E2E dependencies and all three Playwright browser engines:

```bash
pip install -r requirements-e2e.txt
playwright install chromium firefox webkit
pytest -m e2e -v
```

If Linux reports missing browser system libraries, install the Playwright OS dependencies for the selected engines in the test environment. Check the final test markers/configuration in `pytest.ini` before interpreting deselected or skipped tests. Do not treat an E2E skip as a pass.

**Recorded test results** (see Final Test Report):

| Area | Recorded result |
|---|---|
| Unit/integration pytest | 47 passed, 0 failed (separate run; one E2E case skipped/deselected) |
| Browser E2E | Chromium, Firefox and WebKit passed (author-reported separate runs) |
| Overall statement coverage | 88% |
| Time-budget module coverage | 99% |
| Three reference routes | RT-01 5.68%, RT-02 7.92%, RT-03 4.41% deviation; each <= 10% |
| Three-person acceptance | P1/P2/P3: all three core tasks passed without assistance |
| Invitation joining | 34 s / 54 s / 22 s, each below 60 s |
| Lighthouse mobile | LCP 1.1 s (limit 3.0 s), Performance 100/100 |
| axe + keyboard | 0 issues on 8 checked pages after fixes; 7/7 keyboard checks passed |
| Responsive design | 320 px viewport usable |
| POI dataset | 60 active POIs, 4 categories; OSM sample 5/5 |
| Render / Neon | Deployment, persistence, static assets and logs reported successful |
| Docker Compose | DC-01 to DC-05 reported successful in GitHub Codespaces |

These are **recorded test outcomes**, not a promise that every environment will reproduce the same numbers. The examiner should run the commands and record any deviations. The report distinguishes direct artifacts from author-reported results.

## 6. Reference-route verification

Create routes with the same ordered waypoints and transport mode in StopOver and Google Maps. Add identical visit durations, breaks and a 10% buffer to both sides before calculating:

`deviation (%) = abs(StopOver total - reference total) / reference total * 100`

| ID | Route | Mode | StopOver incl. buffer | Reference incl. buffer | Deviation |
|---|---|---|---:|---:|---:|
| RT-01 | Willich → Schloss Benrath → Kaiserthermen Trier → Trier | Car | 328.9 min | 348.7 min | 5.68% |
| RT-02 | Aachen → Cologne Cathedral → KoelnTriangle → Cologne | Bicycle | 449.9 min | 416.9 min | 7.92% |
| RT-03 | Düsseldorf → Schloss Benrath → Benrath | Hiking | 238.7 min | 249.7 min | 4.41% |

Google Maps routing times may vary. The documented comparison used live routing, identical stops and matching break/visit assumptions. See the report and route screenshots for the original measurement.

## 7. POI import and maintenance

POI source: `data/pois.csv`. Category source: `data/categories.csv`.

```bash
python manage.py load_pois --dry-run
python manage.py load_pois
python manage.py load_pois --deactivate-missing
```

Run the last command **only when you intend to deactivate database POIs absent from the CSV**. Do not run it against a production database during assessment.

The supplied CSV was checked for unique slugs, coordinate ranges (latitude -90..90, longitude -180..180), visit durations (5..600 min) and four category labels: `history`, `photo`, `nature`, `food`.

## 8. Routing and external services

The local setup works without an ORS key using estimated travel times. For live route calculations, obtain an API key from https://openrouteservice.org/ and set `ORS_API_KEY` in your private `.env` (or deployment secrets). Never commit API keys. When the routing service fails, StopOver falls back to estimates; the visible fallback notice is a separate manual test to verify.

Online geocoding can be controlled by `ONLINE_GEOCODING=1` or `0`. External API behavior and response times may vary.

## 9. Production deployment (reference only)

The submitted production system uses Render for Django and Neon for PostgreSQL. Render secrets are configured in its dashboard, not committed to the repository. The Django settings read `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` and `POSTGRES_SSLMODE` for PostgreSQL. A standalone `DATABASE_URL` is **not parsed** by the supplied `settings.py`.

Production requires `DJANGO_DEBUG=0`, a unique `DJANGO_SECRET_KEY`, correct `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, and Neon TLS settings (typically `POSTGRES_SSLMODE=require`). The examiner does **not** need Render or Neon account access for local verification.

The application uses WhiteNoise for static files. For deployment, run migrations, load POIs and collect static assets as defined in the Dockerfile/start command. Never use the sample credentials in production.

## 10. Evidence and documentation

Keep the following in the final submission folder (use actual filenames and paths):

```text
submission/
  README.md
  Final_Test_Report.docx
  docs/
    test_evidence/
      automated/             # pytest / coverage / Playwright output
      reference_routes/       # RT-01..RT-03 StopOver + Google Maps screenshots
      usability/              # P1..P3 anonymised protocols
      performance/            # Lighthouse HTML report + 320px screenshot
      accessibility/          # axe retest screenshots + keyboard checklist
      poi/                    # CSV validation + OpenStreetMap sample
      deployment/             # Render / Neon evidence
      docker/                 # compose ps, migrations, POI count, restart evidence
```

Recommended file: `NFR-02_Lighthouse_Mobile_2026-12-23.html` in `docs/test_evidence/performance/`. Include only evidence actually collected. Redact API keys, database passwords, session tokens, invitation/rejoin links and personal data.

The **Final Test Report** records results, limitations and remaining checks. In particular, manual stop add/remove and organiser deletion, live geocoding, deployed fallback notice, and exact Render security-variable values were not all independently verified in the documented testing.

## 11. Project structure

```text
config/             Django settings and URL configuration
pois/               POI and category management
trips/              Trip planning, voting and time budgeting
trips/services/     Routing, suggestions and business logic
templates/          HTML templates
static/             Static assets
data/               Seed data, categories and POIs
tests/              Unit, integration and E2E tests
docs/               Technical and project documentation
```

## 12. Submission control

- **Repository URL:** `(https://github.com/danielro2911/stopover_final)`
- **Submission branch:** `main`
- **Final commit SHA:** `<INSERT FINAL SHA AFTER ACCESSIBILITY AND DOCKER CHANGES>`
- **Reference-route test date:** 22 December 2026
- **Lighthouse, axe, POI and deployment test date:** 23 December 2026
- **Acceptance test date:** `23.12.2026`

To obtain the final SHA in GitHub Codespaces: `git rev-parse HEAD`. Ensure the submission archive and report correspond to this exact revision. The older recorded SHA `3bca729d866a8e53bcbe98225758d58d447efd44` predates later changes and should not be presented as the final release SHA.

## Author and license

**Daniel Rohde**  
Developed for an academic software engineering project. Intended for academic and educational evaluation.
