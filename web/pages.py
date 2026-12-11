"""The HTML of Groot's two pages: the home page and the outline drop box.

Titles and subjects are typed by the student (or found in an outline), so
they can contain anything, even "<script>". Every piece of text that comes
from a deadline goes through escape(), which turns < > & " ' into HTML codes.
The browser then shows that text as it is and never runs it as code.
"""

from datetime import datetime, timedelta
from html import escape
from urllib.parse import quote, urlencode

from deadline_agent import calendars, model_choice, paste, region, tools

# Opens ADK's chat with Groot already chosen
CHAT_PATH = "/dev-ui/?app=deadline_agent"

# The groups get_reminders gives back, in the order they are shown
REMINDER_GROUPS = ["overdue", "due_today", "due_soon"]

# UTS's own page about short extensions. The tip links to it, so students can check the latest rules there.
UTS_EXTENSIONS_URL = (
    "https://www.uts.edu.au/current-students/managing-your-course/classes-and-assessment/special-circumstances/short-extensions"
)


def uts_tip() -> str:
    """A short tip about UTS's 3-day short extensions, for the space under the due date box.

    It is shown only while a UTS session is chosen. Checked against UTS's
    page on 24 Nov 2026: 72 hours for most Canvas assignments, granted
    instantly with no documents, requested in Canvas (Assignment Extensions)
    in the 14 days before the due time, and not for quizzes, exams or
    in-class tasks. Groot never moves a date by itself, because nothing
    changes until the student asks UTS for the extension.
    It always has the id uts-tip, so home.js can swap in a fresh copy after
    the session changes.
    """
    session = tools._chosen_session()
    if session is None or calendars.session_info(session)["university"] != "uts":
        return '<p id="uts-tip" class="tip" hidden></p>'
    return (
        '<p id="uts-tip" class="tip"><strong>UTS tip:</strong> most Canvas assignments can get an instant '
        "3-day extension, no documents needed. Request it in Canvas (Assignment Extensions) in the 14 days "
        "before it's due. Not for quizzes, exams or in-class tasks. "
        f'<a href="{UTS_EXTENSIONS_URL}" target="_blank" rel="noopener noreferrer">UTS rules</a></p>'
    )


# The calendar button beside a "When" box. It shows a date and a time field, which a phone
# opens as its own calendar and time wheel. home.js writes the picked date into the box as
# plain words, like "20 nov 2027 5pm", so Groot checks it the same way as a typed date.
CALENDAR_ICON = (
    '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2"'
    ' stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/></svg>'
)


def when_box(form: str, described_by: str) -> str:
    """The "When is it due?" box of the add form or the Edit box, its calendar button, and the hidden fields the button shows."""
    return f"""<div class="when-box">
<input id="{form}-when" name="due_date" autocomplete="off" aria-describedby="{described_by}">
<button type="button" class="secondary calendar-button" aria-controls="{form}-calendar" aria-expanded="false" title="Pick the date on a calendar">{CALENDAR_ICON}<span class="visually-hidden">Pick the date on a calendar</span></button>
</div>
<div id="{form}-calendar" class="calendar" hidden>
<div><label for="{form}-date">Date</label><input id="{form}-date" type="date"></div>
<div><label for="{form}-time">Time <span class="optional">(optional)</span></label><input id="{form}-time" type="time"></div>
</div>"""


def add_form() -> str:
    """The form for adding a deadline, with the UTS tip under the due date box when it applies.

    novalidate, because a half-typed date in the calendar's date field must not
    stop the form. Groot checks the words in the box itself and explains any problem.
    """
    return f"""<form id="add-form" novalidate>
<div class="field">
<label for="add-title">Title</label>
<input id="add-title" name="title" autocomplete="off">
</div>
<div class="field">
<label for="add-when">When is it due?</label>
{when_box("add", "add-when-hint uts-tip")}
<p id="add-when-hint" class="hint">Plain words work, like "next friday 5pm", "in 3 days", "20 nov" or "friday week 7". You can also pick it on the calendar.</p>
{uts_tip()}
</div>
<div class="field">
<label for="add-subject">Subject <span class="optional">(optional)</span></label>
<input id="add-subject" name="subject" autocomplete="off">
</div>
<button type="submit">Add deadline</button>
<p id="add-message" class="message" role="status"></p>
</form>"""


# "Add many at once": paste a list, check how Groot reads each line, then add them (see paste.py).
# Groot's website has no AI, so it hands over a prompt instead: any AI chatbot the student already
# uses can turn their outline into the list. home.js copies the text under "See the prompt".
# A line whose date can't be used gets a calendar (home.js), so the form has novalidate like the add form.
PASTE_BOX = f"""<details id="paste-box" class="paste-box">
<summary>Add many at once</summary>
<div class="ask-ai">
<p><strong>Got a subject outline?</strong> An AI chatbot can write the list for you:</p>
<ol>
<li><button type="button" id="copy-prompt-button" class="secondary">Copy this prompt</button></li>
<li>Paste it into an AI chatbot like ChatGPT or Gemini, and add your outline.</li>
<li>Paste the chatbot's answer in the box below.</li>
</ol>
<p id="copy-prompt-message" class="message" role="status"></p>
<p class="hint">Chatbots can get dates wrong, so check each one. Never send private details like your student ID.</p>
<details id="prompt-box" class="more"><summary>See the prompt</summary>
<pre id="prompt-text">{escape(paste.PROMPT, quote=False)}</pre>
</details>
</div>
<form id="paste-form" novalidate>
<label for="paste-text">One deadline per line: the title, when it's due, and the subject if you like.</label>
<textarea id="paste-text" name="text" rows="6" spellcheck="false" aria-describedby="paste-hint"></textarea>
<p id="paste-hint" class="hint">For example:<br>Quiz 1, friday week 3 5pm, Statistics<br>Essay, 20 dec, Academic Writing<br>Lab report due wednesday 9am</p>
<div class="actions">
<button type="submit" class="secondary">Check the list</button>
<button type="button" id="paste-add" hidden>Add these</button>
</div>
<p id="paste-message" class="message" role="status"></p>
<ol id="paste-rows" class="paste-rows"></ol>
</form>
</details>"""


# The Edit box. It sits outside the lists, so it stays when they are drawn again.
# home.js fills it in from the Edit button that was clicked. novalidate for the same reason as the add form.
EDIT_DIALOG = f"""<dialog id="edit-dialog" aria-labelledby="edit-heading">
<form id="edit-form" method="dialog" novalidate>
<h2 id="edit-heading">Edit deadline</h2>
<div class="field">
<label for="edit-title">Title</label>
<input id="edit-title" name="new_title" autocomplete="off">
</div>
<div class="field">
<label for="edit-when">When is it due?</label>
{when_box("edit", "edit-when-hint")}
<p id="edit-when-hint" class="hint">Leave it as it is to keep the date. To change it, type plain words like "next friday 5pm", or pick it on the calendar.</p>
</div>
<div class="field">
<label for="edit-subject">Subject <span class="optional">(optional)</span></label>
<input id="edit-subject" name="subject" autocomplete="off">
</div>
<div class="row-actions">
<button type="submit">Save changes</button>
<button type="button" class="secondary" id="edit-cancel">Cancel</button>
</div>
<p id="edit-message" class="message" role="status"></p>
</form>
</dialog>"""


# ---------- what the pages say about the AI ----------
#
# Groot can use Gemini or a model from another company (model_choice.py), so
# the pages name the one in use and say where the student's words really go.

HELD_BACK = "card numbers, tax file numbers, passwords and similar details"


def _on_this_computer(model: str) -> bool:
    """True if the model runs on the student's own computer (Ollama), so nothing is sent to any company."""
    return model_choice.provider_of(model)["key"] is None


def home_privacy_note() -> str:
    """The privacy line on the home page, for the model in use."""
    model = model_choice.chosen_model()
    ai = model_choice.provider_of(model)["name"]
    if _on_this_computer(model):
        return (
            f"Your deadlines stay on this computer. Chat messages and previewed outlines are read by a model running "
            f"on this computer ({ai}), so they do not leave it either. Groot still holds back {HELD_BACK} when it spots them."
        )
    if model_choice.uses_gemini(model):
        where = "go to Google's Gemini, which may use and review them on the free tier"
    else:
        where = f"go to {ai}, which may use and review them, depending on its terms"
    return (
        f"Your deadlines stay on this computer. Chat messages and previewed outlines {where}, so never send sensitive "
        f"details such as your student ID. Groot holds back {HELD_BACK} when it spots them, but it cannot spot everything."
    )


def privacy_summary(website: bool = False) -> str:
    """The one short privacy line people actually read. The full note sits under "Privacy details"."""
    if website:
        return "Private: your deadlines are saved only in this browser."
    model = model_choice.chosen_model()
    if _on_this_computer(model):
        return "Private: your deadlines and chats stay on this computer."
    ai = model_choice.provider_of(model)["name"]
    return f"Your deadlines stay on this computer. The chat and outline import use {ai}, so never type private details."


def import_warnings() -> list[str]:
    """The warnings above the Preview button, for the model in use."""
    model = model_choice.chosen_model()
    ai = model_choice.provider_of(model)["name"]
    uses = f"Preview sends each outline to {ai}, and each outline uses one {ai} request."
    uses += " Check your files first."
    uses += f" The timetable and the Canvas link do not use {ai}."

    do_not = "Do not upload anything with sensitive personal details, such as your student ID."
    if _on_this_computer(model):
        privacy_note = (
            f"Privacy: outlines you preview are read by a model running on this computer ({ai}), so they do not leave it. "
            f"Groot still takes out {HELD_BACK} it spots."
        )
    else:
        if model_choice.uses_gemini(model):
            where = "are sent to Google's Gemini, and on the free tier Google may use and review them"
        else:
            where = f"are sent to {ai}, which may use and review them, depending on its terms"
        privacy_note = (
            f"Privacy: outlines you preview {where}. {do_not} Groot takes out {HELD_BACK} it spots before sending, "
            "but it cannot spot everything, and it cannot check a photo or a scanned page."
        )
    warnings = [uses, privacy_note]
    if not model_choice.uses_gemini(model):
        warnings.append(f"Groot can only send {ai} text, so a photo or a scanned PDF cannot be read while it is in use.")
    return warnings


def clock_line(now: datetime) -> str:
    """The line under the university picker that says which clock every due time uses, and why.

    A university sets its due times on its own clock, so a student can check
    here that Groot uses the right one. home.js adds a note when the device
    is on a different clock, like a UTS student at home in Singapore for the
    holidays.
    """
    where = tools.place()
    session = tools._chosen_session()
    if session and not calendars.is_custom(session):
        why = f", the clock {calendars.university_name(session)} sets its deadlines on."
    elif session:
        why = ", the clock you chose for your university."
    else:
        why = ". Choose your university, so due times follow its clock."
    return (
        f'<p id="clock-line" class="clock-line" data-zone="{escape(where["time_zone"])}">'
        f"Due times are in <strong>{escape(region.clock_now(where, now))}</strong>{escape(why)}</p>"
    )


# The honest note under the Grades heading
GRADES_NOTE = (
    "The average you need on what's left of each subject for a Pass (50), Credit (65), Distinction (75) or "
    "High Distinction (85). Groot can't check minimum rules, like a minimum exam mark, so read your outline too."
)

BAND_KEYS = ["pass", "credit", "distinction", "high distinction"]


def home_page(reminders: dict, deadlines: list[dict], now: datetime, grades: list[dict] | None = None) -> str:
    """The home page.

    reminders is what tools.get_reminders() returns, deadlines is the list
    from tools.list_deadlines() (soonest first), now is local time and
    grades is tools._all_grade_reports() (one report per subject).
    """
    return _layout("Agent Groot", "home.js", home_body(reminders, deadlines, now, grades))


# What Groot's website says about where the deadlines are kept (see browser.py)
WEBSITE_NOTE = (
    "Your deadlines are saved only in this browser, on this device. Nothing is sent anywhere, "
    "so no one else can see them, but clearing this browser's data erases them, so download a backup now and then."
)

# The website's own section: backups. site/app.js gives the buttons their actions.
WEBSITE_SECTION = """<section aria-labelledby="browser-heading">
<h2 id="browser-heading">Your data in this browser</h2>
<p class="hint">Keep a backup in case this browser's data is cleared. It also moves your deadlines to another device.</p>
<div class="actions">
<button type="button" id="backup-button" class="secondary">Download backup</button>
<input id="restore-input" class="visually-hidden" type="file" accept=".json,application/json">
<label for="restore-input" class="button secondary">Restore a backup</label>
</div>
<h3>Moving to the Home Screen icon?</h3>
<p class="hint">On an iPhone, Safari and the Home Screen icon keep separate copies. Press Copy here, then Paste in the other one.</p>
<div class="actions">
<button type="button" id="copy-move-button" class="secondary">Copy my deadlines</button>
<button type="button" id="paste-move-button" class="secondary">Paste my deadlines</button>
</div>
<div id="move-box" class="field" hidden>
<label for="move-text">Paste here (touch and hold, then Paste)</label>
<textarea id="move-text" rows="3" spellcheck="false"></textarea>
<button type="button" id="move-add">Add these</button>
</div>
<p id="browser-message" class="message" role="status"></p>
</section>"""

# On the website, which cannot read outlines itself, a line under "Add a deadline" that opens "Add many at
# once" (home.js), where the prompt is. Nothing else on the page leads there.
OUTLINE_LINK = (
    '<p class="hint">Got a subject outline? '
    '<a href="#paste-box" id="outline-link">Let an AI chatbot list every deadline in it</a>.</p>'
)

# The website's sample semester, right under the university picker it needs. site/app.js gives the buttons their actions.
SAMPLE_ACTIONS = """<div class="actions">
<button type="button" id="sample-button" class="secondary">Try a sample semester</button>
<button type="button" id="remove-examples-button" class="secondary">Remove examples</button>
</div>
<p class="hint">Just looking? "Try a sample semester" fills your next semester with made-up deadlines.</p>
<p id="sample-message" class="message" role="status"></p>"""


def next_step(deadlines: list[dict]) -> str:
    """One line at the top saying what to do next, with a button that jumps there.

    Choose your university, add a deadline, then put them in your calendar.
    The university is optional, so once there are deadlines it goes straight
    to the calendar step. When all is done the line is hidden. It always has
    the id next-step, so the page scripts can draw it again after a change.
    """
    if not deadlines and tools._chosen_session() is None:
        step, text, target, label = 1, "Choose your university, so week numbers become real dates.", "university-heading", "Choose"
    elif not deadlines:
        step, text, target, label = 2, "Add your first deadline: an assignment, quiz, test or exam.", "add-heading", "Add one"
    elif tools.calendar_state() == "never":
        step, text, target, label = 3, "Put your deadlines in your calendar, so it reminds you.", "reminders-heading", "Get reminders"
    else:
        return '<p id="next-step" class="next-step" hidden></p>'
    return (
        f'<p id="next-step" class="next-step"><strong>Step {step} of 3:</strong> {escape(text)} '
        f'<a class="button" href="#{target}">{label}</a></p>'
    )


# Google Calendar's own "add an event" page, filled in from a link. Its phone app cannot open a calendar file.
GOOGLE_ADD = "https://calendar.google.com/calendar/render"


def google_link(deadline: dict) -> str:
    """A link that opens Google Calendar with this deadline filled in, ready to Save."""
    due = tools._parse_due_date(deadline["due_date"])
    start = tools._utc(due)
    end = start + timedelta(minutes=30)
    details = f"Due {tools._friendly(due)}" + (f", {deadline['subject']}" if deadline["subject"] else "") + ". From Agent Groot."
    stamp = "%Y%m%dT%H%M%SZ"
    query = urlencode(
        {"action": "TEMPLATE", "text": deadline["title"], "dates": f"{start:{stamp}}/{end:{stamp}}", "details": details},
        quote_via=quote,
    )
    return f"{GOOGLE_ADD}?{query}"


def export_help(deadlines: list[dict], now: datetime) -> str:
    """Help for getting the calendar file into a phone, and Google Calendar links for each deadline to come.

    It always has the id export-help, so the page scripts can draw it again
    after a change.
    """
    coming = sorted(
        (d for d in deadlines if not d["done"] and tools._parse_due_date(d["due_date"]) >= now),
        key=lambda d: tools._parse_due_date(d["due_date"]),
    )[:20]
    if coming:
        links = "".join(
            f'<li><span class="title">{escape(d["title"])}</span> <span class="due">{escape(tools._friendly(tools._parse_due_date(d["due_date"])))}</span> '
            f'<a href="{escape(google_link(d))}" target="_blank" rel="noopener noreferrer">Add to Google Calendar</a></li>'
            for d in coming
        )
        google = (
            "<p>Or add them to Google Calendar one at a time. Each link opens Google Calendar with the deadline "
            "filled in: press Save. Google then uses its own usual reminders.</p>"
            f'<ul class="google-links">{links}</ul>'
        )
    else:
        google = "<p>Add a deadline first, then its Google Calendar link shows here.</p>"
    return f"""<details id="export-help" class="more"><summary>On a phone, or using Google Calendar?</summary>
<ul>
<li><strong>iPhone:</strong> after Export, open the file (in Safari, tap <strong>aA</strong> or the downloads arrow, then Downloads), then tap <strong>Add All</strong>. Your Google or Outlook calendar can be picked on that screen.</li>
<li><strong>Android:</strong> open the file from the Files app, in Downloads, and pick your calendar app.</li>
<li><strong>Opened Groot inside Telegram, Instagram or another app?</strong> Downloads often don't work there. Open Groot in Safari or Chrome first.</li>
<li><strong>Google Calendar:</strong> its phone app can't open the file, but on a computer you can import it (Settings, Import &amp; export).</li>
</ul>
{google}
</details>"""


def reminders_section(deadlines: list[dict], now: datetime) -> str:
    """Get reminders: the reminder times, the Export button and help, together below the lists.

    They used to sit at the top, so after adding a deadline a student had to
    scroll back up to export it (the phone test of 1 Dec 2026).
    """
    style = "" if deadlines else ' class="secondary"'  # a quiet button while there is nothing to export
    return f"""<section aria-labelledby="reminders-heading">
<h2 id="reminders-heading">Get reminders</h2>
<p class="hint">Your calendar app reminds you before each deadline, even when Groot is closed.</p>
{reminder_picker()}
<div class="actions"><button type="button" id="export-button"{style}>Export to calendar</button></div>
{export_nudge()}
{export_help(deadlines, now)}
</section>"""


def home_body(
    reminders: dict, deadlines: list[dict], now: datetime, grades: list[dict] | None = None, website: bool = False
) -> str:
    """The inside of the home page, which home_page wraps in the shared <head>.

    With website=True it is the version on Groot's website (browser.py), where
    everything runs in the student's own browser: no outline import or chat
    yet, a note that the deadlines stay in this browser, and backup buttons.
    """
    if website:
        actions = ""
        note = WEBSITE_NOTE
    else:
        actions = (
            '<div class="actions">\n'
            '<a class="button" href="/groot/import">Import from outlines</a>\n'
            f'<a class="button" href="{CHAT_PATH}">Chat with Groot</a>\n'
            "</div>"
        )
        note = home_privacy_note()
    return f"""<header class="top">
<h1>Agent Groot</h1>
<p class="tagline">Every assignment, quiz and exam in one place, with reminders in your own calendar.</p>
{next_step(deadlines)}
{week_line(now)}
{actions}
<div class="privacy-note">
<p>{escape(privacy_summary(website), quote=False)}</p>
<details class="more"><summary>Privacy details</summary>
<p>{escape(note, quote=False)} Every date and time here is {escape(tools.place()["clock"])}.</p>
</details>
</div>
<p id="top-message" class="message" role="status"></p>
</header>
<main>
{main_sections(reminders, deadlines, now, website)}
<section id="grades-area" aria-labelledby="grades-heading"{"" if tools._grade_bands_apply() else " hidden"}>
<h2 id="grades-heading">Grades</h2>
<p class="hint">{escape(GRADES_NOTE)}</p>
<p id="mark-message" class="message" role="status"></p>
{grades_section(deadlines, grades or [])}
</section>
{WEBSITE_SECTION if website else ""}
</main>"""


def main_sections(reminders: dict, deadlines: list[dict], now: datetime, website: bool) -> str:
    """The lists, the add form and the university picker, in the order that suits the student.

    A first visit (no deadlines yet) starts with the university and the add
    form, guided by the next-step line at the top. After that, what is due
    comes first, with Get reminders right under it. The
    Grades section is only shown where its Australian bands apply, so home.js
    copies its hidden state across when it draws the page again.
    """
    lists = f"""{heads_up(reminders.get("clashes", []))}
<section aria-labelledby="due-soon-heading">
<h2 id="due-soon-heading">Due soon</h2>
{due_soon(reminders)}
</section>
<section aria-labelledby="all-heading">
<h2 id="all-heading">All deadlines</h2>
<p id="table-message" class="message" role="status" tabindex="-1"></p>
{deadline_table(deadlines, now, website)}
{EDIT_DIALOG}
</section>"""
    university = f"""<section aria-labelledby="university-heading">
<h2 id="university-heading">Your university</h2>
{session_chooser(now)}
{SAMPLE_ACTIONS if website else ""}
</section>"""
    add = f"""<section aria-labelledby="add-heading">
<h2 id="add-heading">Add a deadline</h2>
{OUTLINE_LINK if website else ""}
{add_form()}
{PASTE_BOX}
</section>"""
    reminders_part = reminders_section(deadlines, now)
    if not deadlines:
        return "\n".join([university, add, lists, reminders_part])
    return "\n".join([lists, reminders_part, add, university])


def export_nudge() -> str:
    """A line under the buttons when the calendar app's copy of the deadlines is missing or out of date.

    The calendar app only knows what was in the file at the last export, so
    a deadline added or moved later gets no reminder until the next export.
    It always has the id export-nudge, so home.js can swap in a fresh copy.
    """
    state = tools.calendar_state()
    if state == "never":
        text = "Export to calendar to get reminders on your phone or laptop."
    elif state == "changed":
        text = "Your calendar is out of date. Export again to update it."
    else:
        return '<p id="export-nudge" class="nudge" hidden></p>'
    return f'<p id="export-nudge" class="nudge">{escape(text)}</p>'


def reminder_summary(keys) -> str:
    """The line on the closed reminder picker, like "Calendar reminders: 1 day and 5 hours before"."""
    return f"Calendar reminders: {tools.reminder_words(keys)} before" if keys else "Calendar reminders: off"


def reminder_picker() -> str:
    """The reminder times for the calendar file, ticked as chosen. home.js saves a change straight away.

    Web pages cannot pop up a reminder while they are closed, so the
    reminders go into the calendar file and the student's calendar app
    shows them (see tools.REMINDER_TIMES).
    """
    chosen = tools.chosen_reminders()
    boxes = "".join(
        f'<label class="check"><input type="checkbox" name="reminder" value="{key}"{" checked" if key in chosen else ""}>'
        f"{escape(words)}</label>"
        for key, (_, words) in tools.REMINDER_TIMES.items()
    )
    return (
        '<details id="reminder-picker" class="reminders">'
        f'<summary id="reminder-summary">{escape(reminder_summary(chosen))}</summary>'
        f'<fieldset><legend>Remind me this long before each deadline:</legend><div class="checks">{boxes}</div></fieldset>'
        '<p class="hint">Your calendar app shows these reminders, even when Groot is closed.</p>'
        '<p id="reminder-message" class="message" role="status"></p>'
        "</details>"
    )


def week_line(now: datetime) -> str:
    """The line under the tagline saying which week of the chosen session it is.

    It always has the id week-line, so home.js can swap in a fresh copy after
    the session changes.
    """
    session = tools._chosen_session()
    if session is None:  # the next-step line asks for the university instead
        return '<p id="week-line" class="week-line" hidden></p>'
    info = calendars.session_info(session)
    name = f"{calendars.university_name(session)} {info['name']}"
    where = calendars.where_is(session, now.date())
    if where.startswith("week"):
        week, _, called = where.partition(", ")  # "week 8" and "SMU's recess week"
        text = f"Today is in {week} of {name}." + (f" It's {called}." if called else "")
    elif where == "a break with no week number":
        text = f"This week is a break with no week number in {name}."
    elif where == "the exam period":
        text = f"It is the exam period of {name}."
    elif where == "before week 1":
        first = calendars.week_start(session, 1)
        text = f"{name} has not started yet. Week 1 starts on {first.strftime('%A')} {first.day} {first.strftime('%b %Y')}."
    else:
        text = f"{name} has finished. Choose your next session to keep using week numbers."
    return f'<p id="week-line" class="week-line">{escape(text)}</p>'


def session_chooser(now: datetime) -> str:
    """The picker for the session that week numbers count in, with the chosen one selected.

    home.js saves a new choice through /groot/api/session. Only sessions that
    have not finished are offered.
    """
    chosen = tools._chosen_session()
    picked = CUSTOM_CHOICE if calendars.is_custom(chosen) else chosen
    options = _session_picker(calendars.open_sessions(now.date()), selected=picked)
    return (
        '<div class="field">'
        '<label for="home-session">Your university and session</label>'
        f'<select id="home-session" aria-describedby="home-session-hint clock-line">{options}</select>'
        '<p id="home-session-hint" class="hint">Groot then knows your weeks and breaks, so dates like "friday week 7 5pm" work.</p>'
        f"{clock_line(now)}"
        '<p id="session-message" class="message" role="status"></p>'
        "</div>"
        f"{home_custom_fields(chosen)}"
    )


def home_custom_fields(chosen: str | None) -> str:
    """The home page's fields for "My university is not listed": the session's dates, the city whose
    clock its due times use, and a button that saves them.

    A session the student saved earlier fills them in. home.js shows them
    only while "My university is not listed" is picked.
    """
    match = calendars.CUSTOM_CODE.fullmatch(chosen) if calendars.is_custom(chosen) else None
    week_1, weeks, after, length = match.groups() if match else ("", "12", "0", "0")
    city = tools._settings().get("time_zone") if match else None
    if not region.is_time_zone(city):
        city = tools.place()["time_zone"]
    return f"""<fieldset id="custom-field" class="field"{"" if match else " hidden"}>
<legend>Your session's dates</legend>
<p class="hint">Groot does not have your university's calendar, so tell it how your session runs. Your subject outline or your university's key dates page has these.</p>
<div class="field">
<label for="custom-week1">Any day in week 1</label>
<input id="custom-week1" type="date" value="{escape(week_1)}">
</div>
<div class="field">
<label for="custom-weeks">Number of teaching weeks</label>
<input id="custom-weeks" type="number" min="1" max="{calendars.MAX_CUSTOM_WEEKS}" value="{escape(weeks)}" inputmode="numeric">
</div>
<div class="field">
<label for="custom-break-after">The mid-session break comes after week <span class="optional">(0 if there is no break, or if the break weeks keep their numbers)</span></label>
<input id="custom-break-after" type="number" min="0" max="{calendars.MAX_CUSTOM_WEEKS - 1}" value="{escape(after)}" inputmode="numeric">
</div>
<div class="field">
<label for="custom-break-weeks">How many weeks the break lasts</label>
<input id="custom-break-weeks" type="number" min="0" max="{calendars.MAX_BREAK_WEEKS}" value="{escape(length)}" inputmode="numeric">
</div>
<div class="field">
<label for="custom-time-zone">The city your university is in</label>
<select id="custom-time-zone" aria-describedby="custom-time-zone-hint">{_city_options(city)}</select>
<p id="custom-time-zone-hint" class="hint">Due times use this city's clock. If your city is not listed, pick one on the same clock.</p>
</div>
<button type="button" id="custom-save">Save my session</button>
<p class="hint">For a session you type yourself, Groot does not know the exam dates or the public holidays.</p>
<p id="custom-message" class="message" role="status"></p>
</fieldset>"""


def _city_options(selected: str) -> str:
    """The options of the city picker for "My university is not listed", grouped by country, with selected chosen.

    A time zone that is not one of region.CITIES, like a device's own, comes first under its own name.
    """
    options = ""
    if selected not in {zone for zone, _, _ in region.CITIES}:
        name = region.place_for(selected)["city"]
        options = f'<option value="{escape(selected)}" selected>{escape(name)} ({region.gmt_range(selected)})</option>'
    groups: dict[str, str] = {}
    for zone, city, country in region.CITIES:
        mark = " selected" if zone == selected else ""
        groups[country] = groups.get(country, "") + (
            f'<option value="{escape(zone)}"{mark}>{escape(city)} ({region.gmt_range(zone)})</option>'
        )
    return options + "".join(f'<optgroup label="{escape(country)}">{inner}</optgroup>' for country, inner in groups.items())


def due_soon(reminders: dict) -> str:
    """The "Due soon" list: overdue, due today and due in the next 7 days.

    The groups and the "when" phrases (like "in 3 hours" or "2 days
    overdue") come from get_reminders, so they always match the chat.
    """
    items = "".join(_reminder(group, item) for group in REMINDER_GROUPS for item in reminders[group])
    listed = f'<ul class="reminders">{items}</ul>' if items else ""
    return f'<div id="due-soon-list"><p class="summary">{escape(reminders["message"])}</p>{listed}</div>'


def _reminder(group: str, item: dict) -> str:
    due = tools._friendly(tools._parse_due_date(item["due_date"]))
    subject = f' <span class="subject">{escape(item["subject"])}</span>' if item["subject"] else ""
    return (
        f'<li class="{group}"><span class="when">{escape(item["when"])}:</span> '
        f'<span class="title">{escape(item["title"])}</span>{subject} '
        f'<span class="due">Due {escape(due)}</span></li>'
    )


def heads_up(clashes: list[dict]) -> str:
    """The "Heads up" box: deadlines that bunch up, from get_reminders' "clashes".

    It is always on the page so home.js can swap in a fresh copy, but it is
    hidden while there are no clashes.
    """
    hidden = "" if clashes else " hidden"
    items = "".join(f"<li>{escape(clash['message'])}</li>" for clash in clashes)
    return (
        f'<section id="heads-up" class="heads-up" aria-labelledby="heads-up-heading"{hidden}>'
        '<h2 id="heads-up-heading">Heads up</h2>'
        f'<ul class="clashes">{items}</ul></section>'
    )


def grades_section(deadlines: list[dict], grades: list[dict]) -> str:
    """The form to enter a mark or weight, then a summary for each subject.

    Outside Australia the Australian grade bands do not apply, so the section
    is left empty (the note above it says why). It is still drawn, because
    home.js swaps in a fresh copy after each change.
    """
    if not tools._grade_bands_apply():
        return '<div id="grades"></div>'
    if not deadlines:
        return '<div id="grades"><p class="empty">Add some deadlines first, then enter your marks here.</p></div>'
    options = "".join(
        f'<option value="{escape(d["title"])}">{escape(d["title"])}</option>' for d in deadlines
    )
    form = f"""<form id="mark-form">
<div class="field">
<label for="mark-title">Deadline</label>
<select id="mark-title" name="title">{options}</select>
</div>
<div class="field">
<label for="mark-mark">Your mark in % <span class="optional">(optional)</span></label>
<input id="mark-mark" name="mark_percent" inputmode="decimal" autocomplete="off">
</div>
<div class="field">
<label for="mark-weight">Worth % of the final mark <span class="optional">(optional)</span></label>
<input id="mark-weight" name="weight_percent" inputmode="decimal" autocomplete="off" aria-describedby="mark-weight-hint">
<p id="mark-weight-hint" class="hint">Leave it empty to keep the weight it has. A mark also marks the deadline done.</p>
</div>
<button type="submit">Save mark</button>
</form>"""
    if grades:
        summaries = "".join(_grade_summary(report) for report in grades)
    else:
        summaries = '<p class="empty">Give your deadlines a subject to see a summary for each subject.</p>'
    return f'<div id="grades">{form}{summaries}</div>'


def _percent_text(value) -> str:
    return "not set" if value is None else f"{tools._number_text(value)}%"


def _grade_summary(report: dict) -> str:
    """One subject: what is earned, what is still to come, each band, any warnings and each item.

    Until any weight or mark is entered for the subject, it is just a hint
    about what to enter, instead of warnings about weights that are missing.
    """
    if all(item["weight_percent"] is None and item["mark_percent"] is None for item in report["items"]):
        return (
            f'<article class="grade-summary"><h3>{escape(report["subject"])}</h3>'
            '<p class="hint">Enter what each task is worth (from your subject outline) and your marks so far, '
            "to see the average you need for each grade.</p></article>"
        )
    bands = "".join(
        f'<li class="band {escape(report["bands"][key]["result"])}">{escape(tools._band_sentence(report["bands"][key]))}</li>'
        for key in BAND_KEYS
    )
    warnings = "".join(f'<p class="grade-warning">{escape(warning)}</p>' for warning in report["warnings"])
    rows = "".join(
        f'<tr><td><span class="title">{escape(item["title"])}</span></td>'
        f'<td>{escape(_percent_text(item["weight_percent"]))}</td>'
        f'<td>{escape(_percent_text(item["mark_percent"]))}</td></tr>'
        for item in report["items"]
    )
    earned = tools._number_text(report["earned_percent"])
    still = tools._number_text(report["still_to_come_percent"])
    return (
        f'<article class="grade-summary"><h3>{escape(report["subject"])}</h3>'
        f'<p class="summary">Earned so far: {escape(earned)}% of the final mark. Still to come: {escape(still)}%.</p>'
        f'{warnings}<ul class="bands">{bands}</ul>'
        '<table><caption class="visually-hidden">Weights and marks for this subject</caption>'
        '<thead><tr><th scope="col">Task</th><th scope="col">Weight</th><th scope="col">Mark</th></tr></thead>'
        f"<tbody>{rows}</tbody></table></article>"
    )


def deadline_table(deadlines: list[dict], now: datetime, website: bool = False) -> str:
    """Every deadline, soonest first, with Mark done, Edit and Delete buttons. Finished ones are greyed.

    With no deadlines, it suggests the outline import, or on the website
    (which has no import yet) the example deadlines.
    """
    if not deadlines:
        if website:
            return (
                '<div id="deadline-table"><p class="empty">You have no deadlines yet. Add your first one above, '
                'or choose your university and press "Try a sample semester" to see how Groot works.</p></div>'
            )
        return (
            '<div id="deadline-table"><p class="empty">You have no deadlines yet. Add your first one above, '
            'or <a href="/groot/import">import them from your subject outlines</a>.</p></div>'
        )
    rows = "".join(_deadline_row(deadline, now) for deadline in deadlines)
    return (
        '<div id="deadline-table"><table>'
        '<caption class="visually-hidden">All your deadlines, soonest first</caption>'
        '<thead><tr><th scope="col">Deadline</th><th scope="col">Due</th>'
        '<th scope="col"><span class="visually-hidden">Actions</span></th></tr></thead>'
        f"<tbody>{rows}</tbody></table></div>"
    )


def _deadline_row(deadline: dict, now: datetime) -> str:
    due = tools._parse_due_date(deadline["due_date"])
    if deadline["done"]:
        state, status = "done", "Done"
    else:
        state = "overdue" if due < now else "upcoming"
        status = tools._time_phrase(due, now)  # the same phrases as the reminders
    subject = f'<span class="subject">{escape(deadline["subject"])}</span>' if deadline["subject"] else ""
    buttons = "" if deadline["done"] else _button("done", "Mark done", "secondary", deadline["title"])
    buttons += _edit_button(deadline)
    buttons += _button("delete", "Delete", "danger", deadline["title"])
    return (
        f'<tr class="{state}">'
        f'<td><span class="title">{escape(deadline["title"])}</span>{subject}</td>'
        f'<td><span class="due">{escape(tools._friendly(due))}</span> <span class="status">{escape(status)}</span></td>'
        f'<td><div class="row-actions">{buttons}</div></td></tr>'
    )


def _button(action: str, label: str, style: str, title: str) -> str:
    """A Mark done or Delete button for one deadline.

    escape() also turns quotes into codes, so the title is safe inside
    data-title="...", and the browser hands the JavaScript the exact title
    back. The hidden words tell a screen reader which deadline it is for.
    """
    title = escape(title)
    return (
        f'<button type="button" class="{style}" data-action="{action}" data-title="{title}">'
        f'{label}<span class="visually-hidden">: {title}</span></button>'
    )


def _edit_button(deadline: dict) -> str:
    """The Edit button for one deadline. It carries what the Edit box starts with, escaped like _button."""
    title = escape(deadline["title"])
    return (
        f'<button type="button" class="secondary" data-edit data-title="{title}" '
        f'data-due="{escape(deadline["due_date"])}" data-subject="{escape(deadline["subject"])}">'
        f'Edit<span class="visually-hidden">: {title}</span></button>'
    )


# The picker's value for "My university is not listed". import.js then builds the real
# session code ("CUSTOM:2027-03-01:12:6:1", see calendars.py) from the fields below.
CUSTOM_CHOICE = "CUSTOM"

CUSTOM_FIELDS = f"""<fieldset id="custom-field" class="field" hidden>
<legend>Your session's dates</legend>
<p class="hint">Groot does not have your university's calendar, so tell it how your session runs. Your subject outline or your university's key dates page has these.</p>
<div class="field">
<label for="custom-week1">Any day in week 1</label>
<input id="custom-week1" type="date">
</div>
<div class="field">
<label for="custom-weeks">Number of teaching weeks</label>
<input id="custom-weeks" type="number" min="1" max="{calendars.MAX_CUSTOM_WEEKS}" value="12" inputmode="numeric">
</div>
<div class="field">
<label for="custom-break-after">The mid-session break comes after week <span class="optional">(0 if there is no break, or if the break weeks keep their numbers)</span></label>
<input id="custom-break-after" type="number" min="0" max="{calendars.MAX_CUSTOM_WEEKS - 1}" value="0" inputmode="numeric">
</div>
<div class="field">
<label for="custom-break-weeks">How many weeks the break lasts</label>
<input id="custom-break-weeks" type="number" min="0" max="{calendars.MAX_BREAK_WEEKS}" value="0" inputmode="numeric">
</div>
<p class="hint">For a session you type yourself, Groot does not know the exam dates or the public holidays.</p>
<p id="custom-message" class="message" role="status"></p>
</fieldset>"""


def _session_picker(sessions: dict, custom: bool = True, selected: str | None = None) -> str:
    """The options of the university and session picker, grouped by country, then university.

    The country of Groot's clock (tools.place) comes first, so a student in
    Singapore sees NUS, NTU and SMU at the top. Unless selected names a
    session, it starts on an empty choice on purpose. Each university counts
    its weeks differently, so a wrong guess would give wrong dates, and the
    student has to pick. import.js remembers their pick for next time.
    Each option starts with the university's short name ("NUS AY2026/27
    Semester 2"), so a closed picker on a phone still says which university.
    It also carries its university, which import.js uses to show only the
    extra fields that university can use. custom=False leaves out "My
    university is not listed", which needs the import page's extra fields.
    """
    groups = ""
    home_first = sorted(
        calendars.UNIVERSITIES.items(),
        key=lambda item: region.COUNTRIES[item[1]["country"]]["name"] != tools.place()["name"],  # sorted keeps the order otherwise
    )
    for key, university in home_first:
        country = region.COUNTRIES[university["country"]]["name"]
        clock = region.place_for(university["time_zone"])["clock"]  # so the student can check it while choosing
        options = "".join(
            f'<option value="{escape(code)}" data-university="{escape(key)}"{" selected" if code == selected else ""}>'
            f'{escape(university["name"])} {escape(info["name"])} · {escape(clock)}</option>'
            for code, info in sessions.items()
            if info["university"] == key
        )
        if options:
            groups += f'<optgroup label="{escape(country)}: {escape(university["full_name"])}">{options}</optgroup>'
    # A student anywhere else types their own session's dates into the fields below the picker
    if custom:
        groups += (
            '<optgroup label="Another university">'
            f'<option value="{CUSTOM_CHOICE}" data-university="other"{" selected" if selected == CUSTOM_CHOICE else ""}>'
            "My university is not listed</option>"
            "</optgroup>"
        )
    return '<option value="">Choose your university and session</option>' + groups


def _finished_warning(finished: list[str]) -> str:
    """A warning naming the universities whose calendars in Groot have run out, or "" if none have."""
    if not finished:
        return ""
    if len(finished) == 1:
        which = f"calendar for {escape(finished[0])} has"
    else:
        names = ", ".join(escape(name) for name in finished[:-1]) + f" and {escape(finished[-1])}"
        which = f"calendars for {names} have"
    return (
        f'<p class="warning">Groot\'s {which} run out, because every session it knows there has finished. '
        "Update Groot to get the next sessions.</p>"
    )


def import_page(sessions: dict, finished: list[str]) -> str:
    """The outline drop box.

    sessions is calendars.open_sessions(today), so the picker only offers
    sessions that have not finished, and finished is
    calendars.finished_universities(today), which the page warns about.

    The outline picker accepts every file ending documents.py reads, and the
    hint lists them, so the page always matches what the reader can do.
    documents.py is imported here, not at the top, because it needs the
    document-reading libraries, which the home page (and the website) does not.
    """
    from deadline_agent import documents

    body = f"""<header class="top">
<p><a href="/groot">Back to your deadlines</a></p>
<h1>Import from outlines</h1>
<p class="tagline">Drop in your subject outlines, check the deadlines Groot finds, then save the ones you want.</p>
</header>
<main>
<section aria-labelledby="files-heading">
<h2 id="files-heading">1. Choose your university and files</h2>
<div class="field">
<label for="session-select">Your university and session</label>
<select id="session-select" aria-describedby="session-hint">{_session_picker(sessions)}</select>
<p id="session-hint" class="hint">Groot turns a week number, like "due in week 7", into a real date with this university's official calendar. Sessions that have finished are not listed.</p>
</div>
{CUSTOM_FIELDS}
{_finished_warning(finished)}
<div id="drop-zone" class="drop-zone">
<p class="drop-title">Drag your subject outlines here, or</p>
<input id="outline-input" class="visually-hidden" type="file" accept="{escape(documents.HTML_ACCEPT)}" multiple aria-describedby="outline-hint">
<label for="outline-input" class="button">Choose outline files</label>
<p id="outline-hint" class="hint">1 to 8 outlines, each up to 10 MB. {escape(documents.describe_supported())}</p>
<p class="hint">No outline to hand? <a href="/groot/sample-outline">Download a made-up sample outline</a>, then drop it in to see how the import works.</p>
</div>
<p id="file-message" class="message" role="status"></p>
<ul id="outline-list" class="file-list"></ul>
<div class="field" id="timetable-field" hidden>
<label for="timetable-input">Your UTS timetable <span class="optional">(optional PDF)</span></label>
<input id="timetable-input" type="file" accept=".pdf,application/pdf" aria-describedby="timetable-hint">
<button type="button" id="timetable-clear" class="secondary">Remove timetable</button>
<p id="timetable-hint" class="hint">Groot uses it to find the day and time of your tutorials. Only UTS timetables can be read so far.</p>
</div>
<div class="field" id="canvas-field" hidden>
<label for="canvas-input">Canvas calendar feed link <span class="optional">(optional)</span></label>
<input id="canvas-input" type="url" autocomplete="off" spellcheck="false" aria-describedby="canvas-hint">
<p id="canvas-hint" class="hint">In Canvas, open Calendar, then Calendar Feed, and copy the link. Groot reads it once and never saves it. Keep it private, because anyone with the link can see your calendar.</p>
</div>
</section>
<section aria-labelledby="preview-heading">
<h2 id="preview-heading">2. Preview</h2>
{"".join(f'<p class="warning">{escape(warning, quote=False)}</p>' + chr(10) for warning in import_warnings()).rstrip()}
<p id="request-count">Choose your university and session to preview.</p>
<button type="button" id="preview-button" disabled>Preview deadlines</button>
<p id="preview-message" class="message" role="status"></p>
<ul id="outline-results" class="results"></ul>
<ul id="notes" class="notes"></ul>
</section>
<section id="review" aria-labelledby="review-heading" hidden>
<h2 id="review-heading">3. Check and save</h2>
<p>Ticked rows are saved. A row that needs your date can be saved once you type one, like "25 aug 9am". Typed dates get the same checks as adding a deadline by hand.</p>
<p class="hint scroll-hint">Swipe the table sideways to see every column.</p>
<div class="table-wrap" role="region" aria-labelledby="review-heading" tabindex="0">
<table>
<caption class="visually-hidden">Deadlines found in your outlines</caption>
<thead><tr><th scope="col">Save</th><th scope="col">Deadline</th><th scope="col">Due</th><th scope="col">Status</th><th scope="col">Note</th></tr></thead>
<tbody id="review-body"></tbody>
</table>
</div>
<button type="button" id="save-button">Save ticked deadlines</button>
<p id="save-message" class="message" role="status"></p>
</section>
</main>"""
    return _layout("Import from outlines", "import.js", body)


def _layout(title: str, script: str, body: str) -> str:
    """The parts every page shares. script is the page's own JavaScript file in static/."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<link rel="icon" href="/groot/static/icon-32.png" type="image/png">
<link rel="stylesheet" href="/groot/static/groot.css">
<script type="module" src="/groot/static/{script}"></script>
</head>
<body data-ai="{escape(model_choice.ai_name())}">
{body}
</body>
</html>
"""
