# Git and GitHub workflow

The submission requires a **public GitHub repository** with **regular, meaningful commits**. The history should show how
the project really grew, so commit while you work, in small steps – do not create all commits at the end.

## 1. Create the repository (once)
1. On github.com: *New repository* → name e.g. `stopover-roadtrip-planner` → **Public** → do *not* add a README (the project has one).
2. In the project folder:
```bash
git init -b main
git add .gitignore README.md requirements.txt manage.py config/
git commit -m "chore: initial Django project skeleton"
git remote add origin https://github.com/<your-user>/stopover-roadtrip-planner.git
git push -u origin main
```
3. Never commit `.env`, `db.sqlite3`, `.venv/` – they are in `.gitignore`.

## 2. Folder structure of the repository
```
config/  pois/  trips/  templates/  static/  data/  tests/  tools/   <- the Django application ("backend" and "frontend" are one
                                                                      Django project: models/views = backend, templates + HTMX = frontend)
docs/    project-management/  requirements/  architecture/  implementation/   <- documentation
.github/workflows/tests.yml                                                    <- continuous integration
```

## 3. Branches, tickets, commits
* One Kanban ticket (GitHub *Issue*, board = GitHub *Projects*, columns see `docs/project-management/Project-Plan.md`) → one short-lived branch
  `feature/<ticket>-<topic>` (e.g. `feature/T-07-voting`) → pull request into `main` (review it yourself, tests must be green) → merge.
* Commit message style (*Conventional Commits*): `type: short description in the imperative`, types: `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
  Mention the ticket or requirement: `feat: confirmed stops count in the time budget (FR-09, T-09)`.
* Rhythm: at least a few commits per working day; commit when one thing works, not when the day ends.

## 4. Suggested commit sequence (follows the 8-week plan)
Use this as a checklist for *what* belongs together. The dates must be the real ones.

| Week | Commit (suggested message) | Files |
|---|---|---|
| 1 | `docs: project portfolio, methodology, requirements, glossary` | `docs/` |
| 1 | `chore: Django project skeleton, settings, requirements` | `config/`, `manage.py`, `requirements*.txt`, `.env.example` |
| 1 | `chore: CI workflow running the tests` | `.github/` |
| 1 | `feat: POI and category models with admin` | `pois/models.py`, `pois/admin.py`, migration |
| 1 | `feat: CSV import and export for POIs (load_pois)` | `pois/importer.py`, `pois/management/`, `data/`, `tests/test_pois_import.py` |
| 2 | `feat: trip, member and leg models` | `trips/models.py`, migration |
| 2 | `feat: create trip with place lookup (FR-01)` | `trips/forms.py`, `services/geocoding.py`, views, templates |
| 2 | `feat: invitation link, join without account, member limit (FR-02/03)` | `trips/access.py`, `join` views, tests |
| 2 | `feat: rate limit for joining (NFR-04)` | `access.rate_limited`, test |
| 3 | `feat: interests per member (FR-04)` | views, template |
| 3 | `feat: legs with transport mode, split and merge (FR-05/06)` | views, templates, tests |
| 4 | `feat: routing adapter with cache and offline fallback (NFR-06)` | `services/routing.py`, `services/geo.py`, tests |
| 4 | `feat: time budget calculation (FR-09/10)` | `services/budget.py`, `tests/test_budget.py` |
| 5 | `feat: interest matching and stop suggestions (FR-07)` | `services/suggestions.py`, tests |
| 6 | `feat: voting with confirmed-stop rule (FR-08)` | `services/voting.py`, views, tests |
| 6 | `feat: time budget page with warning` | templates, views |
| 7 | `feat: shortening suggestion (FR-11)` | `suggest_shortening`, tests |
| 7 | `feat: final plan and read-only share link (FR-12)` | views, `plan.html` |
| 7 | `feat: HTMX partial updates for voting and budget (FR-16)` | `_stop_card.html`, `_budget.html` |
| 8 | `test: end-to-end browser test with Playwright` | `tests/e2e/` |
| 8 | `docs: technical debt, code documentation, architecture diagrams` | `docs/`, `tools/` |
| 8 | `chore: submission packaging script` | `tools/make_submission.py` |

## 5. Before the hand-in
* `pytest` is green, `pytest -m e2e` is green, GitHub Actions is green.
* The repository is **public** (Settings → General → Danger zone → Change visibility) and the link is in the submission.
* `python tools/make_submission.py --name <Nachname-Vorname> --matr <Matrikelnummer> --course <Kurs>` builds the ZIP.
