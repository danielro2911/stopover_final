#!/usr/bin/env python3
"""Create the Kanban tickets of the project in a GitHub repository.

What it creates (nothing is deleted, existing items are skipped, so it is safe to run twice):
  * labels      must / should / could / wont and WP1 ... WP8
  * milestones  M1 ... M8 with a due date (end of each project week)
  * issues      one per row of docs/project-management/Kanban-Backlog.csv (T-01 ... T-21), with work package,
                priority, milestone, user story, acceptance criteria and a Definition-of-Done checklist

Setup (once):
  1. Create a personal access token:  GitHub -> Settings -> Developer settings -> Personal access tokens ->
     Fine-grained tokens -> "Only select repositories" (your repository) -> permission "Issues: Read and write".
  2. Put it into an environment variable (never into a file that is committed):
         PowerShell:   $env:GITHUB_TOKEN = "github_pat_..."
         macOS/Linux:  export GITHUB_TOKEN="github_pat_..."

Easiest way (e.g. PyCharm "Run" button): start the script without parameters. It asks for the repository, the
start date and the token, shows a dry run first and only creates the tickets after you confirm.
In PyCharm you can also store the token in the run configuration (Run -> Edit Configurations -> Environment
variables: GITHUB_TOKEN=...); then the script does not ask for it. Do not commit the folder .idea.

With parameters (terminal, from the project folder, with the project's Python):
    python tools/create_github_tickets.py --repo YOUR-NAME/stopover-roadtrip-planner --start 2026-11-02 --dry-run
    python tools/create_github_tickets.py --repo YOUR-NAME/stopover-roadtrip-planner --start 2026-11-02

Options:
    --start YYYY-MM-DD   Monday of project week 1 (milestone due dates = Sunday of each week)
    --dry-run            only print what would be created
    --close-done         close the issues whose status in the CSV is "Done" (use only for work you have verified)
    --csv PATH           other backlog file
    --api-url URL        other API address (used for testing)
"""
import argparse
import csv
import datetime as dt
import getpass
import os
import sys
import time
from pathlib import Path

try:
    import requests
except ImportError:
    sys.exit('The package "requests" is missing. Install it in the PyCharm terminal with:  pip install requests')

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "docs" / "project-management" / "Kanban-Backlog.csv"

BACKLOG = [  # id, title, requirement, MoSCoW, planned week, status
    ('T-01', 'Repository skeleton settings CI', '-', 'Must', '1', 'Done'),
    ('T-02', 'POI and category models with admin', 'O4', 'Must', '1', 'Done'),
    ('T-03', 'CSV import and export for POIs', 'O4', 'Must', '1', 'Done'),
    ('T-04', 'Create trip with place lookup', 'FR-01', 'Must', '2', 'Done'),
    ('T-05', 'Invitation link and joining without account', 'FR-02 FR-03', 'Must', '2', 'Done'),
    ('T-06', 'Rate limit for joining', 'NFR-04', 'Must', '2', 'Done'),
    ('T-07', 'Interest selection', 'FR-04', 'Must', '3', 'Done'),
    ('T-08', 'Legs and transport mode per leg', 'FR-05 FR-06', 'Must', '3', 'Done'),
    ('T-09', 'Routing adapter with cache and fallback', 'NFR-06', 'Should', '4', 'Done'),
    ('T-10', 'Time budget calculation', 'FR-09 FR-10', 'Must', '4', 'Done'),
    ('T-11', 'Interest matching and stop suggestions', 'FR-07', 'Must', '5', 'Done'),
    ('T-12', 'Voting', 'FR-08', 'Must', '6', 'Done'),
    ('T-13', 'Time budget page with warning', 'FR-09 FR-10', 'Must', '6', 'Done'),
    ('T-14', 'Final plan and read-only share link', 'FR-12', 'Must', '7', 'Done'),
    ('T-15', 'Shortening suggestion', 'FR-11', 'Should', '7', 'Done'),
    ('T-16', 'HTMX partial updates', 'FR-16', 'Should', '7', 'Done'),
    ('T-17', 'Manual add and remove of stops', 'FR-13', 'Could', '7', 'Done'),
    ('T-18', 'End-to-end browser test', 'Test concept', 'Should', '8', 'Done'),
    ('T-19', 'Technical debt list and code documentation', '-', 'Must', '8', 'Done'),
    ('T-20', 'Map view', 'FR-14', "Won't (MVP)", '-', 'Backlog'),
    ('T-21', 'PDF export', 'FR-15', "Won't (MVP)", '-', 'Backlog'),
]

MILESTONES = {1: "concept + setup", 2: "group can form", 3: "route with legs", 4: "timing per leg",
              5: "suggestions", 6: "budget check", 7: "feature completion", 8: "MVP release and final submission"}
PRIORITY_LABELS = {"must": ("D73A4A", "MoSCoW: Must"), "should": ("FBCA04", "MoSCoW: Should"),
                   "could": ("0E8A16", "MoSCoW: Could"), "wont": ("6A737D", "MoSCoW: Won't (not in this version)")}

# user stories and acceptance criteria of the requirements
REQ = {
    "FR-01": ("As organiser, I want to create a trip with start, destination, start time and time window",
              "Required fields are validated; places are chosen by name or coordinates; time window of 1-14 days with 4-14 active hours per day; trip is saved"),
    "FR-02": ("As organiser, I want to generate and share an invitation via link/code",
              "Code is unique and not guessable (>= 64 bit); link can be copied; invitation can be closed and reopened"),
    "FR-03": ("As co-traveller, I want to join without account creation",
              "Join with a display name and a code or link in two steps; maximum 6 members; re-access in the same browser via session and on another device via a personal link; invalid, closed or expired codes are rejected with a message"),
    "FR-04": ("As member, I want to choose interests from a fixed list",
              "Categories: nature, food, history, photo spots; multiple selection; changeable at any time"),
    "FR-05": ("As organiser, I want to split the route into legs",
              "At least one leg; a leg can be split at a waypoint and merged with the next leg; start and end per leg"),
    "FR-06": ("As organiser, I want to choose a transport mode per leg",
              "Car, bike or hiking per leg; duration depends on the mode; changing the mode recalculates the times and the search corridor"),
    "FR-07": ("As a group, we want suitable stop suggestions",
              "POIs from the curated database within a corridor around the leg (car 25 km, bike 8 km, hiking 3 km); only active POIs that match an interest of at least one member; ranked by the share of members whose interests match; at most 6 per leg; each shows category, dwell time and detour"),
    "FR-08": ("As member, I want to rate stops",
              "One vote (thumbs up/down) per person and stop; sending the same vote again withdraws it; a stop is confirmed when thumbs up minus thumbs down >= 1"),
    "FR-09": ("As a group, we want to know whether all confirmed stops fit into the time window",
              "Planned time = travel + breaks (15 min per 2 h of car/bike travel) + dwell time; 10 % buffer is kept free every day; day 1 starts at the trip start time, later days at 09:00; travel may continue on the next day, visits are not split"),
    "FR-10": ("As a group, we want a warning if the plan is too tight",
              "Utilisation <= 90 % = fits, <= 100 % = tight (warning), above = too much; overrun clearly marked"),
    "FR-11": ("As a group, we want shortening suggestions",
              "If the plan is too long, the stop with the fewest net votes (ties: longest dwell time + detour) is proposed for removal, repeated until the plan fits; the effect is shown on the time budget page"),
    "FR-12": ("As a group, we want a final, fully timed plan",
              "Day-by-day list with arrival/departure times, duration and transport mode; read-only share link; browser print as PDF workaround"),
    "FR-13": ("As organiser, I want to add or remove stops manually",
              "Add a POI from the database to a leg; removal triggers a recalculation"),
    "FR-14": ("As a group, we want to see the route on a map", "Map with route and stops (not in this version)"),
    "FR-15": ("As a group, we want to export the plan as PDF", "PDF contains the day plan (not in this version; browser print is the workaround)"),
    "FR-16": ("As member, I want votes and the time budget to update without reloading the page",
              "Voting and budget box update via HTMX partials; scroll position is preserved; votes of other members appear within 10-15 s (polling); without JavaScript the same forms work with normal page reloads"),
    "FR-17": ("As curator, I want to maintain the POI database in a CSV file or in the admin interface",
              "CSV import validates all rows and reports errors with line numbers (all-or-nothing); semicolon files and decimal commas are accepted; POIs can be deactivated; export back to CSV"),
    "FR-18": ("As organiser, I want to delete my trip, and expired trips shall disappear automatically",
              "Deletion after confirmation removes members, legs, stops and votes; trips are deleted automatically 90 days after creation by a scheduled command"),
    "NFR-04": ("Security: invitation codes shall not be guessable",
               "At least 64 bit of randomness; more than 10 attempts in 10 minutes from one IP address are blocked"),
    "NFR-06": ("Reliability: the planner shall work when the routing service is down",
               "If the routing service is unavailable, the time budget is still calculated and marked as an estimate; no error page"),
}
DOD = ["Acceptance criteria fulfilled", "Automated tests green in CI", "Pull request self-reviewed",
       "Documentation updated (README / docs)", "Merged into `main`"]


def week_dates(start, week):
    first = start + dt.timedelta(days=7 * (week - 1))
    return first, first + dt.timedelta(days=6)


def read_backlog(path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def issue_body(row, wp, milestone_title):
    reqs = [r for r in row["requirement"].replace(",", " ").split() if r in REQ]
    lines = [f"**Ticket:** {row['id']}  |  **Priority:** {row['moscow']}  |  **Requirement:** {row['requirement']}"]
    if wp:
        lines.append(f"**Work package:** {wp} (planned week {row['planned_week']})  |  **Milestone:** {milestone_title}")
    for r in reqs:
        story, criteria = REQ[r]
        lines += ["", f"### {r}", f"_{story}_", "", "**Acceptance criteria**"]
        lines += [f"- {c.strip()}" for c in criteria.split(";") if c.strip()]
    lines += ["", "### Definition of Done"] + [f"- [ ] {d}" for d in DOD]
    lines += ["", "_Created by `tools/create_github_tickets.py`; see `docs/project-management/Project-Plan.md`._"]
    return "\n".join(lines)


class Api:
    def __init__(self, base, repo, token, dry):
        self.base, self.repo, self.dry = base.rstrip("/"), repo, dry
        self.s = requests.Session()
        self.s.headers.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
        if token:
            self.s.headers["Authorization"] = f"Bearer {token}"

    def url(self, path):
        return f"{self.base}/repos/{self.repo}/{path}"

    def list(self, path, **params):
        items, page = [], 1
        while True:
            r = self.s.get(self.url(path), params={"per_page": 100, "page": page, **params}, timeout=30)
            self.check(r)
            batch = r.json()
            items += batch
            if len(batch) < 100:
                return items
            page += 1

    def post(self, path, payload):
        r = self.s.post(self.url(path), json=payload, timeout=30)
        self.check(r)
        return r.json()

    def patch(self, path, payload):
        r = self.s.patch(self.url(path), json=payload, timeout=30)
        self.check(r)
        return r.json()

    @staticmethod
    def check(r):
        if r.status_code == 401:
            sys.exit("GitHub says: not authorised (401). Check GITHUB_TOKEN.")
        if r.status_code == 403:
            sys.exit(f"GitHub says: forbidden (403): {r.text[:200]}\nDoes the token have the permission 'Issues: Read and write' for this repository?")
        if r.status_code == 404:
            sys.exit("GitHub says: not found (404). Check the repository name (OWNER/NAME) and that the token may access it.")
        r.raise_for_status()


def ask(prompt, default=None):
    text = input(f"{prompt}" + (f" [{default}]" if default else "") + ": ").strip()
    return text or default


def read_rows(csv_path):
    candidates = [Path(csv_path)] if csv_path else [DEFAULT_CSV, Path(__file__).resolve().parent / "Kanban-Backlog.csv"]
    for c in candidates:
        if c.exists():
            return read_backlog(c)
    keys = ["id", "title", "requirement", "moscow", "planned_week", "status"]
    return [dict(zip(keys, row)) for row in BACKLOG]


def execute(a, rows, token, dry):
    try:
        start = dt.date.fromisoformat(a.start)
    except ValueError:
        sys.exit("The start date must look like 2026-11-02")
    if start.weekday() != 0:
        print(f"Note: {a.start} is not a Monday; weeks are counted from this day anyway.")
    api = Api(a.api_url, a.repo, token, dry)
    say = (lambda t: print("[dry run] " + t)) if dry else print

    wanted = dict(PRIORITY_LABELS)
    wanted.update({f"WP{n}": ("1D76DB", f"Work package {n}") for n in MILESTONES})
    existing = set() if dry else {x["name"].lower() for x in api.list("labels")}
    for name, (color, desc) in wanted.items():
        if name.lower() in existing:
            say(f"label {name}: exists, skipped")
            continue
        say(f"label {name}: create")
        if not dry:
            api.post("labels", {"name": name, "color": color, "description": desc})

    existing_ms = {} if dry else {m["title"]: m["number"] for m in api.list("milestones", state="all")}
    ms_number = {}
    for n, text in MILESTONES.items():
        title = f"M{n}: {text}"
        _, end = week_dates(start, n)
        due = dt.datetime.combine(end, dt.time(23, 59, 59)).strftime("%Y-%m-%dT%H:%M:%SZ")
        if title in existing_ms:
            ms_number[n] = existing_ms[title]
            say(f"milestone {title}: exists, skipped")
            continue
        say(f"milestone {title}: create (due {end.isoformat()})")
        if not dry:
            ms_number[n] = api.post("milestones", {"title": title, "due_on": due, "description": f"Work package WP{n}"})["number"]

    existing_issues = set() if dry else {i["title"].split(":")[0].strip() for i in api.list("issues", state="all") if "pull_request" not in i}
    created = 0
    for row in rows:
        tid = row["id"].strip()
        title = f"{tid}: {row['title'].strip()}"
        if tid in existing_issues:
            say(f"issue {tid}: exists, skipped")
            continue
        week = int(row["planned_week"]) if str(row["planned_week"]).strip().isdigit() else None
        wp = f"WP{week}" if week else None
        prio = row["moscow"].lower().replace("won't (mvp)", "wont").replace("won't", "wont").split()[0]
        labels = [prio] + ([wp] if wp else [])
        payload = {"title": title, "labels": labels, "body": issue_body(row, wp, f"M{week}: {MILESTONES[week]}" if week else "-")}
        if week and not dry:
            payload["milestone"] = ms_number[week]
        say(f"issue {title}: create (labels: {', '.join(labels)}{', milestone M%d' % week if week else ''})")
        if not dry:
            issue = api.post("issues", payload)
            created += 1
            if a.close_done and row["status"].strip().lower() == "done":
                api.patch(f"issues/{issue['number']}", {"state": "closed", "state_reason": "completed"})
            time.sleep(1)       # be gentle with GitHub's rate limits
    if dry:
        print("\nDry run finished, nothing was changed.")
    else:
        print(f"\nDone. {created} issue(s) created.")
        print("Next: add the issues to your GitHub Project (Project -> Workflows -> 'Auto-add to project', "
              "or '+ Add item' in the board).")


def read_secret(prompt):
    """Hidden input in a real terminal; plain input in the PyCharm run window (getpass would hang there)."""
    if sys.stdin is not None and sys.stdin.isatty():
        return getpass.getpass(prompt).strip()
    print("(In this window the input is visible. Do not share a screenshot of it.)")
    return input(prompt).strip()


def get_token(required, token_file=None):
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not token and token_file:
        token = Path(token_file).read_text(encoding="utf-8").strip()
    if not token and required:
        print("No token found (environment variable GITHUB_TOKEN or --token-file). Paste the token now and press Enter.")
        token = read_secret("Token: ")
        if not token:
            sys.exit("No token given.")
    return token


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", help="OWNER/NAME, e.g. daniel-rohde/stopover-roadtrip-planner")
    ap.add_argument("--start", help="Monday of project week 1, YYYY-MM-DD")
    ap.add_argument("--csv", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--close-done", action="store_true")
    ap.add_argument("--api-url", default="https://api.github.com")
    ap.add_argument("--token-file", default=None, help="text file that contains only the token (never commit it)")
    a = ap.parse_args()
    interactive = not (a.repo and a.start)

    if interactive:
        print("StopOver ticket creator (labels, milestones, 21 issues)\n")
        a.repo = a.repo or ask("GitHub repository (OWNER/NAME, e.g. daniel-rohde/stopover-roadtrip-planner)")
        a.start = a.start or ask("Monday of project week 1 (YYYY-MM-DD)", "2026-11-02")
        if not a.repo or "/" not in a.repo:
            sys.exit("The repository must look like OWNER/NAME.")
    rows = read_rows(a.csv)

    if interactive and not a.dry_run:
        print("\nFirst a dry run (nothing is changed):\n")
        execute(a, rows, "", True)
        if (ask("\nCreate these items in the repository now? (yes/no)", "no") or "no").lower() not in ("y", "yes", "j", "ja"):
            print("Stopped. Nothing was created.")
            return
        token = get_token(True, a.token_file)
        execute(a, rows, token, False)
    else:
        execute(a, rows, get_token(not a.dry_run, a.token_file), a.dry_run)


if __name__ == "__main__":
    main()
