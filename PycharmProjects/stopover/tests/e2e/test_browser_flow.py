"""End-to-end test in a real browser (Playwright).

Run with:   pytest -m e2e
One-time setup:   pip install playwright && playwright install chromium
The test is skipped automatically when Playwright or a browser is not available.
Set PLAYWRIGHT_CHROMIUM=/path/to/chrome to use an already installed Chromium.
"""
import os
import re

import pytest

playwright_sync = pytest.importorskip("playwright.sync_api")
pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]

os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")  # Playwright's event loop vs. the Django ORM in the test


@pytest.fixture(
    scope="module",
    params=["chromium", "firefox", "webkit"]
)
def browser(request):
    browser_name = request.param

    with playwright_sync.sync_playwright() as p:
        browser_type = getattr(p, browser_name)

        kwargs = {"headless": True}

        if (
            browser_name == "chromium"
            and os.environ.get("PLAYWRIGHT_CHROMIUM")
        ):
            kwargs["executable_path"] = os.environ[
                "PLAYWRIGHT_CHROMIUM"
            ]

        browser = browser_type.launch(**kwargs)

        yield browser

        browser.close()



@pytest.fixture
def poi_data():
    from django.core.management import call_command
    call_command("load_pois")


def test_group_plans_a_trip_in_the_browser(live_server, browser, poi_data):
    expect = playwright_sync.expect
    organiser = browser.new_context().new_page()
    friend = browser.new_context().new_page()

    # 1  create a trip (FR-01)
    organiser.goto(live_server.url + "/trips/new/")
    organiser.fill("#id_organizer_name", "Lena")
    organiser.fill("#id_start_place", "Willich")
    organiser.fill("#id_dest_place", "Trier")
    organiser.fill("#id_start_datetime", "2026-07-01T09:00")
    organiser.click("button:has-text('Create trip')")
    expect(organiser.locator("h1")).to_contain_text("Our roadtrip")

    # 2  the "Invite the group" button must lead to the invitation box (regression test for a dead button)
    organiser.click("a:has-text('Show link')")
    expect(organiser.locator("#invite")).to_be_visible()
    invite_url = organiser.input_value("#invite-link")

    # 3  a friend joins without an account (FR-03) and chooses interests (FR-04)
    friend.goto(invite_url)
    friend.fill("input[name=display_name]", "Jonas")
    friend.click("button:has-text('Join trip')")
    friend.locator("label:has-text('Nature')").click()
    friend.click("button:has-text('Save interests')")

    code = invite_url.rstrip("/").split("/")[-1]
    trip_url = f"{live_server.url}/t/{code}"
    organiser.goto(trip_url + "/interests/")
    organiser.locator("label:has-text('History')").click()
    organiser.locator("label:has-text('Food')").click()
    organiser.click("button:has-text('Save interests')")

    # 4  suggestions (FR-07)
    organiser.goto(trip_url + "/stops/")
    organiser.click("button:has-text('Suggest stops')")
    cards = organiser.locator(".stop-card")
    expect(cards.first).to_be_visible()
    assert cards.count() >= 3

    # 5 voting without a page reload (FR-08, FR-16)
    organiser.evaluate("window.__marker = 'still-here'")

    first = cards.first
    up_button = first.locator("button[aria-label^='Vote thumbs up for']")

    # Vote for the first suggested stop
    up_button.click()

    # Verify that the vote was updated
    expect(up_button).to_contain_text("1")

    # Verify that HTMX updated the page without a full reload
    assert organiser.evaluate("window.__marker") == "still-here"

    # 6  the time budget box updates itself after the vote (HTMX trigger "votesChanged")
    expect(organiser.locator("#budget-mini")).to_contain_text(re.compile(r"fits|tight|too much"))
    expect(organiser.locator("#budget-mini")).to_contain_text("Visits (1 confirmed)")

    # 7  final plan shows the confirmed stop (FR-12)
    organiser.goto(trip_url + "/plan/")
    expect(organiser.locator("body")).to_contain_text("Day 1")
