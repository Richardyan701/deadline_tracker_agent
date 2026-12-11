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


def test_the_website_points_to_the_prompt_under_add_a_deadline():
    # The website cannot read outlines, so this opens "Add many at once", where the prompt for an AI chatbot is
    html = pages.home_body(NO_REMINDERS, [], NOW, [], website=True)
    assert '<a href="#paste-box" id="outline-link">Let an AI chatbot list every deadline in it</a>' in html
    assert html.index('id="add-heading"') < html.index('id="outline-link"') < html.index('id="add-form"')
    assert 'id="copy-prompt-button"' in html


def test_a_first_visit_starts_with_the_university_then_the_add_form():
    html = pages.home_body(NO_REMINDERS, [], NOW, [], website=True)
    places = order(html, 'id="university-heading"', 'id="add-heading"', 'id="due-soon-heading"', 'id="reminders-heading"')
    assert places == sorted(places)
    assert "start-heading" not in html  # the old three-step box, replaced by the next-step line


def test_the_next_step_line_walks_a_new_student_through_three_steps():
    assert "<strong>Step 1 of 3:</strong> Choose your university" in pages.next_step([])
    assert 'href="#university-heading"' in pages.next_step([])
    tools.choose_session("AUT2027")
    assert "<strong>Step 2 of 3:</strong> Add your first deadline" in pages.next_step([])
    tools.add_deadline("Essay", "next friday 5pm")
    deadlines = tools.list_deadlines()["deadlines"]
    assert "<strong>Step 3 of 3:</strong> Put your deadlines in your calendar" in pages.next_step(deadlines)
    assert 'href="#reminders-heading"' in pages.next_step(deadlines)
    tools.export_calendar()
    assert pages.next_step(deadlines) == '<p id="next-step" class="next-step" hidden></p>'


def test_without_a_university_the_next_step_goes_straight_to_the_calendar_once_there_are_deadlines():
    tools.add_deadline("Essay", "next friday 5pm")
    assert "Step 3 of 3" in pages.next_step(tools.list_deadlines()["deadlines"])


def test_once_there_are_deadlines_what_is_due_comes_first_and_the_steps_go():
    tools.add_deadline("Essay", "next friday 5pm")
    deadlines = tools.list_deadlines()["deadlines"]
    html = pages.home_body(tools.get_reminders(), deadlines, NOW, tools._all_grade_reports(), website=True)
    assert "start-heading" not in html
    places = order(html, 'id="due-soon-heading"', 'id="all-heading"', 'id="reminders-heading"', 'id="add-heading"', 'id="university-heading"')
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
    assert "function offerRealBrowser()" in code and "offerRealBrowser();" in code
    page = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
    assert '<div id="inapp-tip" class="warning time-zone-notice" role="alertdialog" aria-labelledby="inapp-text" hidden>' in page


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


def test_the_reminder_times_sit_with_the_export_button_below_the_lists():
    # On 1 Dec 2026 they were at the top, so after adding a deadline the student had to scroll back up
    html = pages.home_body(NO_REMINDERS, [], NOW, [], website=True)
    header = html[:html.index("</header>")]
    assert 'id="export-button"' not in header and 'id="reminder-picker"' not in header
    section = html[html.index('id="reminders-heading"'):]
    assert section.index('id="reminder-picker"') < section.index('id="export-button"') < section.index('id="export-help"')


def test_each_deadline_to_come_gets_a_google_calendar_link():
    from urllib.parse import parse_qs, urlparse
    tools.add_deadline("Essay", "next friday 5pm", "Writing")
    deadline = tools.list_deadlines()["deadlines"][0]
    link = pages.google_link(deadline)
    query = parse_qs(urlparse(link).query)
    assert link.startswith("https://calendar.google.com/calendar/render?")
    assert query["action"] == ["TEMPLATE"] and query["text"] == ["Essay"]
    assert query["dates"] == ["20261211T060000Z/20261211T063000Z"]  # 5 PM Sydney summer time, 30 minutes long
    assert query["details"] == ["Due Friday 11 Dec 2026, 5:00 PM, Writing. From Agent Groot."]
    help_html = pages.export_help(tools.list_deadlines()["deadlines"], NOW)
    assert 'target="_blank" rel="noopener noreferrer">Add to Google Calendar</a>' in help_html
    assert "Opened Groot inside Telegram, Instagram or another app?" in help_html


def test_the_website_fetches_its_files_at_once_shows_saved_deadlines_while_loading_and_can_time_itself():
    code = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
    assert "return Promise.all(files.map(async (path) => {" in code
    assert "const [files] = await Promise.all([grootFiles, pyodide.loadPackage(\"tzdata\")]);" in code
    assert order(code, "showSavedWhileLoading();", "await start();") == sorted(order(code, "showSavedWhileLoading();", "await start();"))
    assert 'new URLSearchParams(location.search).has("timing")' in code
    assert '[/Telegram/, "Telegram"]' in code


def test_the_iphone_tip_says_to_add_groot_to_the_home_screen_before_adding_deadlines():
    page = (ROOT / "website" / "index.html").read_text(encoding="utf-8")
    assert "Put Groot on your Home Screen <strong>first</strong>" in page
    assert "it may be behind <strong>•••</strong>" in page  # where Safari on iOS 26 keeps Share
    assert "choose <strong>Allow Paste</strong>" in page  # the iPhone highlights "Don't Allow Paste" instead
    # Offered only once there is something to copy, and never inside a social app
    assert '<button type="button" id="install-copy" class="secondary" hidden>' in page
    code = (ROOT / "website" / "app.js").read_text(encoding="utf-8")
    assert 'seen === "yes" || inAppName() !== "";' in code
    assert 'document.getElementById("install-copy").hidden = count === 0;' in code
