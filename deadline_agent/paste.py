"""Add many deadlines at once from a pasted list, one deadline per line.

Each line is a title and when it is due, and the subject if the student
likes, for example:

    Quiz 1, friday week 3 5pm, Statistics
    Essay | 20 dec | Academic Writing
    Lab report due wednesday 9am for Biology

Columns copied from a spreadsheet (which arrive separated by tabs) work too,
and bullets or numbers at the start of a line are ignored. No AI is used:
each date goes through the same rules as adding one deadline (tools.py).
A student who has an outline can ask any AI chatbot to write the list, with
PROMPT, and paste its answer here.

check() shows how every line was understood, and nothing is saved until
add() is called with the same text. Only the Python standard library is
used, so this also runs on Groot's website (web/browser.py).
"""

import re

from . import calendars, tools

MAX_LINES = 100  # a whole semester fits easily
MAX_LINE_LENGTH = 300

# What can separate the title, the date and the subject, in the order they are tried.
# A comma comes before the dashes, so a title like "Lab 2 - Circuits, friday 5pm" keeps its dash.
SEPARATORS = ["\t", "|", ";", ",", " — ", " – ", " - "]

# A bullet or a number at the start of a line, like "- ", "• ", "3. " or "3) "
BULLET = re.compile(r"^\s*(?:[-*•]|\d{1,3}[.)])\s+")

# A line with no separator: "Essay due 20 dec" or "Lab report by friday 9am for Biology"
DUE_WORDS = re.compile(r"(?P<title>.+?)\s+(?:due|by)\s+(?P<when>.+?)(?:\s+for\s+(?P<subject>.+))?", re.IGNORECASE)

NO_SPLIT = (
    "Groot couldn't tell where the title ends. Put a comma between the title and the date, like 'Quiz 1, friday 5pm'."
)

# What "Copy this prompt" copies (PASTE_BOX in web/pages.py). The student gives it to an AI chatbot with their
# outline, then pastes the answer into "Add many at once".
# - Every assessment stays in the list, even one with no date. Many outlines leave the dates to Canvas (22 of the
#   28 assessments in eval/'s five UTS outlines have no date or week), and one left out would look like it does not
#   exist. check() then says what each line still needs.
# - The chatbot never turns a week into a date. Groot does that, because it knows each university's breaks.
# - Each title starts with the subject code, like an imported one, because two subjects can both have a "Quiz 1".
# - A part marked on its own gets its own line: without rule 6, gemini-3.6-flash and 3.8-flash merged 31265's
#   draft (5%) into its final report (20%), so the draft's deadline would be missed.
# - A code block keeps one deadline per line, and most chatbots put a Copy button on it.
PROMPT = """\
Read the subject outline I've added and list every assessment in it, so I can paste the list into my deadline tracker.

Put the list in one code block, one assessment per line: title | when it's due | subject name. Like this:

ABC123 Quiz 1 | friday week 3 5pm | Biology
ABC123 Essay | 20 nov 2027 11:59pm | Biology
ABC123 Lab test | week 10 | Biology
ABC123 Final exam | no date | Biology

Rules:
1. List every assessment, even one with no date. Start each title with the subject code, keep it short, and make every title different.
2. If the outline gives a date, write it like 20 nov 2027. If it gives a week instead, keep the week number, like thursday week 10 2pm. Never write a day without its week or date, and never work out a date yourself.
3. Write times like 5pm or 11:59pm. Leave out a time the outline doesn't give.
4. If it gives a week but no day, write only the week, like week 10. If it gives no date or week, or only something like "exam period", "end of semester" or "ongoing", write no date.
5. For something that repeats, like a weekly quiz, write one line for each week, like friday week 4 5pm, then friday week 5 5pm.
6. If an assessment has parts that are marked separately, like a draft and a final version, write one line for each part.
7. Use only what the outline says. Never guess a day, a week or a time.
8. If I haven't added an outline, ask me for it."""

# What PROMPT tells the chatbot to write when the outline does not say when something is due
NO_DATE = "no date"
NO_DATE_HELP = "The outline gives no date. Look it up, then pick it below or type it in the box instead of 'no date'."

# In the note of every line that can be added but looks wrong. tools._week_note and tools._day_first_note use the same words.
CHECK_THIS_DATE = "check this date"

# The end of a sentence: . ! ? or : and any closing quote, bracket or bold mark after it
SENTENCE_END = re.compile(r"[.!?:][\"'”’)\]*_]*$")

A_COMMENT = (
    "Groot left this line out because it looks like the chatbot's comment. "
    "If it's a deadline, write it like Quiz 1 | 20 nov | Biology."
)

NOTHING_PASTED = "Paste your deadlines first, one per line."

# The prompt itself pasted here instead of the chatbot's answer
ONLY_THE_PROMPT = "That's the prompt. Paste it into an AI chatbot with your outline, then paste the chatbot's answer here."


def _tidy(line: str) -> str:
    """The line without its bullet or number, or the | at each end of a table row."""
    return BULLET.sub("", line).strip("| \t")


# So a student who copies the whole chat never adds the prompt's made-up examples
_PROMPT_LINES = {_tidy(line) for line in PROMPT.splitlines()}


def _lines(text: str) -> list[str]:
    """The pasted lines, tidied. It leaves out the lines of a copied chat that are not deadlines: PROMPT's own
    lines, the ``` marks around a code block, and any line with no letters or numbers, like a table's |---|---|."""
    lines = (_tidy(line) for line in text.splitlines())
    return [line for line in lines if re.search(r"\w", line) and not line.startswith("```") and line not in _PROMPT_LINES]


def _is_a_comment(line: str, lines: list[str]) -> bool:
    """True if this line is the chatbot talking about its list, like "I read 07/05/2027, as 7 May."

    Such a sentence can hold a date, so it could be saved as a deadline. PROMPT
    asks for | between the parts, so when other lines have one, a line with no |
    that ends like a sentence is a comment. Both signs are needed: a student can
    type "Quiz 1, friday 5pm" into the same list, and "Use this date" puts a |
    into one line of a list typed with commas.
    """
    return "|" not in line and bool(SENTENCE_END.search(line)) and any("|" in other for other in lines)


def _is_a_date(when: str, now) -> bool:
    """True if Groot knows these words as a date, even one with a problem, so the row can say what the problem is."""
    try:
        tools._understand_due_date(when, now)
    except tools.DateProblem:
        return True
    except ValueError:
        return False
    return True


def _split(line: str, now) -> tuple[str, str, str] | None:
    """The title, the date words and the subject in one line, or None if Groot cannot tell them apart.

    A date can contain the separator too, like "20 nov, 5pm", so after the
    title Groot takes the longest run of parts that is a date, and what is
    left is the subject. If no run is a date, the first part is taken as
    one, so the row says what is wrong with it.
    """
    for separator in SEPARATORS:
        if separator in line:
            title, *rest = [part.strip() for part in line.split(separator)]
            rest = [part for part in rest if part]
            if not title or not rest:
                return None
            for count in range(len(rest), 0, -1):
                when = " ".join(rest[:count])
                if _is_a_date(when, now):
                    return title, when, ", ".join(rest[count:])
            return title, rest[0], ", ".join(rest[1:])
    match = DUE_WORDS.fullmatch(line)
    if match:
        return match["title"].strip(), match["when"].strip(), (match["subject"] or "").strip()
    return None


def _date_note(when: str, saved: str, from_chatbot: bool) -> str:
    """What to tell the student about a date that works: its week, or why it may not be the date they mean.

    A chatbot can drop the week from "Thursday of week 10" or get the year
    wrong, and the line would still be a real date. So in a chatbot's answer,
    a date with only a day or a time in it, a date in numbers that reads two
    ways (like 11/12, which is November 12 in the US), or a date outside the
    chosen session is pointed out. In a list the student typed, "friday 5pm"
    and "5/11" mean what they say.
    """
    note = tools._week_note(when, saved).strip()
    if note or not from_chatbot:
        return note
    note = tools._day_first_note(when, saved).strip()
    if note:
        return note
    day = tools._parse_due_date(saved)
    words = " ".join(word for word in when.lower().replace(",", " ").split() if word not in tools.FILLER_WORDS)
    try:
        _, words = tools._split_time(words)
    except ValueError:
        return ""
    words = words.strip()
    if not words or words in tools.WEEKDAYS:
        taken = f"the next {tools.WEEKDAY_NAMES[day.weekday()].title()}" if words else "today"
        return f"There's no week or date here, so Groot used {taken}. {CHECK_THIS_DATE[0].upper()}{CHECK_THIS_DATE[1:]}."
    session = tools._chosen_session()
    if session is None:
        return ""
    where = calendars.where_is(session, day.date())
    if calendars.is_custom(session):  # its end, after the exams, is not known
        return f"That's before week 1 of your session, so {CHECK_THIS_DATE}." if where == "before week 1" else ""
    name = f"{calendars.university_name(session)} {calendars.session_info(session)['name']}"
    if where == "before week 1":
        return f"That's before week 1 of {name}, so {CHECK_THIS_DATE}."
    if where == "after the session":
        return f"That's after {name} ends, so {CHECK_THIS_DATE}."
    return ""


def check(text) -> dict:
    """How each line of the pasted text would be added, without saving anything.

    Returns "status", a "message" and "rows". Each row has the line number,
    "title", "subject", "due" (the full date, or "" when it is not clear),
    "ok" (True when the line can be added), a "message" for a line with a
    problem or a note, "doubt" (True when it can be added but its note says to
    check the date), and "comment" (True for a chatbot's comment, which is
    never added and not counted in the message).
    """
    if not isinstance(text, str) or not text.strip():
        return {"status": "error", "message": NOTHING_PASTED, "rows": []}
    lines = _lines(text)
    if not lines:
        has_prompt = any(line in _PROMPT_LINES for line in map(_tidy, text.splitlines()) if line)
        return {"status": "error", "message": ONLY_THE_PROMPT if has_prompt else NOTHING_PASTED, "rows": []}
    if len(lines) > MAX_LINES:
        return {"status": "error", "message": f"Paste up to {MAX_LINES} lines at a time.", "rows": []}

    now = tools._now()
    with tools._file_lock:
        saved_titles = {tools._title_key(deadline["title"]) for deadline in tools._load_deadlines()}
    seen = set()
    rows = []
    for number, line in enumerate(lines, 1):
        row = {"line": number, "text": line, "title": "", "subject": "", "due": "", "ok": False, "message": "", "doubt": False, "comment": False}
        rows.append(row)
        if _is_a_comment(line, lines):
            row["comment"] = True
            row["message"] = A_COMMENT
            continue
        if len(line) > MAX_LINE_LENGTH:
            row["message"] = f"This line is longer than {MAX_LINE_LENGTH} characters."
            continue
        parts = _split(line, now)
        if parts is None:
            row["message"] = NO_SPLIT
            continue
        row["title"], when, row["subject"] = parts
        if when.lower() == NO_DATE:
            row["message"] = NO_DATE_HELP
            continue
        try:
            saved = tools._understand_due_date(when, now)
        except ValueError as error:
            row["message"] = str(error)
            continue
        row["due"] = tools._friendly(tools._parse_due_date(saved))
        key = tools._title_key(row["title"])
        if key in saved_titles:
            row["message"] = f"You already have a deadline called '{row['title']}'."
        elif key in seen:
            row["message"] = f"'{row['title']}' is in this list twice."
        else:
            seen.add(key)
            row["ok"] = True
            # Its week, a quiet week, a holiday, or a date that looks wrong. PROMPT asks for | between the parts.
            row["message"] = _date_note(when, saved, from_chatbot="|" in line)
            row["doubt"] = CHECK_THIS_DATE in row["message"].lower()

    ready = sum(row["ok"] for row in rows)
    doubts = sum(row["doubt"] for row in rows)
    total = _count(rows)
    if ready == total and doubts:
        message = f"All {tools._plural(ready, 'line')} can be added, but check the {tools._plural(doubts, 'date')} pointed out below first."
    elif ready == total:
        message = f"All {tools._plural(ready, 'line')} look good. Check the dates, then add them."
    elif ready:
        message = f"{ready} of {total} lines are ready. Fix the others, or add the ready ones now."
    else:
        message = "None of these lines can be added yet. Each one says why."
    return {"status": "success" if ready else "error", "message": message, "rows": rows}


def _count(rows: list[dict]) -> int:
    """How many rows are meant to be deadlines, so without a chatbot's comments."""
    return sum(not row["comment"] for row in rows)


def add(text) -> dict:
    """Add every line of the pasted text that check() says is ready, and say what happened to each line.

    The text is checked again here, so nothing that has changed since the
    preview can slip through. Each ready line is saved with
    tools.add_deadline, which also refuses sensitive details. A line whose
    date check() pointed out keeps that note after it is saved.
    """
    checked = check(text)
    if not checked["rows"]:
        return checked
    added = 0
    for row in checked["rows"]:
        if not row["ok"]:
            continue
        note = row["message"]
        result = tools.add_deadline(row["title"], _when_of(row["text"]), row["subject"])
        row["ok"] = result["status"] == "success"
        row["message"] = result["message"]
        if row["ok"] and row["doubt"] and note not in row["message"]:  # a week note is in it already
            row["message"] += f" {note}"
        row["doubt"] = row["ok"] and row["doubt"]
        added += row["ok"]
    total = _count(checked["rows"])
    message = f"Added {tools._plural(added, 'deadline')}." if added == total else f"Added {added} of {total} lines."
    return {"status": "success" if added else "error", "message": message, "rows": checked["rows"]}


def _when_of(line: str) -> str:
    """The date words of a line again, worked out the same way check() did."""
    parts = _split(line, tools._now())
    return parts[1] if parts else ""
