// Agent Groot's home page: mark done, edit, delete, add a deadline, enter marks and export to a calendar.
// Each button calls Groot's JSON API, which runs the same tools as the chat.
// Then the server draws the lists again, so they always match the deadlines file.
import {answer, element, pickedWords, post, show, showOffline} from "./common.js";

const topMessage = document.getElementById("top-message");
const tableMessage = document.getElementById("table-message");
const addForm = document.getElementById("add-form");
const addMessage = document.getElementById("add-message");
const exportButton = document.getElementById("export-button");
const markMessage = document.getElementById("mark-message");

// Ask the server for this page again and swap in its fresh lists.
async function refreshLists() {
  const response = await fetch("/groot");
  if (!response.ok) {
    throw new Error(`the home page answered ${response.status}`);  // shown as "Groot did not answer"
  }
  const fresh = new DOMParser().parseFromString(await response.text(), "text/html");
  for (const id of ["heads-up", "due-soon-list", "deadline-table", "grades", "week-line", "uts-tip", "export-nudge", "clock-line", "next-step", "export-help"]) {
    document.getElementById(id).replaceWith(fresh.getElementById(id));
  }
  afterRedraw(fresh);
}

// After the lists are drawn again: the Grades section shows only where its grade bands apply (a new
// university can change that), and the clock line gets its note back. The website calls this too.
export function afterRedraw(fresh) {
  const grades = document.getElementById("grades-area");
  const freshGrades = fresh.getElementById("grades-area");
  if (grades && freshGrades) {
    grades.hidden = freshGrades.hidden;
  }
  noteDeviceClock();
}

// The Mark done and Delete buttons. One listener for the whole page also
// works for the buttons in lists that are drawn again later.
document.addEventListener("click", async (event) => {
  const button = event.target.closest("button[data-action]");
  if (!button) {
    return;
  }
  const title = button.dataset.title;
  const action = button.dataset.action;  // "done" or "delete"
  if (action === "delete" && !confirm(`Are you sure you want to delete "${title}"? This cannot be undone.`)) {
    return;
  }
  button.disabled = true;
  try {
    show(tableMessage, await answer(await post(`/groot/api/${action}`, {title})));
    await refreshLists();
    tableMessage.focus();  // the button is gone now, so keyboard users continue from the message
  } catch {
    showOffline(tableMessage);
    button.disabled = false;
  }
});

// The calendar button beside each "When" box shows a date and a time field. A phone opens its own
// calendar and time wheel for them. Each time either one changes, the picked date goes into the box.
function useCalendar(form) {
  const calendar = {
    panel: document.getElementById(`${form}-calendar`),
    button: document.querySelector(`[aria-controls="${form}-calendar"]`),
    date: document.getElementById(`${form}-date`),
    time: document.getElementById(`${form}-time`),
  };
  calendar.button.addEventListener("click", () => {
    const opening = calendar.panel.hidden;
    calendar.panel.hidden = !opening;
    calendar.button.setAttribute("aria-expanded", String(opening));
    if (opening) {
      calendar.date.focus();
      try {
        calendar.date.showPicker();  // the calendar pops up straight away where the browser allows it
      } catch {
        // elsewhere the date field is there to tap
      }
    }
  });
  const box = document.getElementById(`${form}-when`);
  for (const field of [calendar.date, calendar.time]) {
    for (const type of ["input", "change"]) {
      field.addEventListener(type, () => {
        if (calendar.date.value) {  // a time on its own waits for its date
          box.value = pickedWords(calendar.date.value, calendar.time.value);
        }
      });
    }
  }
  return calendar;
}

useCalendar("add");
const editCalendar = useCalendar("edit");

// The Edit box. An Edit button opens it filled in with that deadline.
const editDialog = document.getElementById("edit-dialog");
const editForm = document.getElementById("edit-form");
const editMessage = document.getElementById("edit-message");
let editing = null;  // the deadline being edited: its title, due date and subject as saved

document.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-edit]");
  if (!button) {
    return;
  }
  editing = {title: button.dataset.title, due: button.dataset.due, subject: button.dataset.subject};
  editForm.elements.new_title.value = editing.title;
  editForm.elements.due_date.value = editing.due;
  editForm.elements.subject.value = editing.subject;
  // Its calendar starts closed, at the deadline's own date and time, saved like "2027-11-20 17:00".
  // A date or time field ignores anything else, so a date with no time leaves the time empty.
  const [day, clock = ""] = editing.due.split(" ");
  editCalendar.date.value = day;
  editCalendar.time.value = clock;
  editCalendar.panel.hidden = true;
  editCalendar.button.setAttribute("aria-expanded", "false");
  show(editMessage, {status: "", message: ""});
  editDialog.showModal();
});

document.getElementById("edit-cancel").addEventListener("click", () => editDialog.close());

editForm.addEventListener("submit", async (event) => {
  event.preventDefault();  // keep the box open until Groot says it worked
  const fields = new FormData(editForm);
  const button = editForm.querySelector("button[type=submit]");
  button.disabled = true;
  try {
    // A date left as it was is sent empty, which means "keep it". So a deadline
    // that is already overdue can still be renamed without its old date being refused.
    const due = fields.get("due_date").trim();
    const result = await answer(await post("/groot/api/edit", {
      title: editing.title,
      new_title: fields.get("new_title"),
      due_date: due === editing.due ? "" : due,
      subject: fields.get("subject"),
    }));
    if (result.status === "success") {
      editDialog.close();
      show(tableMessage, result);
      await refreshLists();
      tableMessage.focus();
    } else {
      show(editMessage, result);  // edit_deadline's own message, for example an unclear date
    }
  } catch {
    showOffline(editMessage);
  } finally {
    button.disabled = false;
  }
});

addForm.addEventListener("submit", async (event) => {
  event.preventDefault();  // stay on this page instead of sending the form the old way
  const fields = new FormData(addForm);
  const button = addForm.querySelector("button");
  button.disabled = true;
  try {
    const result = await answer(await post("/groot/api/add", {
      title: fields.get("title"),
      due_date: fields.get("due_date"),
      subject: fields.get("subject"),
    }));
    show(addMessage, result);  // the add_deadline tool's own message, good or bad
    if (result.status === "success") {
      addForm.reset();
      await refreshLists();
    }
  } catch {
    showOffline(addMessage);
  } finally {
    button.disabled = false;
  }
});

// The Save mark form. It is drawn again after every change, so one listener
// on the whole page catches it, the same way as the Mark done buttons.
document.addEventListener("submit", async (event) => {
  if (event.target.id !== "mark-form") {
    return;
  }
  event.preventDefault();
  const form = event.target;
  const fields = new FormData(form);
  const button = form.querySelector("button");
  button.disabled = true;
  try {
    // Text is sent as typed. set_mark checks it is a number from 0 to 100 and explains any problem.
    const result = await answer(await post("/groot/api/mark", {
      title: fields.get("title"),
      mark_percent: fields.get("mark_percent"),
      weight_percent: fields.get("weight_percent"),
    }));
    show(markMessage, result);
    if (result.status === "success") {
      await refreshLists();  // a fresh form and fresh summaries
    }
  } catch {
    showOffline(markMessage);
  } finally {
    button.disabled = false;
  }
});

// The session that week numbers count in, whose university also sets the clock every due time
// uses. A university from the list is saved straight away. "My university is not listed" shows
// fields for the session's dates and the university's city, which have their own Save button.
const CUSTOM_CHOICE = "CUSTOM";
const sessionPicker = document.getElementById("home-session");
const sessionMessage = document.getElementById("session-message");
const customField = document.getElementById("custom-field");
const customWeek1 = document.getElementById("custom-week1");
const customWeeks = document.getElementById("custom-weeks");
const customBreakAfter = document.getElementById("custom-break-after");
const customBreakWeeks = document.getElementById("custom-break-weeks");
const customTimeZone = document.getElementById("custom-time-zone");
const customSave = document.getElementById("custom-save");
const customMessage = document.getElementById("custom-message");

async function saveSession(choice, message) {
  show(message, await answer(await post("/groot/api/session", choice)));
  await refreshLists();  // the "which week is it" line, the clock line and the UTS tip change too
}

sessionPicker.addEventListener("change", async () => {
  customField.hidden = sessionPicker.value !== CUSTOM_CHOICE;
  if (sessionPicker.value === CUSTOM_CHOICE) {
    show(sessionMessage, {
      status: "working",
      message: "Fill in your session's dates and your university's city below, then press Save my session.",
    });
    return;
  }
  sessionPicker.disabled = true;
  try {
    await saveSession({session: sessionPicker.value}, sessionMessage);
  } catch {
    showOffline(sessionMessage);
  } finally {
    sessionPicker.disabled = false;
  }
});

// What is wrong with the typed session, or "" (the same rules as custom_session in calendars.py)
function customProblem() {
  const weeks = Number(customWeeks.value);
  const after = Number(customBreakAfter.value);
  const length = Number(customBreakWeeks.value);
  if (!customWeek1.value) {
    return "Choose a day in week 1.";
  }
  if (!Number.isInteger(weeks) || weeks < 1 || weeks > Number(customWeeks.max)) {
    return `The number of teaching weeks must be from 1 to ${customWeeks.max}.`;
  }
  if (!Number.isInteger(after) || !Number.isInteger(length) || after < 0 || length < 0) {
    return "The break must be given in whole weeks.";
  }
  if ((after === 0) !== (length === 0)) {
    return "Fill in both break boxes, or leave both at 0 for no break.";
  }
  if (after >= weeks) {
    return "The break must come before the last teaching week.";
  }
  if (length > Number(customBreakWeeks.max)) {
    return `The break can be at most ${customBreakWeeks.max} weeks long.`;
  }
  return "";
}

customSave.addEventListener("click", async () => {
  const problem = customProblem();
  if (problem) {
    show(customMessage, {status: "error", message: problem});
    return;
  }
  const weeks = [customWeeks, customBreakAfter, customBreakWeeks].map((input) => Number(input.value)).join(":");
  customSave.disabled = true;
  try {
    await saveSession({session: `CUSTOM:${customWeek1.value}:${weeks}`, time_zone: customTimeZone.value}, customMessage);
  } catch {
    showOffline(customMessage);
  } finally {
    customSave.disabled = false;
  }
});

// This device's own time zone, like "Australia/Perth", or "" if the browser does not say
function deviceTimeZone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "";
  } catch {
    return "";
  }
}

// A time zone's offset from GMT right now, like "GMT+11", to compare two clocks
function offsetNow(zone) {
  const parts = new Intl.DateTimeFormat("en-US", {timeZone: zone, timeZoneName: "shortOffset"}).formatToParts(new Date());
  return parts.find((part) => part.type === "timeZoneName").value;
}

// When this device is on a different clock from the one due times use (say a UTS student at home in
// Singapore for the holidays), say that the deadlines are still right: calendar apps move them to the
// device's own time. Exported, so the website can add the note again after it redraws the line.
export function noteDeviceClock() {
  const line = document.getElementById("clock-line");
  const device = deviceTimeZone();
  if (!line || !device || line.querySelector(".device-clock")) {
    return;
  }
  let differs = false;
  try {
    differs = offsetNow(line.dataset.zone) !== offsetNow(device);
  } catch {}
  if (differs) {
    const note = "This device is on a different clock. Your calendar app shows each deadline at the matching time where you are.";
    line.append(" ", element("span", note, "device-clock"));
  }
}

// The city picker also offers this device's own time zone, when it is not one of its cities
const thisDevice = deviceTimeZone();
if (thisDevice && ![...customTimeZone.options].some((option) => option.value === thisDevice)) {
  customTimeZone.prepend(new Option(`This device's time zone (${thisDevice.replaceAll("_", " ")})`, thisDevice));
}
noteDeviceClock();

exportButton.addEventListener("click", async () => {
  exportButton.disabled = true;
  try {
    const response = await post("/groot/api/export", {});
    if ((response.headers.get("Content-Type") || "").startsWith("text/calendar")) {
      download(await response.blob(), "deadlines.ics");
      show(topMessage, {
        status: "success",
        message:
          "Downloaded deadlines.ics. Open it to add your unfinished deadlines to your calendar. " +
          "Can't find it? See \"On a phone, or using Google Calendar?\" just below.",
      });
      await refreshLists();  // the "export again" note goes away
    } else {
      show(topMessage, await answer(response));  // for example, nothing to export yet
    }
  } catch {
    showOffline(topMessage);
  } finally {
    exportButton.disabled = false;
  }
});

// The calendar reminder times. A change is saved straight away, and the closed picker's line is updated.
const reminderPicker = document.getElementById("reminder-picker");
const reminderSummary = document.getElementById("reminder-summary");
const reminderMessage = document.getElementById("reminder-message");

// "1 day", "1 day and 5 hours", "1 day, 5 hours and 30 minutes"
function joinWords(words) {
  return words.length < 2 ? words.join("") : `${words.slice(0, -1).join(", ")} and ${words.at(-1)}`;
}

reminderPicker.addEventListener("change", async () => {
  const boxes = [...reminderPicker.querySelectorAll("input[name=reminder]")];
  const chosen = boxes.filter((box) => box.checked);
  boxes.forEach((box) => (box.disabled = true));
  try {
    const result = await answer(await post("/groot/api/reminders", {reminders: chosen.map((box) => box.value)}));
    show(reminderMessage, result);
    if (result.status === "success") {
      const words = chosen.map((box) => box.parentElement.textContent.trim());
      reminderSummary.textContent = words.length ? `Calendar reminders: ${joinWords(words)} before` : "Calendar reminders: off";
      await refreshLists();  // the calendar now needs exporting again
    }
  } catch {
    showOffline(reminderMessage);
  } finally {
    boxes.forEach((box) => (box.disabled = false));
  }
});

// "Add many at once": check the pasted list first, then add the lines that are ready
const pasteForm = document.getElementById("paste-form");
const pasteText = document.getElementById("paste-text");
const pasteAdd = document.getElementById("paste-add");
const pasteMessage = document.getElementById("paste-message");
const pasteRows = document.getElementById("paste-rows");
let pasteLines = [];  // the checked lines the box holds now, in order, so a picked date can go into its own line

// One list item per line, built with textContent, so nothing pasted can turn into HTML.
// A line that can be added but whose note says to check its date stands out ("doubt").
// A line that can't be added because of its date, like a chatbot's "no date", gets a calendar.
// A chatbot's comment is left out, which is not a problem to fix, so its note is not red.
function showRows(rows) {
  pasteRows.replaceChildren(
    ...rows.map((row) => {
      const item = element("li", "", row.ok ? (row.doubt ? "ok doubt" : "ok") : row.comment ? "" : "problem");
      const subject = row.subject ? ` (${row.subject})` : "";
      const what = row.title ? `${row.title}: ${row.due || "no date yet"}${subject}` : `Line ${row.line}: ${row.text}`;
      item.append(element("span", what, "row-what"));
      if (row.message) {
        item.append(element("span", row.message, "row-note"));
      }
      if (!row.ok && row.title && !row.due) {
        item.append(rowCalendar(row));
      }
      return item;
    }),
  );
}

// A Date and a Time field for one line, and a button that puts the picked date into that line and checks the list again
function rowCalendar(row) {
  const date = Object.assign(document.createElement("input"), {type: "date", id: `row-date-${row.line}`});
  const time = Object.assign(document.createElement("input"), {type: "time", id: `row-time-${row.line}`});
  const use = element("button", "Use this date", "secondary");
  use.type = "button";
  use.disabled = true;  // until a date is picked
  use.append(element("span", `: ${row.title}`, "visually-hidden"));
  for (const field of [date, time]) {
    for (const type of ["input", "change"]) {
      field.addEventListener(type, () => {
        use.disabled = !date.value;
      });
    }
  }
  use.addEventListener("click", async () => {
    if (!pasteLines.includes(row)) {
      return;  // the box has changed since this line was checked
    }
    const words = pickedWords(date.value, time.value);
    pasteText.value = pasteLines.map((line) => (line === row ? lineWith(row, words) : line.text)).join("\n");
    try {
      await checkPaste();
      // On to the next line still to pick a date for, or to Add these when none is left
      const next = pasteRows.querySelector(".row-calendar input");
      (next || (pasteAdd.hidden ? null : pasteAdd))?.focus();
    } catch {
      showOffline(pasteMessage);
    }
  });
  const calendar = element("div", "", "calendar row-calendar");
  calendar.append(labelled(date, "Date", "", row.title), labelled(time, "Time", "(optional)", row.title), use);
  // Enter in the Date or Time field means Use this date, not Check the list, which would lose the picked date
  calendar.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target !== use) {
      event.preventDefault();
      use.click();
    }
  });
  return calendar;
}

// A field with its label above it. Hidden words name the line, for a screen reader going down the list.
function labelled(field, text, optional, title) {
  const label = element("label", text);
  label.htmlFor = field.id;
  if (optional) {
    label.append(" ", element("span", optional, "optional"));
  }
  label.append(element("span", ` for ${title}`, "visually-hidden"));
  const box = document.createElement("div");
  box.append(label, field);
  return box;
}

// The line again, with the picked date in place of the old one. A title or subject with a | in it
// came from a line split at tabs, so a tab keeps it whole.
function lineWith(row, words) {
  const separator = `${row.title}${row.subject}`.includes("|") ? "\t" : " | ";
  return [row.title, words, row.subject].filter(Boolean).join(separator);
}

async function sendPaste(save) {
  const result = await answer(await post("/groot/api/paste", {text: pasteText.value, save}));
  show(pasteMessage, result);
  showRows(result.rows || []);
  return result;
}

// Check the list without saving anything, and show Add these when a line is ready
async function checkPaste() {
  const sent = pasteText.value;
  const result = await sendPaste(false);
  pasteLines = result.rows || [];
  pasteAdd.hidden = !pasteLines.some((row) => row.ok);
  if (pasteText.value !== sent) {
    forgetLines();  // the box changed while Groot was checking it
  }
}

// After any change to the list, it has to be checked again before adding. The lines' calendars
// go until then too, since each one belongs to a line as it was checked.
function forgetLines() {
  pasteAdd.hidden = true;
  pasteLines = [];
  for (const calendar of pasteRows.querySelectorAll(".row-calendar")) {
    calendar.remove();
  }
}

pasteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  try {
    await checkPaste();
  } catch {
    showOffline(pasteMessage);
  }
});

pasteText.addEventListener("input", forgetLines);

pasteAdd.addEventListener("click", async () => {
  pasteAdd.disabled = true;
  try {
    const result = await sendPaste(true);
    pasteLines = (result.rows || []).filter((row) => !row.ok && !row.comment);
    if ((result.rows || []).length) {
      // Keep only the lines still to fix (like a chatbot's "no date" lines), so checking again skips the added ones.
      // Its comments go too: left alone in the box, with no list around it, one could pass for a typed deadline.
      pasteText.value = pasteLines.map((row) => row.text).join("\n");
    }
    pasteAdd.hidden = true;
    await refreshLists();
  } catch {
    showOffline(pasteMessage);
  } finally {
    pasteAdd.disabled = false;
  }
});

// "Copy this prompt": the prompt for an AI chatbot (PROMPT in deadline_agent/paste.py), also shown under "See the prompt"
const copyPromptButton = document.getElementById("copy-prompt-button");
const promptBox = document.getElementById("prompt-box");
const promptText = document.getElementById("prompt-text");
const copyPromptMessage = document.getElementById("copy-prompt-message");

copyPromptButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(promptText.textContent);
    show(copyPromptMessage, {status: "success", message: "Copied. Now paste it into an AI chatbot, and add your outline."});
  } catch {
    // Some in-app browsers refuse, and plain http pages have no clipboard: select it, to copy by hand
    promptBox.open = true;
    getSelection().selectAllChildren(promptText);
    show(copyPromptMessage, {status: "error", message: "This browser didn't allow copying. The prompt is selected below, so copy it from there."});
  }
});

// The website's "Let an AI chatbot list every deadline" link opens "Add many at once" as it jumps there
document.getElementById("outline-link")?.addEventListener("click", () => {
  document.getElementById("paste-box").open = true;
});

// Hand a file to the browser to save, the same as clicking a download link.
function download(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  // Free the file's memory once the browser has had time to start saving it
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}
