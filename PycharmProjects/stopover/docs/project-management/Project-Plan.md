# Project plan and Kanban board

Solo project, method **Kanban**, 8 weeks, about 25 hours per week (about 200 hours). The Gantt chart (Figure 2) and the work packages WP1–WP8 are in the portfolio (`docs/portfolio/`, Section 1.5);
the ticket list is in `Kanban-Backlog.csv` (can be imported into a GitHub Project / issue list).

## 1. Weekly plan
| Week | Content | Milestone |
|---|---|---|
| 1 | Concept documents, repository, CI, project skeleton, POI model and CSV import | M1 concept + setup |
| 2 | Trip creation, invitation link/code, joining without account | M2 group can form |
| 3 | Interest selection, legs, transport modes | M3 route with legs |
| 4 | Routing adapter with fallback, core time calculation incl. unit tests | M4 timing per leg |
| 5 | POI database, matching and stop suggestions | M5 suggestions |
| 6 | Voting and time budget check with warning | M6 budget check |
| 7 | Final plan, shortening suggestion, HTMX partial updates | M7 feature complete |
| 8 | End-to-end test, usability test, bugfixing, documentation, buffer, hand-in | M8 MVP release |

Cut order if time runs short: HTMX partial updates → shortening rule → manual add/remove of stops → fewer POIs → smaller usability test.
Must requirements are never cut.

## 2. Kanban board
| Column | WIP limit | Meaning |
|---|---|---|
| Backlog | – | All tickets, ordered by MoSCoW priority |
| Ready | 5 | Refined, with acceptance criteria |
| In Progress | 2 | Being implemented |
| Testing / Review | 2 | Tests written, self-review of the pull request |
| Done | – | Definition of Done met |

**Definition of Done:** acceptance criteria fulfilled · tests green (CI) · pull request self-reviewed · documented · merged into `main`.
**Cadence:** weekly planning (refill *Ready*), weekly review + short retrospective. **Metrics:** cycle time, throughput per week.

## 3. Ticket overview
See `Kanban-Backlog.csv`. Tickets are named `T-nn`; commit messages and branches refer to them (see `docs/GIT_WORKFLOW.md`).
