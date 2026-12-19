"""Tests for "Add many at once": pasting a list of deadlines, one per line (deadline_agent/paste.py).

No API key and no internet needed. The clock is frozen at Thursday 5 Nov 2026, 10:00 AM.
"""

import html
import re
from datetime import date, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from deadline_agent import calendars, paste, tools
from web import app as web_app

NOW = datetime(2026, 11, 5, 10, 0)
ORIGIN = "http://127.0.0.1:8000"


@pytest.fixture(autouse=True)
def deadlines_file(tmp_path, monkeypatch):
    path = tmp_path / "deadlines.json"
    monkeypatch.setenv("DEADLINES_FILE", str(path))
    monkeypatch.setattr(tools, "_now", lambda: NOW)
    return path


def titles():
    return [deadline["title"] for deadline in tools.list_deadlines()["deadlines"]]


def rows(text):
    return [(row["title"], row["due"], row["subject"], row["ok"]) for row in paste.check(text)["rows"]]


# ---------- how a line is read ----------


@pytest.mark.parametrize(
    "line, expected",
    [
        ("Quiz 1, friday 5pm, Statistics", ("Quiz 1", "Friday 6 Nov 2026, 5:00 PM", "Statistics", True)),
        ("Essay | 20 dec | Academic Writing", ("Essay", "Sunday 20 Dec 2026, 11:59 PM", "Academic Writing", True)),
        ("Essay; 20 dec", ("Essay", "Sunday 20 Dec 2026, 11:59 PM", "", True)),
        ("Essay\t20 dec\tAcademic Writing", ("Essay", "Sunday 20 Dec 2026, 11:59 PM", "Academic Writing", True)),  # a spreadsheet
        ("Lab report due wednesday 9am", ("Lab report", "Wednesday 11 Nov 2026, 9:00 AM", "", True)),
        ("Lab report by wednesday 9am for Biology", ("Lab report", "Wednesday 11 Nov 2026, 9:00 AM", "Biology", True)),
        ("Essay - 20 dec", ("Essay", "Sunday 20 Dec 2026, 11:59 PM", "", True)),
        # The date itself holds a comma: the longest run of parts that is a date wins
        ("Quiz 2, 20 nov, 5pm, Statistics", ("Quiz 2", "Friday 20 Nov 2026, 5:00 PM", "Statistics", True)),
        # A dash in the title stays there, because the comma is tried first
        ("Lab 2 - Circuits, 20 nov", ("Lab 2 - Circuits", "Friday 20 Nov 2026, 11:59 PM", "", True)),
        # Bullets and numbers at the start are ignored
        ("- Quiz 3, 20 nov", ("Quiz 3", "Friday 20 Nov 2026, 11:59 PM", "", True)),
        ("• Quiz 3, 20 nov", ("Quiz 3", "Friday 20 Nov 2026, 11:59 PM", "", True)),
        ("12. Quiz 3, 20 nov", ("Quiz 3", "Friday 20 Nov 2026, 11:59 PM", "", True)),
        ("3) Quiz 3, 20 nov", ("Quiz 3", "Friday 20 Nov 2026, 11:59 PM", "", True)),
    ],
)
def test_each_way_of_writing_a_line(line, expected):
    assert rows(line) == [expected]


def test_week_numbers_work_with_a_chosen_session():
    tools.choose_session("NUS_AY2627_S2")
    [row] = paste.check("Lab, friday week 7 5pm, CS1010S")["rows"]
    assert row["due"] == "Friday 5 Mar 2027, 5:00 PM" and row["ok"]
    assert row["message"] == "That's week 7 of NUS AY2026/27 Semester 2 (Jan to May 2027)."


# ---------- lines that cannot be added ----------


def test_problems_are_explained_and_nothing_is_saved():
    tools.add_deadline("Old quiz", "20 nov")
    text = "\n".join(
        [
            "Title, Due, Subject",  # a header row copied from a spreadsheet
            "Old quiz, 21 nov",  # already saved
            "Essay, 20 dec",
            "essay, 21 dec",  # the same title twice in the list
            "Just some words",  # no separator and no "due"
            "Reflection, week 5",  # week numbers but no session chosen
            "Late, 1 nov 2026",  # in the past
        ]
    )
    result = paste.check(text)
    assert result["message"] == "1 of 7 lines are ready. Fix the others, or add the ready ones now."
    messages = [row["message"] for row in result["rows"]]
    assert messages[0].startswith("I couldn't work out a date from 'Due'.")
    assert messages[1] == "You already have a deadline called 'Old quiz'."
    assert messages[2] == "" and result["rows"][2]["ok"]
    assert messages[3] == "'essay' is in this list twice."
    assert messages[4] == paste.NO_SPLIT
    assert messages[5].startswith("To use week numbers like 'week 7', first choose your university")
    assert "already in the past" in messages[6]
    assert titles() == ["Old quiz"]  # checking never saves


@pytest.mark.parametrize("text", ["", "   \n\n ", None, 42, ["Quiz, friday"], "```\n```", "|---|---|", "---\n***"])
def test_nothing_pasted(text):
    assert paste.check(text) == {"status": "error", "message": "Paste your deadlines first, one per line.", "rows": []}


def test_too_many_lines():
    text = "\n".join(f"Quiz {n}, 20 dec" for n in range(paste.MAX_LINES + 1))
    assert paste.check(text)["message"] == "Paste up to 100 lines at a time."


def test_a_very_long_line():
    [row] = paste.check("Quiz, 20 dec, " + "x" * 400)["rows"]
    assert not row["ok"] and row["message"] == "This line is longer than 300 characters."


# ---------- a chatbot's answer to PROMPT ----------


def test_the_prompts_examples_are_understood():
    # The examples themselves are never added (see below), so here they get a real subject code
    tools.choose_session("NUS_AY2627_S2")
    examples = [line.replace("ABC123", "BIO1001") for line in paste.PROMPT.splitlines() if line.startswith("ABC123")]
    result = paste.check("\n".join(examples))
    assert [(row["title"], row["due"], row["subject"], row["ok"]) for row in result["rows"]] == [
        ("BIO1001 Quiz 1", "Friday 29 Jan 2027, 5:00 PM", "Biology", True),
        ("BIO1001 Essay", "Saturday 20 Nov 2027, 11:59 PM", "Biology", True),
        ("BIO1001 Lab test", "", "Biology", False),
        ("BIO1001 Final exam", "", "Biology", False),
    ]
    assert result["rows"][2]["message"].startswith("Which day of week 10 is it due?")
    assert result["rows"][3]["message"] == paste.NO_DATE_HELP


def test_no_date_asks_the_student_to_look_it_up():
    [row] = paste.check("BIO1001 Final exam | No date | Biology")["rows"]
    assert (row["title"], row["subject"], row["ok"]) == ("BIO1001 Final exam", "Biology", False)
    assert row["message"] == "The outline gives no date. Look it up, then pick it below or type it in the box instead of 'no date'."


def test_a_code_block_or_a_whole_copied_chat_gives_only_the_answer():
    answer = "```text\nBIO1001 Quiz 1 | 20 nov 5pm | Biology\nBIO1001 Essay | 20 dec | Biology\n```"
    expected = [
        ("BIO1001 Quiz 1", "Friday 20 Nov 2026, 5:00 PM", "Biology", True),
        ("BIO1001 Essay", "Sunday 20 Dec 2026, 11:59 PM", "Biology", True),
    ]
    assert rows(answer) == expected
    # The prompt's own lines are left out, so its made-up examples are never added
    assert rows(paste.PROMPT + "\n\n" + answer) == expected


def test_the_prompt_pasted_by_mistake_says_so():
    assert paste.check(paste.PROMPT) == {"status": "error", "message": paste.ONLY_THE_PROMPT, "rows": []}
    assert paste.add(paste.PROMPT)["rows"] == [] and titles() == []


def test_a_table_from_a_chatbot():
    result = paste.check("| Title | When | Subject |\n|---|---|---|\n| BIO1001 Quiz 1 | 20 nov 5pm | Biology |")
    assert len(result["rows"]) == 2  # the |---| line is left out
    heading, quiz = result["rows"]
    assert not heading["ok"]
    assert (quiz["title"], quiz["due"], quiz["subject"], quiz["ok"]) == ("BIO1001 Quiz 1", "Friday 20 Nov 2026, 5:00 PM", "Biology", True)


# The first seven are what Claude and Gemini really wrote around their lists on 19 Dec 2026. Groot offered the first two
# as deadlines. The last three are made up.
COMMENTS = [
    "I read the presentation date, 07/05/2027, as day/month (7 May), which fits an Autumn session.",
    "I read the presentation date, 07/05/2027, as day/month (7 May).",
    "Here's your list:",
    "The presentation date was written as 07/05/2027. I read it as 7 May 2027 since the rest of the outline uses day first "
    "dates and Australian outlines do the same. If your outline actually means 5 July, change that line.",
    "Confidence: 95%. The only small doubt is the day and month order on that one presentation date.",
    "**Confidence level:** High (10/10). Every line matches the provided subject outline and follows each formatting rule.",
    "- **Joining a team:** required by the end of week 4. If you miss this, you may be refused Tasks 2 and 3 and fail the subject.",
    "**The quiz is due 20 nov 2027.**",
    "(The essay is due 20 dec 2027.)",
    "The essay, 20 dec 2027, is worth 30%. " + "It is a long comment. " * 20,  # longer than a line may be
]


@pytest.mark.parametrize("comment", COMMENTS)
def test_a_chatbots_comment_is_never_a_deadline(comment):
    text = f"```\nCOMP1010 Quiz 1 | 20 nov 5pm | Programming\nCOMP1010 Essay | 20 dec | Programming\n```\n\n{comment}"
    result = paste.check(text)
    assert result["message"] == "All 2 lines look good. Check the dates, then add them."
    quiz, essay, row = result["rows"]
    assert quiz["ok"] and essay["ok"] and not quiz["comment"] and not essay["comment"]
    assert (row["ok"], row["comment"], row["title"], row["due"], row["message"]) == (False, True, "", "", paste.A_COMMENT)
    assert paste.add(text)["message"] == "Added 2 deadlines." and titles() == ["COMP1010 Quiz 1", "COMP1010 Essay"]


def test_comments_are_not_counted_with_the_lines_to_fix():
    text = "Here's your list:\nQuiz | 20 nov | Biology\nExam | no date | Biology\nThe exam has no date, so check Canvas."
    assert paste.check(text)["message"] == "1 of 2 lines are ready. Fix the others, or add the ready ones now."
    assert paste.add(text)["message"] == "Added 1 of 2 lines."


def test_typed_lines_in_a_chatbots_list_are_still_deadlines():
    text = "Quiz 1 | 20 nov 5pm | Biology\nEssay, 20 dec, Biology\nLab report due 18 dec for Biology"
    assert [(row["title"], row["ok"], row["comment"]) for row in paste.check(text)["rows"]] == [
        ("Quiz 1", True, False),
        ("Essay", True, False),
        ("Lab report", True, False),
    ]


def test_a_typed_list_has_no_comments():
    # With no | anywhere, a full stop is only how the student types
    [row] = paste.check("Essay, 20 dec.")["rows"]
    assert row["title"] == "Essay" and not row["comment"]


def test_home_js_takes_comments_out_of_the_box_after_adding():
    # Alone in the box, with no | line around it, a comment would look typed
    script = (web_app.STATIC_DIR / "home.js").read_text(encoding="utf-8")
    assert "filter((row) => !row.ok && !row.comment)" in script


def test_a_day_name_with_the_date_as_chatbots_write_it():
    assert rows("Web 1 | sun 2 may 2027 11:59pm | Web Systems") == [("Web 1", "Sunday 2 May 2027, 11:59 PM", "Web Systems", True)]
    [row] = paste.check("Web 2 | fri 2 may 2027 | Web Systems")["rows"]
    assert not row["ok"] and row["message"] == "2 May 2027 is a Sunday, not a Friday. Please check the day and the date."


def test_a_year_that_is_a_time_stays_on_its_line():
    # The date has a problem, so "2359" stays with it instead of becoming the subject
    [row] = paste.check("Essay, 20 Nov, 2359")["rows"]
    assert (row["title"], row["subject"], row["ok"]) == ("Essay", "", False)
    assert row["message"] == "Groot can't use 2359 as the year. If it's the time 11:59pm, write it like that."


# ---------- dates that may not be the ones meant ----------


def test_a_day_or_a_time_with_no_week_or_date_is_pointed_out():
    result = paste.check("Poster | thursday 2pm | Biology\nQuiz | 5pm | Biology\nEssay | 20 dec | Biology")
    assert result["message"] == "All 3 lines can be added, but check the 2 dates pointed out below first."
    assert [row["ok"] for row in result["rows"]] == [True, True, True]
    assert [row["doubt"] for row in result["rows"]] == [True, True, False]
    assert result["rows"][0]["message"] == "There's no week or date here, so Groot used the next Thursday. Check this date."
    assert result["rows"][1]["message"] == "There's no week or date here, so Groot used today. Check this date."


def test_a_date_outside_the_chosen_session_is_pointed_out():
    tools.choose_session("NUS_AY2627_S2")  # 11 Jan to May 2027
    result = paste.check("Essay | 20 dec | Biology\nLab | 20 jun 2027 | Biology\nQuiz | 20 feb 2027 | Biology")
    assert [row["message"] for row in result["rows"]] == [
        "That's before week 1 of NUS AY2026/27 Semester 2 (Jan to May 2027), so check this date.",
        "That's after NUS AY2026/27 Semester 2 (Jan to May 2027) ends, so check this date.",
        "",
    ]
    assert [row["doubt"] for row in result["rows"]] == [True, True, False]


def test_a_list_the_student_typed_gets_no_extra_notes():
    # Only a chatbot's answer, with | between the parts, is checked like that
    tools.choose_session("NUS_AY2627_S2")
    result = paste.check("Quiz 1, friday 5pm\nEssay, 20 dec")
    assert [(row["ok"], row["message"], row["doubt"]) for row in result["rows"]] == [(True, "", False), (True, "", False)]
    assert result["message"] == "All 2 lines look good. Check the dates, then add them."


def test_a_session_the_student_described_has_no_known_end():
    tools.choose_session(calendars.custom_code(date(2027, 3, 1), 12))
    messages = [row["message"] for row in paste.check("Essay | 20 dec 2027 | Biology\nQuiz | 20 feb 2027 | Biology")["rows"]]
    assert messages == ["", "That's before week 1 of your session, so check this date."]


def test_a_pointed_out_date_keeps_its_note_after_adding():
    result = paste.add("Poster | thursday 2pm | Biology\nEssay | 20 dec | Biology")
    assert result["rows"][0]["message"] == (
        "Saved 'Poster', due Thursday 12 Nov 2026, 2:00 PM."
        " There's no week or date here, so Groot used the next Thursday. Check this date."
    )
    assert [row["doubt"] for row in result["rows"]] == [True, False]


def test_a_chatbots_month_first_dates_are_read():
    result = paste.check("BIO101 Essay | Nov 20, 2027 | Biology\nBIO101 Quiz | Friday, November 19, 2027, 5pm | Biology")
    assert [(row["ok"], row["due"], row["subject"], row["doubt"]) for row in result["rows"]] == [
        (True, "Saturday 20 Nov 2027, 11:59 PM", "Biology", False),
        (True, "Friday 19 Nov 2027, 5:00 PM", "Biology", False),
    ]


def test_a_date_in_numbers_that_reads_two_ways_is_pointed_out_once():
    [row] = paste.check("BIO101 Lab | 11/12/2027 | Biology")["rows"]
    assert row["ok"] and row["doubt"] and row["due"] == "Saturday 11 Dec 2027, 11:59 PM"
    assert row["message"] == "Groot read 11/12/2027 day first, as 11 December, so check this date. For 12 November, write 12 nov 2027."
    [row] = paste.add("BIO101 Lab | 11/12/2027 | Biology")["rows"]
    assert row["doubt"] and row["message"].count("day first") == 1


def test_a_date_in_numbers_in_a_typed_list_has_no_note():
    # Lines with no | are the student's own, and 5/11 means 5 November to them
    [row] = paste.check("Lab, 5/11/2027, Biology")["rows"]
    assert row["ok"] and not row["doubt"] and row["message"] == ""
    assert row["due"] == "Friday 5 Nov 2027, 11:59 PM"


def test_a_week_note_is_not_said_twice_after_adding():
    tools.choose_session("UNSW_T1_2027")
    [row] = paste.add("Lab | friday week 6 | Biology")["rows"]  # UNSW's flexibility week, and Good Friday
    assert row["doubt"] and row["message"].count("flexibility week") == 1


# ---------- adding ----------


def test_add_saves_only_the_ready_lines_and_says_what_happened():
    result = paste.add("Quiz 1, friday 5pm, Statistics\nNo date here\nEssay, 20 dec")
    assert result["message"] == "Added 2 of 3 lines."
    assert [row["ok"] for row in result["rows"]] == [True, False, True]
    assert result["rows"][0]["message"] == "Saved 'Quiz 1', due Friday 6 Nov 2026, 5:00 PM."
    assert titles() == ["Quiz 1", "Essay"]
    saved = tools.list_deadlines()["deadlines"][0]
    assert saved["subject"] == "Statistics" and saved["due_date"] == "2026-11-06 17:00"


def test_add_refuses_sensitive_details_like_one_at_a_time_does():
    result = paste.add("Pay 4111 1111 1111 1111, friday")  # a test card number
    assert result["status"] == "error" and not result["rows"][0]["ok"]
    assert titles() == []


def test_adding_everything_says_so():
    assert paste.add("Quiz 1, friday 5pm\nEssay, 20 dec")["message"] == "Added 2 deadlines."


# ---------- the home page route ----------


@pytest.fixture
def client():
    app = FastAPI()
    web_app.add_groot(app)
    return TestClient(app, base_url=ORIGIN, headers={"Origin": ORIGIN})


def test_the_route_checks_then_adds(client):
    checked = client.post("/groot/api/paste", json={"text": "Quiz 1, friday 5pm"}).json()
    assert checked["rows"][0]["ok"] and titles() == []
    added = client.post("/groot/api/paste", json={"text": "Quiz 1, friday 5pm", "save": True}).json()
    assert added["message"] == "Added 1 deadline." and titles() == ["Quiz 1"]


def test_only_a_real_true_adds(client):
    client.post("/groot/api/paste", json={"text": "Quiz 1, friday 5pm", "save": "yes"})
    assert titles() == []


def test_the_page_has_the_paste_box(client):
    page = client.get("/groot").text
    assert '<details id="paste-box" class="paste-box">' in page
    assert '<textarea id="paste-text" name="text" rows="6" spellcheck="false" aria-describedby="paste-hint"></textarea>' in page


def test_the_paste_box_shows_the_prompt_to_copy(client):
    page = client.get("/groot").text
    box = page[page.index('<details id="paste-box"'):page.index('<form id="paste-form" novalidate>')]
    assert '<button type="button" id="copy-prompt-button" class="secondary">Copy this prompt</button>' in box
    assert '<p id="copy-prompt-message" class="message" role="status"></p>' in box
    shown = re.search(r'<pre id="prompt-text">(.*?)</pre>', box, re.S)[1]
    assert html.unescape(shown) == paste.PROMPT  # exactly what the button copies
    assert 'id="outline-link"' not in page  # the laptop version has "Import from outlines" instead


def test_home_js_copies_the_prompt_or_selects_it():
    script = (web_app.STATIC_DIR / "home.js").read_text(encoding="utf-8")
    assert "navigator.clipboard.writeText(promptText.textContent)" in script
    assert "getSelection().selectAllChildren(promptText)" in script  # when the browser refuses
    assert 'document.getElementById("outline-link")?.addEventListener("click"' in script
