"""Tests for understanding due dates typed in the student's own words.

No API key and no internet needed. Every test sets the clock itself through
tools._now, so the results never depend on the real date.
"""

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from deadline_agent import tools

THURSDAY = datetime(2026, 11, 5, 10, 0)  # Thursday 5 Nov 2026, 10:00 AM
FRIDAY = datetime(2026, 11, 6, 10, 0)
SATURDAY = datetime(2026, 11, 7, 10, 0)
SUNDAY = datetime(2026, 11, 8, 10, 0)
MONDAY = datetime(2026, 11, 9, 10, 0)


@pytest.fixture(autouse=True)
def deadlines_file(tmp_path, monkeypatch):
    """Save to a fresh temporary file, never the real deadlines.json."""
    path = tmp_path / "deadlines.json"
    monkeypatch.setenv("DEADLINES_FILE", str(path))
    return path


def add_at(monkeypatch, now, due_date):
    """Pretend it is `now`, then add a deadline. Returns the tool's result."""
    monkeypatch.setattr(tools, "_now", lambda: now)
    return tools.add_deadline("Task", due_date)


def saved_date(monkeypatch, now, due_date):
    """Add a deadline at `now` and return the due date that was saved."""
    result = add_at(monkeypatch, now, due_date)
    assert result["status"] == "success", result["message"]
    return result["deadline"]["due_date"]


# ---------- every phrase, on Thursday 5 Nov 2026 at 10:00 AM ----------


@pytest.mark.parametrize(
    "phrase, expected",
    [
        ("today", "2026-11-05"),
        ("tomorrow", "2026-11-06"),
        ("TOMORROW", "2026-11-06"),
        ("in 3 days", "2026-11-08"),
        ("in 1 day", "2026-11-06"),
        ("in a week", "2026-11-12"),
        ("in 2 weeks", "2026-11-19"),
        ("in 3 hours", "2026-11-05 13:00"),
        ("in an hour", "2026-11-05 11:00"),
        ("in 30 minutes", "2026-11-05 10:30"),
        ("in 1 minute", "2026-11-05 10:01"),
        ("in a minute", "2026-11-05 10:01"),
        ("in 90 minutes", "2026-11-05 11:30"),
        # weekdays
        ("friday", "2026-11-06"),
        ("fri", "2026-11-06"),
        ("next friday", "2026-11-13"),
        ("thursday", "2026-11-12"),  # today is Thursday, so it means next week's
        ("monday", "2026-11-09"),
        ("next monday", "2026-11-09"),
        ("wed", "2026-11-11"),
        # day and month (day comes first)
        ("20 nov", "2026-11-20"),
        ("20 Nov", "2026-11-20"),
        ("20th november", "2026-11-20"),
        ("20 november 2026", "2026-11-20"),
        ("3 jan 2027", "2027-01-03"),
        # month first, the way American outlines and many chatbots write it
        ("nov 20", "2026-11-20"),
        ("Nov 20, 2026", "2026-11-20"),
        ("november 20th", "2026-11-20"),
        ("jan 3 2027", "2027-01-03"),
        ("20/11", "2026-11-20"),
        ("20/11/2026", "2026-11-20"),
        ("5/11", "2026-11-05"),  # 5 November, which is today
        ("12/11", "2026-11-12"),  # 12 November, not 11 December
        ("1/12/2026", "2026-12-01"),  # 1 December
        # times on their own mean today
        ("5pm", "2026-11-05 17:00"),
        ("5 pm", "2026-11-05 17:00"),
        ("5:30pm", "2026-11-05 17:30"),
        ("5:30 PM", "2026-11-05 17:30"),
        ("5.30pm", "2026-11-05 17:30"),  # the Australian way to write it, not "30pm"
        ("5.30 pm", "2026-11-05 17:30"),
        ("11am", "2026-11-05 11:00"),
        ("17:00", "2026-11-05 17:00"),
        ("noon", "2026-11-05 12:00"),
        ("midday", "2026-11-05 12:00"),
        ("12pm", "2026-11-05 12:00"),
        ("midnight", "2026-11-05 23:59"),  # the end of today
        # a date and a time together
        ("next friday 5pm", "2026-11-13 17:00"),
        ("due next Friday 5pm", "2026-11-13 17:00"),
        ("Friday at 5:30pm", "2026-11-06 17:30"),
        ("5pm friday", "2026-11-06 17:00"),
        ("  next fri, 5pm  ", "2026-11-13 17:00"),
        ("in 3 days 9am", "2026-11-08 09:00"),
        ("20 nov 17:00", "2026-11-20 17:00"),
        ("20/11/2026 9:15am", "2026-11-20 09:15"),
        ("friday 9.15am", "2026-11-06 09:15"),
        ("tomorrow 09:30", "2026-11-06 09:30"),
        ("tomorrow at noon", "2026-11-06 12:00"),
        ("tomorrow 12am", "2026-11-06 00:00"),  # 12am is the start of the day
        ("friday midnight", "2026-11-06 23:59"),
        # end of the week is Sunday, saved with no time (so 23:59)
        ("end of the week", "2026-11-08"),
        ("end of week", "2026-11-08"),
        ("end of this week", "2026-11-08"),
        ("end of next week", "2026-11-15"),
    ],
)
def test_phrases_on_a_thursday(monkeypatch, phrase, expected):
    assert saved_date(monkeypatch, THURSDAY, phrase) == expected


# ---------- "friday" vs "next friday" around the weekend ----------


@pytest.mark.parametrize(
    "now, phrase, expected",
    [
        # Today is Friday 6 Nov
        (FRIDAY, "friday", "2026-11-13"),  # never today, always the one after
        (FRIDAY, "next friday", "2026-11-13"),
        (FRIDAY, "saturday", "2026-11-07"),
        (FRIDAY, "next saturday", "2026-11-14"),
        (FRIDAY, "end of the week", "2026-11-08"),
        (FRIDAY, "end of next week", "2026-11-15"),
        # Today is Saturday 7 Nov
        (SATURDAY, "friday", "2026-11-13"),
        (SATURDAY, "next friday", "2026-11-13"),
        (SATURDAY, "sunday", "2026-11-08"),
        (SATURDAY, "next sunday", "2026-11-15"),
        (SATURDAY, "saturday", "2026-11-14"),
        (SATURDAY, "end of the week", "2026-11-08"),
        (SATURDAY, "end of next week", "2026-11-15"),
        # Today is Sunday 8 Nov, the last day of the week
        (SUNDAY, "sunday", "2026-11-15"),
        (SUNDAY, "next sunday", "2026-11-15"),
        (SUNDAY, "monday", "2026-11-09"),
        (SUNDAY, "next monday", "2026-11-09"),
        (SUNDAY, "friday", "2026-11-13"),
        (SUNDAY, "next friday", "2026-11-13"),
        (SUNDAY, "end of the week", "2026-11-08"),  # today
        (SUNDAY, "end of next week", "2026-11-15"),
        # Today is Monday 9 Nov, where the two are a week apart
        (MONDAY, "friday", "2026-11-13"),
        (MONDAY, "next friday", "2026-11-20"),
    ],
)
def test_weekdays_near_the_weekend(monkeypatch, now, phrase, expected):
    assert saved_date(monkeypatch, now, phrase) == expected


# ---------- crossing into a new month or year ----------


@pytest.mark.parametrize(
    "now, phrase, expected",
    [
        (datetime(2026, 11, 30, 10, 0), "in 3 days", "2026-12-03"),
        (datetime(2026, 12, 30, 10, 0), "in 3 days", "2027-01-02"),
        (datetime(2026, 12, 31, 10, 0), "tomorrow", "2027-01-01"),
        (datetime(2026, 12, 30, 10, 0), "in 2 weeks", "2027-01-13"),
        (datetime(2026, 12, 30, 10, 0), "friday", "2027-01-01"),
        (datetime(2026, 12, 30, 10, 0), "next monday", "2027-01-04"),
        (datetime(2026, 12, 30, 10, 0), "end of next week", "2027-01-10"),
        (datetime(2026, 12, 31, 22, 30), "in 3 hours", "2027-01-01 01:30"),
        (datetime(2026, 12, 31, 23, 50), "in 15 minutes", "2027-01-01 00:05"),
        (datetime(2026, 12, 30, 10, 0), "20 jan 2027", "2027-01-20"),
    ],
)
def test_month_and_year_rollover(monkeypatch, now, phrase, expected):
    assert saved_date(monkeypatch, now, phrase) == expected


# ---------- a day and month with no year means the next one ----------


@pytest.mark.parametrize(
    "now, phrase, expected",
    [
        (THURSDAY, "20 jan", "2027-01-20"),  # this year's 20 Jan has passed
        (THURSDAY, "20/1", "2027-01-20"),
        (THURSDAY, "1 nov", "2027-11-01"),  # four days ago
        (THURSDAY, "1/11", "2027-11-01"),
        (THURSDAY, "4 nov", "2027-11-04"),  # yesterday
        (THURSDAY, "5 nov", "2026-11-05"),  # today has not passed, it lasts until 11:59 PM
        (THURSDAY, "6 nov", "2026-11-06"),
        (THURSDAY, "31 dec", "2026-12-31"),
        (datetime(2026, 12, 31, 10, 0), "1 jan", "2027-01-01"),
        (datetime(2026, 12, 30, 10, 0), "20 jan", "2027-01-20"),
        (datetime(2027, 11, 5, 10, 0), "29 feb", "2028-02-29"),  # next year is a leap year
    ],
)
def test_day_and_month_without_a_year_means_the_next_one(monkeypatch, now, phrase, expected):
    assert saved_date(monkeypatch, now, phrase) == expected


@pytest.mark.parametrize(
    "phrase, expected",
    [("20 jan 2027", "2027-01-20"), ("20/1/2027", "2027-01-20"), ("20 nov 2027", "2027-11-20")],
)
def test_a_typed_year_is_always_used(monkeypatch, phrase, expected):
    assert saved_date(monkeypatch, THURSDAY, phrase) == expected


def test_success_message_points_out_next_year(monkeypatch):
    result = add_at(monkeypatch, THURSDAY, "20 jan")

    assert result["message"] == "Saved 'Task', due Wednesday 20 Jan 2027, 11:59 PM. That's in 2027, not this year."


@pytest.mark.parametrize(
    "now, phrase",
    [(datetime(2026, 12, 31, 10, 0), "tomorrow"), (datetime(2026, 12, 30, 10, 0), "friday"), (THURSDAY, "20 nov 2027")],
)
def test_any_date_in_a_later_year_is_pointed_out(monkeypatch, now, phrase):
    assert "That's in 2027, not this year." in add_at(monkeypatch, now, phrase)["message"]


# ---------- the nights Sydney's clocks change ----------
#
# In 2026 the clocks go back an hour at 3 AM on Sunday 5 April (so 2 AM to 3 AM
# happens twice), and forward an hour at 2 AM on Sunday 4 October (so 2 AM to
# 3 AM never happens). "in N hours" means that much real time has passed.


@pytest.mark.parametrize(
    "now, phrase, expected",
    [
        # Clocks go forward overnight, so 12 real hours after 8 PM is 9 AM, not 8 AM
        (datetime(2026, 10, 3, 20, 0), "in 12 hours", "2026-10-04 09:00"),
        (datetime(2026, 10, 4, 1, 30), "in 1 hour", "2026-10-04 03:30"),
        (datetime(2026, 10, 4, 1, 30), "in 45 minutes", "2026-10-04 03:15"),
        # Clocks go back overnight, so 12 real hours after 8 PM is 7 AM, not 8 AM
        (datetime(2026, 4, 4, 20, 0), "in 12 hours", "2026-04-05 07:00"),
        (datetime(2026, 4, 5, 1, 30), "in 3 hours", "2026-04-05 03:30"),
        # A normal night is unchanged
        (datetime(2026, 11, 5, 20, 0), "in 12 hours", "2026-11-06 08:00"),
    ],
)
def test_in_hours_counts_real_time_when_the_clocks_change(monkeypatch, now, phrase, expected):
    assert saved_date(monkeypatch, now, phrase) == expected


# ---------- leap day ----------


@pytest.mark.parametrize(
    "phrase, expected",
    [
        ("tomorrow", "2028-02-29"),
        ("29 feb", "2028-02-29"),
        ("29/02/2028", "2028-02-29"),
        ("in 2 days", "2028-03-01"),
    ],
)
def test_leap_day_in_a_leap_year(monkeypatch, phrase, expected):
    monday_28_feb_2028 = datetime(2028, 2, 28, 10, 0)
    assert saved_date(monkeypatch, monday_28_feb_2028, phrase) == expected


@pytest.mark.parametrize("phrase", ["29 feb", "29/02/2027"])
def test_leap_day_that_does_not_exist(monkeypatch, phrase, deadlines_file):
    result = add_at(monkeypatch, THURSDAY, phrase)

    assert result["status"] == "error"
    assert "doesn't exist" in result["message"]
    assert not deadlines_file.exists()


def test_leap_day_with_the_year_is_fine(monkeypatch):
    assert saved_date(monkeypatch, THURSDAY, "29 feb 2028") == "2028-02-29"


# ---------- dates in the past ----------


# "1 nov" and "1/11" used to be refused here. Now a day and month with no
# year means the next one, so they are tested above as 1 Nov 2027.
@pytest.mark.parametrize(
    "phrase",
    [
        "today 9am",  # it is already 10:00
        "9am",
        "5 nov 9am",  # today's date has not passed, only its 9am has, so it is not moved to next year
        "1 nov 2026",  # a year the student typed is always used, even one that has passed
        "1/11/2026",
        "20 nov 2025",
        "2026-11-01",
        "2026-11-05 09:00",
    ],
)
def test_past_dates_are_refused(monkeypatch, phrase, deadlines_file):
    result = add_at(monkeypatch, THURSDAY, phrase)

    assert result["status"] == "error"
    assert "in the past" in result["message"]
    assert "check" in result["message"]
    assert not deadlines_file.exists()


def test_past_message_shows_the_date_it_understood(monkeypatch):
    # The year is typed, because "1 nov" on its own now means next year's
    result = add_at(monkeypatch, THURSDAY, "1 nov 2026")

    assert "Sunday 1 Nov 2026" in result["message"]


@pytest.mark.parametrize("phrase, expected", [("today 11am", "2026-11-05 11:00"), ("today", "2026-11-05")])
def test_later_today_is_fine(monkeypatch, phrase, expected):
    assert saved_date(monkeypatch, THURSDAY, phrase) == expected


# ---------- unclear or impossible input ----------


@pytest.mark.parametrize(
    "phrase",
    [
        "banana",
        "",
        "   ",
        "due",
        "next",
        "next week",
        "soon",
        "the day after tomorrow",
        "20/11/26",  # two-digit year
        "20-11-2026",
        "in -3 days",
        "in 1000 days",
        "end of the week 5pm",
        "in 2 hours 5pm",
        "in 10 minutes 5pm",
        "in -5 minutes",
        "in 1000 minutes",
        "5.30",  # a dot with no am or pm
        "13.30pm",
        "30 feb",
        "31/04",
        "32 nov",
        "20/13",
        "0/11",
        "13pm",
        "0am",
        "5:75pm",
        "25:00",
        "17:60",
        "5:30",  # morning or evening?
        "friday 9:00",
    ],
)
def test_unclear_or_impossible_input_is_refused(monkeypatch, phrase, deadlines_file):
    result = add_at(monkeypatch, THURSDAY, phrase)

    assert result["status"] == "error"
    assert "like" in result["message"]  # every error shows an example
    assert not deadlines_file.exists()


@pytest.mark.parametrize(
    "phrase, shown",
    [
        ("31 nov", "31 Nov 2026 doesn't exist"),
        # This year's February has passed, so these are read as next year's (which used to say 2026)
        ("30 feb", "30 Feb 2027 doesn't exist"),
        ("29 feb", "29 Feb 2027 doesn't exist"),  # 2027 is not a leap year
    ],
)
def test_impossible_date_names_the_date(monkeypatch, phrase, shown):
    result = add_at(monkeypatch, THURSDAY, phrase)

    assert shown in result["message"]


def test_morning_or_evening_question(monkeypatch):
    result = add_at(monkeypatch, THURSDAY, "friday 5:30")

    assert "am or pm" in result["message"]


# ---------- a day name with the date, the way most outlines write it ----------


@pytest.mark.parametrize(
    "phrase, expected",
    [
        ("fri 20 nov", "2026-11-20"),
        ("friday 20 nov 5pm", "2026-11-20 17:00"),
        ("Friday, 20 November 2026", "2026-11-20"),
        ("fri 20th nov 5pm", "2026-11-20 17:00"),
        ("fri 20/11/2026", "2026-11-20"),
        ("sun 2 may 2027 11:59pm", "2027-05-02 23:59"),
        ("fri nov 20", "2026-11-20"),
        ("Friday, November 20, 2026 at 5:00 PM", "2026-11-20 17:00"),
    ],
)
def test_a_day_name_before_the_date(monkeypatch, phrase, expected):
    assert saved_date(monkeypatch, THURSDAY, phrase) == expected


@pytest.mark.parametrize("phrase", ["sat 20 nov", "sat nov 20"])
def test_a_day_name_that_does_not_match_the_date_is_refused(monkeypatch, deadlines_file, phrase):
    result = add_at(monkeypatch, THURSDAY, phrase)

    assert result == {"status": "error", "message": "20 Nov 2026 is a Friday, not a Saturday. Please check the day and the date."}
    assert not deadlines_file.exists()


# ---------- a date in numbers is read day first ----------


def test_a_month_first_date_in_numbers_is_refused_with_how_to_write_it(monkeypatch, deadlines_file):
    result = add_at(monkeypatch, THURSDAY, "11/20/2026")

    assert result == {
        "status": "error",
        "message": "Groot reads 11/20/2026 day first, and there's no month 20. For 20 November, write 20 nov 2026.",
    }
    assert not deadlines_file.exists()


@pytest.mark.parametrize("phrase", ["2/30", "31/11", "20/11/2359"])
def test_other_impossible_dates_in_numbers_keep_their_message(monkeypatch, phrase):
    # 2/30 is not 30 February either way, and a year that looks like a time is said first
    assert "day first" not in add_at(monkeypatch, THURSDAY, phrase)["message"]


def test_a_date_the_student_types_in_numbers_is_read_day_first_without_a_note(monkeypatch):
    # A student who types 5/11 means 5 November, so only a chatbot's answer gets the note (see test_paste.py)
    result = add_at(monkeypatch, THURSDAY, "11/12/2026 5pm")
    assert result["deadline"]["due_date"] == "2026-12-11 17:00"
    assert result["message"].startswith("Saved 'Task', due Friday 11 Dec 2026, 5:00 PM.")
    assert "day first" not in result["message"]

    result = tools.edit_deadline("Task", new_due_date="3/4/2027")
    assert result["deadline"]["due_date"] == "2027-04-03"
    assert "day first" not in result["message"]


def test_the_note_for_a_date_in_numbers_that_reads_two_ways():
    assert tools._day_first_note("11/12/2026 5pm", "2026-12-11 17:00") == (
        " Groot read 11/12/2026 day first, as 11 December, so check this date. For 12 November, write 12 nov 2026."
    )
    assert tools._day_first_note("due 3/4", "2027-04-03") == (
        " Groot read 3/4 day first, as 3 April, so check this date. For 4 March, write 4 mar."
    )


@pytest.mark.parametrize("phrase", ["20/11", "5/5/2027", "fri 4/12/2026", "nov 20", "2026-12-11", "week 5", None])
def test_a_date_that_reads_one_way_has_no_note(phrase):
    assert tools._day_first_note(phrase, "2026-12-04") == ""


# ---------- a year that is really a time ----------


@pytest.mark.parametrize(
    "phrase, message",
    [
        # Singapore's outlines write 11:59 PM as 2359, which used to be saved as the year 2359
        ("20 nov 2359", "Groot can't use 2359 as the year. If it's the time 11:59pm, write it like that."),
        ("20/11/1830", "Groot can't use 1830 as the year. If it's the time 6:30pm, write it like that."),
        ("20 nov 0900", "Groot can't use 0900 as the year. If it's the time 9:00am, write it like that."),
        ("20 nov 2099", "Groot can't use 2099 as the year. Please check the date."),  # 20:99 is not a time
    ],
)
def test_a_year_that_looks_like_a_time_is_refused(monkeypatch, phrase, message, deadlines_file):
    assert add_at(monkeypatch, THURSDAY, phrase) == {"status": "error", "message": message}
    assert not deadlines_file.exists()


def test_a_year_up_to_five_years_ahead_is_used(monkeypatch):
    assert tools.MAX_YEARS_AHEAD == 5
    assert saved_date(monkeypatch, THURSDAY, "20 nov 2031") == "2031-11-20"


def test_a_recent_past_year_still_says_it_has_passed(monkeypatch):
    assert "already in the past" in add_at(monkeypatch, THURSDAY, "1 nov 2019")["message"]


# ---------- the success message echoes the date ----------


@pytest.mark.parametrize(
    "phrase, shown",
    [
        ("next friday 5pm", "Friday 13 Nov 2026, 5:00 PM"),
        ("20 nov", "Friday 20 Nov 2026, 11:59 PM"),
        ("tomorrow 12am", "Friday 6 Nov 2026, 12:00 AM"),
        ("noon", "Thursday 5 Nov 2026, 12:00 PM"),
        ("2026-12-01 09:05", "Tuesday 1 Dec 2026, 9:05 AM"),
    ],
)
def test_success_message_shows_the_date_in_full(monkeypatch, phrase, shown):
    result = add_at(monkeypatch, THURSDAY, phrase)

    assert result["message"] == f"Saved 'Task', due {shown}."


# ---------- the old task 1 formats and files still work ----------


@pytest.mark.parametrize(
    "typed, saved",
    [
        ("2026-11-20", "2026-11-20"),
        ("2026-11-20 14:30", "2026-11-20 14:30"),
        ("  2026-11-20  ", "2026-11-20"),
        ("2026-11-05", "2026-11-05"),  # today, due at 23:59
    ],
)
def test_iso_dates_are_saved_exactly_as_before(monkeypatch, typed, saved):
    assert saved_date(monkeypatch, THURSDAY, typed) == saved


def test_old_deadlines_file_still_loads(monkeypatch, deadlines_file):
    old = [
        {"title": "Essay", "due_date": "2026-11-20", "subject": "Writing", "done": False},
        {"title": "Exam", "due_date": "2026-11-10 09:00", "subject": "", "done": False},
        {"title": "Quiz", "due_date": "2026-10-01", "subject": "", "done": True},
    ]
    deadlines_file.write_text(json.dumps(old, indent=2), encoding="utf-8")
    monkeypatch.setattr(tools, "_now", lambda: THURSDAY)

    assert [d["title"] for d in tools.list_deadlines()["deadlines"]] == ["Quiz", "Exam", "Essay"]
    assert tools.next_deadline()["deadline"]["title"] == "Exam"

    # Adding a new one keeps the old ones exactly as they were
    assert tools.add_deadline("Lab", "next friday 5pm")["status"] == "success"
    saved = json.loads(deadlines_file.read_text(encoding="utf-8"))
    assert saved[:3] == old
    assert saved[3]["due_date"] == "2026-11-13 17:00"


# ---------- the real clock ----------


def test_now_is_local_time_without_a_timezone():
    now = tools._now()
    sydney = datetime.now(ZoneInfo("Australia/Sydney")).replace(tzinfo=None)

    assert now.tzinfo is None
    assert abs(now - sydney) < timedelta(seconds=5)
