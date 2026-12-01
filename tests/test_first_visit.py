"""Tests for a student's first visit to the home page, and the website's start (pages.main_sections, website/).

A new student should see what Groot does and where to begin: three steps, then their university,
then the add form. Once they have deadlines, what is due comes first.
"""

from datetime import datetime
from pathlib import Path

import pytest

from deadline_agent import tools
from web import pages

ROOT = Path(__file__).resolve().parent.parent
NOW = datetime(2026, 12, 1, 16, 0)
NO_REMINDERS = {"status": "success", "message": "", "overdue": [], "due_today": [], "due_soon": [], "clashes": []}


@pytest.fixture(autouse=True)
def deadlines_file(tmp_path, monkeypatch):
    path = tmp_path / "deadlines.json"
    monkeypatch.setenv("DEADLINES_FILE", str(path))
    monkeypatch.setattr(tools, "_now", lambda: NOW)
    return path


def order(html: str, *markers: str) -> list[int]:
    return [html.index(marker) for marker in markers]


def test_a_first_visit_starts_with_three_steps_then_the_university_then_the_add_form():
    html = pages.home_body(NO_REMINDERS, [], NOW, [], website=True)
    assert '<h2 id="start-heading">Get started in 3 steps</h2>' in html
    places = order(html, 'id="start-heading"', 'id="university-heading"', 'id="add-heading"', 'id="due-soon-heading"')
    assert places == sorted(places)
    assert "Try a sample semester</strong> to fill Groot with made-up deadlines." in html  # the website's hint


def test_the_laptop_first_visit_points_to_the_outline_import_instead():
    html = pages.home_body(NO_REMINDERS, [], NOW, [])
    assert 'Or <a href="/groot/import">import your subject outlines</a>, and Groot finds them for you.' in html
    assert "sample-button" not in html


def test_once_there_are_deadlines_what_is_due_comes_first_and_the_steps_go():
    tools.add_deadline("Essay", "next friday 5pm")
    deadlines = tools.list_deadlines()["deadlines"]
    html = pages.home_body(tools.get_reminders(), deadlines, NOW, tools._all_grade_reports(), website=True)
    assert "start-heading" not in html
    places = order(html, 'id="due-soon-heading"', 'id="all-heading"', 'id="add-heading"', 'id="university-heading"')
    assert places == sorted(places)


def test_the_university_picker_has_a_plain_name_and_the_sample_sits_under_it():
    html = pages.home_body(NO_REMINDERS, [], NOW, [], website=True)
    university = html[html.index('id="university-heading"'):html.index('id="add-heading"')]
    assert '<label for="home-session">Your university and session</label>' in university
    assert 'id="sample-button"' in university and 'id="sample-message"' in university
    backups = html[html.index('id="browser-heading"'):]
    assert "sample-button" not in backups and 'id="backup-button"' in backups


def test_the_grades_section_is_hidden_where_its_bands_do_not_apply():
    tools.choose_session("NUS_AY2627_S2")
    assert '<section id="grades-area" aria-labelledby="grades-heading" hidden>' in pages.home_body(NO_REMINDERS, [], NOW, [])
    tools.choose_session("AUT2027")
    assert '<section id="grades-area" aria-labelledby="grades-heading">' in pages.home_body(NO_REMINDERS, [], NOW, [])


def test_the_page_script_copies_the_grades_sections_hidden_state_after_a_redraw():
    home = (ROOT / "web" / "static" / "home.js").read_text(encoding="utf-8")
    assert "export function afterRedraw(fresh) {" in home
    assert "grades.hidden = freshGrades.hidden;" in home
    assert "homeScript?.afterRedraw(fresh);" in (ROOT / "website" / "app.js").read_text(encoding="utf-8")


def test_the_website_shows_groot_only_once_its_buttons_work():
    # On 1 Dec 2026 a click in the first split second after Groot appeared did nothing in Edge and Chrome
    code = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
    steps = order(code, "groot.hidden = true;", "groot.innerHTML = browser.home_html();",
                  'homeScript = await import("./static/home.js");', "setUpWebsiteButtons();\n  groot.hidden = false;",
                  'document.getElementById("loading").remove();\n  suggestHomeScreen();')
    assert steps == sorted(steps)


def test_the_website_explains_an_old_browser_and_an_app_browser():
    code = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
    assert "Groot needs Safari 16.4 or newer (on an iPhone, iOS 16.4)" in code
    assert "function suggestRealBrowser()" in code and "suggestRealBrowser();" in code
    page = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
    assert '<div id="inapp-tip" class="warning time-zone-notice" role="status" hidden>' in page


def test_a_shared_link_shows_a_title_description_and_picture():
    page = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
    for tag in ['property="og:title"', 'property="og:description"', 'property="og:image"', 'property="og:url"']:
        assert tag in page
    assert 'content="https://richardyan701.github.io/deadline_tracker_agent/icons/icon-512.png"' in page


def test_the_export_button_is_quiet_until_there_is_something_to_export():
    assert '<button type="button" id="export-button" class="secondary">' in pages.home_body(NO_REMINDERS, [], NOW, [])
    tools.add_deadline("Essay", "next friday 5pm")
    html = pages.home_body(tools.get_reminders(), tools.list_deadlines()["deadlines"], NOW, [])
    assert '<button type="button" id="export-button">Export to calendar</button>' in html
