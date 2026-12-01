"""Tests for Groot's clock, which follows the student's university (tools.place).

A university sets its due times on its own clock: a UTS deadline at 5 PM is 5 PM in Sydney,
wherever the student is. Until 1 Dec 2026 the website used the device's clock instead, so a UTS
student at home in Singapore for the holidays had every deadline saved 3 hours late.
"""

import json
from datetime import date, datetime

import pytest

from deadline_agent import calendars, region, tools
from web import pages

NOW = datetime(2026, 12, 1, 16, 0)  # a Tuesday in Sydney's summer time, GMT+11
NOT_A_CITY = "Choose the city your university is in, so due times use its clock."


@pytest.fixture(autouse=True)
def deadlines_file(tmp_path, monkeypatch):
    path = tmp_path / "deadlines.json"
    monkeypatch.setenv("DEADLINES_FILE", str(path))
    monkeypatch.setattr(tools, "_now", lambda: NOW)
    return path


def saved_settings(deadlines_file) -> dict:
    return json.loads(deadlines_file.with_name("groot_settings.json").read_text(encoding="utf-8"))


# ---------- which clock ----------


def test_with_no_university_chosen_groot_uses_sydney_time():
    assert tools.place() == region.COUNTRIES["AU"]


def test_with_no_university_chosen_the_website_uses_the_devices_clock(monkeypatch):
    monkeypatch.setenv("GROOT_TIME_ZONE", "Asia/Singapore")  # website/app.js sets it to the device's time zone
    assert tools.place() == region.COUNTRIES["SG"]


@pytest.mark.parametrize(
    "session, zone",
    [
        ("AUT2027", "Australia/Sydney"),
        ("UNSW_T1_2027", "Australia/Sydney"),
        ("USYD_S1_2027", "Australia/Sydney"),
        ("MQ_S1_2027", "Australia/Sydney"),
        ("NUS_AY2627_S2", "Asia/Singapore"),
        ("NTU_AY2627_S2", "Asia/Singapore"),
        ("SMU_AY2627_T2", "Asia/Singapore"),
    ],
)
def test_the_clock_follows_the_chosen_university_wherever_the_device_is(session, zone, monkeypatch):
    monkeypatch.setenv("GROOT_TIME_ZONE", "Europe/London")
    assert tools.choose_session(session)["status"] == "success"
    assert tools.place()["time_zone"] == zone
    assert tools.local_time().key == zone


@pytest.mark.parametrize("device", ["Australia/Sydney", "Asia/Singapore", "Europe/London", "America/Los_Angeles"])
def test_a_uts_deadline_lands_at_the_same_moment_wherever_the_device_is(device, monkeypatch):
    # The bug this fixed: with the device in Singapore, UTS's 5 PM was saved as 5 PM Singapore time
    monkeypatch.setenv("GROOT_TIME_ZONE", device)
    tools.choose_session("AUT2027")
    deadline = tools.add_deadline("Essay", "friday week 3 5pm")["deadline"]
    assert deadline["due_date"] == "2027-03-05 17:00"
    assert "DTSTART:20270305T060000Z" in tools._event_lines(deadline, "20270101T000000Z")  # 5 PM Sydney summer time


def test_an_nus_deadline_is_on_singapore_time(monkeypatch):
    monkeypatch.setenv("GROOT_TIME_ZONE", "Australia/Sydney")
    tools.choose_session("NUS_AY2627_S2")
    deadline = tools.add_deadline("Lab", "friday week 3 5pm")["deadline"]
    assert deadline["due_date"] == "2027-01-29 17:00"
    assert "DTSTART:20270129T090000Z" in tools._event_lines(deadline, "20270101T000000Z")  # 5 PM in Singapore


def test_the_clock_changes_as_soon_as_a_new_choice_is_saved():
    tools.choose_session("NUS_AY2627_S2")
    assert tools.place()["city"] == "Singapore"
    tools.choose_session("AUT2027")
    assert tools.place()["city"] == "Sydney"
    tools.choose_session("")
    assert tools.place() == region.COUNTRIES["AU"]


def test_each_choice_says_which_clock_due_times_now_use():
    assert tools.choose_session("AUT2027")["message"] == (
        "Week numbers now count in UTS Autumn 2027. Due times now use Sydney time (GMT+11 right now), "
        'the clock UTS sets its deadlines on. For example, "friday week 7 5pm" works when you add a deadline.'
    )
    assert tools.choose_session("SMU_AY2627_T2")["message"].startswith(
        "Week numbers now count in SMU AY2026/27 Term 2 (Jan to May 2027). "
        "Due times now use Singapore time (GMT+8), the clock SMU sets its deadlines on."
    )
    assert tools.choose_session("")["message"] == (
        "Week numbers are switched off. Choose your university and session to use them again. "
        "Due times now use Sydney time (GMT+11 right now)."
    )


# ---------- "My university is not listed" ----------


def test_a_university_not_listed_uses_the_city_chosen_for_it(deadlines_file):
    code = calendars.custom_code(date(2027, 2, 22), 12)
    assert tools.choose_session(code, "Australia/Perth") == {
        "status": "success",
        "message": (
            "Week numbers now count in your own session. Due times now use Perth time (GMT+8), your university's "
            'clock. For example, "friday week 7 5pm" works when you add a deadline.'
        ),
    }
    assert tools.place() == {"name": "Australia", "time_zone": "Australia/Perth", "city": "Perth", "clock": "Perth time (GMT+8)"}
    assert saved_settings(deadlines_file) == {"session": code, "time_zone": "Australia/Perth"}


def test_with_no_city_given_it_keeps_the_clock_groot_uses_now(deadlines_file, monkeypatch):
    monkeypatch.setenv("GROOT_TIME_ZONE", "Asia/Kuala_Lumpur")
    assert tools.choose_session(calendars.custom_code(date(2027, 2, 22), 12))["status"] == "success"
    assert saved_settings(deadlines_file)["time_zone"] == "Asia/Kuala_Lumpur"
    assert tools.place()["clock"] == "Kuala Lumpur time (GMT+8)"


@pytest.mark.parametrize("city", ["", "Mars/Olympus_Mons", "localtime", " Australia/Perth", 7])
def test_a_university_not_listed_needs_a_real_city(city):
    result = tools.choose_session(calendars.custom_code(date(2027, 2, 22), 12), city)
    assert result == {"status": "error", "message": NOT_A_CITY}
    assert tools._chosen_session() is None


# ---------- naming clocks ----------


@pytest.mark.parametrize(
    "zone, words",
    [
        ("Asia/Singapore", "GMT+8"),
        ("Australia/Sydney", "GMT+10/+11"),
        ("Australia/Adelaide", "GMT+9:30/+10:30"),
        ("America/New_York", "GMT-5/-4"),
        ("Asia/Kathmandu", "GMT+5:45"),
        ("UTC", "GMT+0"),
    ],
)
def test_offsets_from_gmt(zone, words):
    assert region.gmt_range(zone) == words


def test_a_clock_is_named_by_its_city_with_its_offset_where_it_never_changes():
    assert region.place_for("Asia/Kolkata") == {
        "name": "India", "time_zone": "Asia/Kolkata", "city": "New Delhi", "clock": "New Delhi time (GMT+5:30)",
    }  # fmt: skip
    assert region.place_for("Europe/London")["clock"] == "London time"
    assert region.place_for("Europe/Madrid") == {"name": "", "time_zone": "Europe/Madrid", "city": "Madrid", "clock": "Madrid time"}


def test_the_clock_right_now_gives_that_days_offset():
    sydney = region.place_for("Australia/Sydney")
    assert region.clock_now(sydney, datetime(2027, 1, 15, 12)) == "Sydney time (GMT+11 right now)"
    assert region.clock_now(sydney, datetime(2027, 7, 15, 12)) == "Sydney time (GMT+10 right now)"
    assert region.clock_now(region.place_for("Asia/Singapore"), datetime(2027, 7, 15, 12)) == "Singapore time (GMT+8)"


def test_every_city_in_the_picker_is_a_real_time_zone_listed_once():
    zones = [zone for zone, _, _ in region.CITIES]
    assert len(zones) == len(set(zones))
    assert all(region.is_time_zone(zone) for zone in zones)


def test_every_university_has_a_real_time_zone_in_its_own_country():
    for university in calendars.UNIVERSITIES.values():
        assert region.is_time_zone(university["time_zone"])
        assert region.place_for(university["time_zone"])["name"] == region.COUNTRIES[university["country"]]["name"]


@pytest.mark.parametrize("value", ["Mars/Olympus_Mons", "localtime", "Factory"])
def test_a_device_time_zone_groot_does_not_know_falls_back_to_the_country(value, monkeypatch):
    monkeypatch.setenv("GROOT_TIME_ZONE", value)
    assert tools.place() == region.COUNTRIES["AU"]


# ---------- the pages ----------


def test_each_university_in_the_picker_shows_its_clock():
    html = pages._session_picker(calendars.open_sessions(NOW.date()))
    assert '<option value="AUT2027" data-university="uts">UTS Autumn 2027 · Sydney time</option>' in html
    assert (
        '<option value="NUS_AY2627_S2" data-university="nus">NUS AY2026/27 Semester 2 (Jan to May 2027) · '
        "Singapore time (GMT+8)</option>"
    ) in html


def test_the_clock_line_says_which_clock_and_why():
    assert pages.clock_line(NOW) == (
        '<p id="clock-line" class="clock-line" data-zone="Australia/Sydney">Due times are in '
        "<strong>Sydney time (GMT+11 right now)</strong>. Choose your university, so due times follow its clock.</p>"
    )
    tools.choose_session("NUS_AY2627_S2")
    assert pages.clock_line(NOW) == (
        '<p id="clock-line" class="clock-line" data-zone="Asia/Singapore">Due times are in '
        "<strong>Singapore time (GMT+8)</strong>, the clock NUS sets its deadlines on.</p>"
    )
    tools.choose_session(calendars.custom_code(date(2027, 2, 22), 12), "Australia/Perth")
    assert "<strong>Perth time (GMT+8)</strong>, the clock you chose for your university.</p>" in pages.clock_line(NOW)


def test_the_home_page_offers_a_university_not_listed_with_a_city_picker():
    html = pages.session_chooser(NOW)
    assert '<option value="CUSTOM" data-university="other">My university is not listed</option>' in html
    assert '<fieldset id="custom-field" class="field" hidden>' in html
    assert '<option value="Australia/Perth">Perth (GMT+8)</option>' in html
    assert '<option value="Australia/Sydney" selected>Sydney (GMT+10/+11)</option>' in html  # the clock Groot uses now


def test_a_saved_session_of_your_own_fills_in_its_fields():
    tools.choose_session("CUSTOM:2027-02-24:13:7:1", "Asia/Kuala_Lumpur")
    html = pages.session_chooser(NOW)
    assert '<option value="CUSTOM" data-university="other" selected>My university is not listed</option>' in html
    assert '<fieldset id="custom-field" class="field">' in html
    assert '<input id="custom-week1" type="date" value="2027-02-24">' in html
    assert 'id="custom-weeks" type="number" min="1" max="20" value="13"' in html
    assert 'id="custom-break-after" type="number" min="0" max="19" value="7"' in html
    assert 'id="custom-break-weeks" type="number" min="0" max="4" value="1"' in html
    assert '<option value="Asia/Kuala_Lumpur" selected>Kuala Lumpur (GMT+8)</option>' in html


def test_a_device_time_zone_that_is_not_a_listed_city_comes_first(monkeypatch):
    monkeypatch.setenv("GROOT_TIME_ZONE", "Europe/Madrid")
    html = pages.session_chooser(NOW)
    assert (
        '<select id="custom-time-zone" aria-describedby="custom-time-zone-hint">'
        '<option value="Europe/Madrid" selected>Madrid (GMT+1/+2)</option>'
    ) in html
