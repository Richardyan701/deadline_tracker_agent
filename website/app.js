// Groot's website. It runs Groot's own Python code in this browser with Pyodide,
// so the deadlines, the dates and the page are exactly the laptop version's.
// Nothing is sent anywhere: the deadlines are kept in this browser's storage.
//
// home.js (the laptop version's script) asks a server for everything. Here,
// fetch() is swapped for a version that hands those requests to web/browser.py
// instead, then copies the deadlines file into this browser's storage.
import {loadPyodide} from "https://cdn.jsdelivr.net/pyodide/v314.0.7/full/pyodide.mjs";
import {show} from "./static/common.js";

const CODE = "/home/pyodide/groot-code";  // Groot's Python files, inside Pyodide's memory
const DATA = "/home/pyodide/groot-data";  // the deadlines file and the chosen session
const FILES = {deadlines: `${DATA}/deadlines.json`, settings: `${DATA}/groot_settings.json`};
// Where each file is kept in this browser's storage
const KEYS = {deadlines: "groot-deadlines", settings: "groot-settings"};
const LAST_BACKUP = "groot-last-backup";
const INSTALL_SEEN = "groot-install-tip-seen";
const MOVE_SEEN = "groot-move-tip-seen";
const IN_APP_DECLINED = "groot-in-app-declined";  // "No, stay here", for this visit only
const FLASH = "groot-flash";  // a message to show after the page reloads
// The parts of the page drawn again after a change. The same list as refreshLists in home.js.
export const REDRAWN = ["heads-up", "due-soon-list", "deadline-table", "grades", "week-line", "uts-tip", "export-nudge", "clock-line", "next-step", "export-help"];
// The requests that change something, so they are saved straight after.
// export is one too: it notes what the calendar app now has.
const CHANGES = new Set([
  "add", "done", "delete", "edit", "mark", "session", "reminders", "paste", "export", "restore", "sample", "removeexamples", "merge",
]);
const NOT_KEPT =
  "This browser is blocking Groot's storage (for example in a private window), " +
  "so your deadlines will be gone when you close this page.";

// localStorage or sessionStorage, or null when the browser blocks it
function storage(kind) {
  try {
    const store = window[kind];
    store.getItem("groot-test");
    return store;
  } catch {
    return null;
  }
}
const local = storage("localStorage");
const session = storage("sessionStorage");

let pyodide;
let browser;  // web/browser.py
let homeScript;  // web/static/home.js, once it has loaded
let askedToKeep = false;

// This device's own time zone, like "Australia/Perth". Groot uses it until the student chooses a
// university, whose own clock every due time then uses (see place in deadline_agent/tools.py).
function deviceTimeZone() {
  try {
    return Intl.DateTimeFormat().resolvedOptions().timeZone || "";
  } catch {
    return "";
  }
}

// How long each part of starting took, in milliseconds, shown with ?timing at the end of the address
const timing = {};

// Groot's own Python files, all fetched at once while Pyodide starts (one after another took longer)
async function fetchGrootFiles() {
  const files = await (await fetch("py-files.json")).json();
  return Promise.all(files.map(async (path) => {
    const response = await fetch(`py/${path}`);
    if (!response.ok) {
      throw new Error(`could not load ${path}`);
    }
    return [path, await response.text()];
  }));
}

async function start() {
  const begun = performance.now();
  const grootFiles = fetchGrootFiles();
  grootFiles.catch(() => {});  // awaited below; this only stops an early failure being reported twice
  pyodide = await loadPyodide();
  timing.pyodide = performance.now() - begun;
  // the world's time zones, for every university's clock, fetched alongside Groot's files
  const [files] = await Promise.all([grootFiles, pyodide.loadPackage("tzdata")]);
  timing.files = performance.now() - begun - timing.pyodide;
  for (const [path, text] of files) {
    const full = `${CODE}/${path}`;
    pyodide.FS.mkdirTree(full.slice(0, full.lastIndexOf("/")));
    pyodide.FS.writeFile(full, text);
  }
  // Groot reads the laptop's .env file with python-dotenv. The website has no .env file, so this stands in for it.
  pyodide.FS.writeFile(`${CODE}/dotenv.py`, "def dotenv_values(*args, **kwargs):\n    return {}\n");
  pyodide.FS.mkdirTree(DATA);
  for (const [name, path] of Object.entries(FILES)) {
    const saved = local && local.getItem(KEYS[name]);
    if (saved) {
      pyodide.FS.writeFile(path, saved);
    }
  }
  pyodide.runPython(`
import os, sys
sys.path.insert(0, ${JSON.stringify(CODE)})
os.environ["DEADLINES_FILE"] = ${JSON.stringify(FILES.deadlines)}
os.environ["DEADLINES_ICS_FILE"] = ${JSON.stringify(`${DATA}/deadlines.ics`)}
os.environ["GROOT_TIME_ZONE"] = ${JSON.stringify(deviceTimeZone())}
`);
  const pythonStart = performance.now();
  browser = pyodide.pyimport("web.browser");
  timing.python = performance.now() - pythonStart;
}

// While Groot loads, show what is due next from this browser's saved deadlines, so there is something to
// read straight away. It is only a preview, as typed: the real page replaces it.
function showSavedWhileLoading() {
  let saved = [];
  try {
    saved = JSON.parse((local && local.getItem(KEYS.deadlines)) || "[]");
  } catch {
    return;
  }
  const now = new Date();
  const next = (Array.isArray(saved) ? saved : [])
    .filter((d) => d && !d.done && typeof d.due_date === "string" && typeof d.title === "string")
    .map((d) => ({title: d.title, when: new Date(d.due_date.length === 10 ? `${d.due_date}T23:59` : d.due_date.replace(" ", "T"))}))
    .filter((d) => !Number.isNaN(d.when.getTime()) && d.when >= now)
    .sort((a, b) => a.when - b.when)
    .slice(0, 5);
  if (!next.length) {
    return;
  }
  const box = document.getElementById("loading");
  const heading = document.createElement("h2");
  heading.textContent = "Coming up";
  const list = document.createElement("ul");
  list.className = "coming-up";
  for (const d of next) {
    const item = document.createElement("li");
    const when = d.when.toLocaleString("en-AU", {weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit"});
    item.textContent = `${d.title}: ${when}`;
    list.append(item);
  }
  box.append(heading, list);
}

// With ?timing in the address, say how long each part of starting took, to find what makes it slow
function showTiming() {
  timing.draw = performance.now() - timing.drawStart;
  const seconds = (ms) => (ms / 1000).toFixed(1);
  const total = performance.now() - timing.pageStart;
  const text =
    `Groot started in ${seconds(total)} s: Pyodide ${seconds(timing.pyodide)} s, ` +
    `Groot's files and time zones ${seconds(timing.files)} s, Python ${seconds(timing.python)} s, page ${seconds(timing.draw)} s.`;
  console.info(text);
  if (new URLSearchParams(location.search).has("timing")) {
    const line = document.createElement("p");
    line.className = "hint";
    line.textContent = text;
    document.querySelector(".site-footer").append(line);
  }
}

// Copy the deadlines file and the chosen session into this browser's storage. False if it is blocked.
function save() {
  if (!local) {
    return false;
  }
  try {
    for (const [name, path] of Object.entries(FILES)) {
      if (pyodide.FS.analyzePath(path).exists) {
        local.setItem(KEYS[name], pyodide.FS.readFile(path, {encoding: "utf8"}));
      }
    }
  } catch {
    return false;
  }
  if (!askedToKeep && navigator.storage && navigator.storage.persist) {
    // Ask the browser to keep Groot's data even when the device runs low on space. Some browsers always say no.
    askedToKeep = true;
    navigator.storage.persist().catch(() => {});
  }
  return true;
}

// Run one request in web/browser.py, the way app.py answers it on the laptop
function run(action, body = "{}") {
  let result;
  try {
    result = JSON.parse(browser.handle_json(action, body));
  } catch (error) {
    console.error(error);
    return {status: "error", message: "Something went wrong inside Groot. Reload the page and try again."};
  }
  if (CHANGES.has(action) && result.status === "success" && !save()) {
    result.message += ` But ${NOT_KEPT.charAt(0).toLowerCase()}${NOT_KEPT.slice(1)}`;
  }
  if (CHANGES.has(action)) {
    offerCopy();
  }
  return result;
}

const json = (result) => new Response(JSON.stringify(result), {headers: {"Content-Type": "application/json"}});

// Answer home.js's requests here, instead of over the internet
const realFetch = window.fetch.bind(window);
window.fetch = async (input, init = {}) => {
  const url = typeof input === "string" ? input : input.url;
  if (url === "/groot") {
    const page = `<!doctype html><html><body>${browser.home_html()}</body></html>`;
    return new Response(page, {headers: {"Content-Type": "text/html; charset=utf-8"}});
  }
  const match = /^\/groot\/api\/([a-z]+)$/.exec(url);
  if (!match) {
    return realFetch(input, init);
  }
  const result = run(match[1], typeof init.body === "string" ? init.body : "{}");
  if (match[1] === "export" && result.calendar) {
    return new Response(result.calendar, {headers: {"Content-Type": "text/calendar; charset=utf-8"}});
  }
  return json(result);
};

// Draw the lists again from the deadlines, like refreshLists in home.js
async function redraw() {
  const fresh = new DOMParser().parseFromString(await (await fetch("/groot")).text(), "text/html");
  for (const id of REDRAWN) {
    document.getElementById(id).replaceWith(fresh.getElementById(id));
  }
  homeScript?.afterRedraw(fresh);  // the Grades section's hidden state and the clock line's note
}

// Hand a file to the browser to save, the same as clicking a download link
function download(blob, name) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 10000);
}

function daysSince(time) {
  return Math.floor((Date.now() - Number(time)) / 86400000);
}

// The buttons in "Your data in this browser"
function setUpWebsiteButtons() {
  const message = document.getElementById("browser-message");
  if (!local) {
    show(message, {status: "error", message: NOT_KEPT});
  }

  document.getElementById("backup-button").addEventListener("click", () => {
    const result = run("backup");
    if (result.status !== "success") {
      show(message, result);
      return;
    }
    const today = new Date().toLocaleDateString("en-CA");  // like 2026-11-24, in the student's own time
    download(new Blob([result.backup], {type: "application/json"}), `groot-backup-${today}.json`);
    try {
      local.setItem(LAST_BACKUP, String(Date.now()));
    } catch {}
    show(message, {status: "success", message: `${result.message} Keep the file somewhere safe, like your cloud drive.`});
  });

  document.getElementById("restore-input").addEventListener("change", async (event) => {
    const file = event.target.files[0];
    event.target.value = "";  // so choosing the same file again still works
    if (!file) {
      return;
    }
    if (file.size > 2_000_000) {
      show(message, {status: "error", message: "That file is too big to be a Groot backup, so nothing was changed."});
      return;
    }
    if (!confirm("Replace the deadlines in this browser with the ones in this backup?")) {
      return;
    }
    const result = run("restore", JSON.stringify({backup: await file.text()}));
    if (result.status === "success") {
      // Start again, so every part of the page (including the session picker) shows the restored data
      try {
        session.setItem(FLASH, result.message);
      } catch {}
      location.reload();
    } else {
      show(message, result);
    }
  });

  document.getElementById("copy-move-button").addEventListener("click", () => copyDeadlines(message));
  document.getElementById("paste-move-button").addEventListener("click", () => pasteDeadlines(message));
  document.getElementById("move-add").addEventListener("click", () => addMoved(document.getElementById("move-text").value, message));
  document.getElementById("install-copy").addEventListener("click", () => copyDeadlines(document.getElementById("install-message")));

  const sampleMessage = document.getElementById("sample-message");
  document.getElementById("sample-button").addEventListener("click", async () => {
    const result = run("sample");
    show(sampleMessage, result);
    if (result.status === "success") {
      document.getElementById("home-session").value = result.session;  // it may have moved to the next semester
      await redraw();
    }
  });

  document.getElementById("remove-examples-button").addEventListener("click", async () => {
    const result = run("removeexamples");
    show(sampleMessage, result);
    if (result.status === "success") {
      await redraw();
    }
  });
}

// The iPhone tip offers to copy the deadlines only once there are some to copy
function offerCopy() {
  let count = 0;
  try {
    count = JSON.parse(local.getItem(KEYS.deadlines) || "[]").length;
  } catch {}
  document.getElementById("install-move").hidden = count === 0;
  document.getElementById("install-copy").hidden = count === 0;
}

// On an iPhone or iPad, suggest adding Groot to the Home Screen, where Safari does not erase its data.
// iPads say they are Macs, so a Mac with a touch screen counts as an iPad.
function suggestHomeScreen() {
  const apple = /iPhone|iPad|iPod/.test(navigator.userAgent) || (/Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1);
  const installed = navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
  let seen = null;
  try {
    seen = local.getItem(INSTALL_SEEN);
  } catch {}
  const tip = document.getElementById("install-tip");
  // Inside a social app there is no Add to Home Screen, and offerRealBrowser already asks to leave
  tip.hidden = !apple || installed || seen === "yes" || inAppName() !== "";
  offerCopy();
  document.getElementById("install-ok").addEventListener("click", () => {
    tip.hidden = true;
    try {
      local.setItem(INSTALL_SEEN, "yes");
    } catch {}
  });
}

// A gentle reminder to download a backup, once there is something worth keeping
function remindAboutBackups() {
  const top = document.getElementById("top-message");
  let flash = null;
  let count = 0;
  let last = null;
  try {
    flash = session.getItem(FLASH);
    session.removeItem(FLASH);
  } catch {}
  if (flash) {
    show(top, {status: "success", message: flash});
    return;
  }
  try {
    count = JSON.parse(local.getItem(KEYS.deadlines) || "[]").length;
    last = local.getItem(LAST_BACKUP);
  } catch {}
  if (count === 0) {
    return;
  }
  if (!last) {
    show(top, {status: "working", message: "Tip: download a backup now and then. The button is at the bottom of the page."});
  } else if (daysSince(last) >= 7) {
    show(top, {status: "working", message: `Your last backup was ${daysSince(last)} days ago. "Download backup" is at the bottom of this page.`});
  }
}

// A link tapped inside a social app opens in that app's own browser, which keeps its own storage, so
// deadlines saved there may be missing next time. Each app's browser names itself in navigator.userAgent.
// "; wv)" is Android's built-in browser view, used by most other Android apps. Some, like Discord or X on
// an iPhone, use a Safari view that looks just like Safari, so they cannot be told apart.
const IN_APP = [
  [/Instagram/, "Instagram"], [/FBAN\/Messenger|MessengerForiOS|Orca-Android/, "Messenger"],
  [/FBAN|FBAV|FB_IAB|FBIOS/, "Facebook"], [/MicroMessenger/, "WeChat"], [/Telegram/, "Telegram"],
  [/Line\//, "LINE"], [/KAKAOTALK/i, "KakaoTalk"], [/Discord/, "Discord"], [/musical_ly|TikTok|Bytedance/, "TikTok"],
  [/Snapchat/, "Snapchat"], [/LinkedInApp/, "LinkedIn"], [/Twitter/, "X"], [/Pinterest/, "Pinterest"],
  [/Reddit/, "Reddit"], [/Barcelona/, "Threads"], [/WhatsApp/, "WhatsApp"], [/; wv\)/, "another app"],
];

export function inAppName(agent = navigator.userAgent) {
  const found = IN_APP.find(([pattern]) => pattern.test(agent));
  return found ? found[1] : "";
}

// Try to hand this page to the device's own browser. Android apps follow an "intent" link to the default
// browser, LINE has its own switch, and on an iPhone "x-safari-https" asks for Safari. Some apps block all
// of these, so if the page is still showing a moment later, say how to do it by hand.
function openInBrowser() {
  const page = `${location.host}${location.pathname}${location.search}`;
  if (/Line\//.test(navigator.userAgent)) {
    const url = new URL(location.href);
    url.searchParams.set("openExternalBrowser", "1");
    location.href = url.toString();
  } else if (/Android/.test(navigator.userAgent)) {
    location.href = `intent://${page}#Intent;scheme=https;action=android.intent.action.VIEW;end`;
  } else {
    location.href = `x-safari-https://${page}`;
  }
  setTimeout(() => {
    if (document.visibilityState === "visible") {
      document.getElementById("inapp-manual").hidden = false;
    }
  }, 1500);
}

// Ask, before Groot even loads, whether to move to the student's own browser
function offerRealBrowser() {
  const name = inAppName();
  let declined = null;
  try {
    declined = session.getItem(IN_APP_DECLINED);
  } catch {}
  if (!name || declined) {
    return;
  }
  document.getElementById("inapp-name").textContent = name;
  const tip = document.getElementById("inapp-tip");
  tip.hidden = false;
  document.getElementById("inapp-yes").addEventListener("click", openInBrowser);
  document.getElementById("inapp-no").addEventListener("click", () => {
    tip.hidden = true;
    try {
      session.setItem(IN_APP_DECLINED, "yes");
    } catch {}
  });
  document.getElementById("inapp-copy").addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(location.href);
      document.getElementById("inapp-copy").textContent = "Link copied";
    } catch {}
  });
}

// Moving deadlines between Safari and the Home Screen icon, which keep separate storage on an iPhone:
// copy them to the clipboard in one, paste them in the other. They only travel through this device.
async function copyDeadlines(message) {
  const result = run("backup");
  if (result.status !== "success") {
    show(message, result);
    return;
  }
  try {
    await navigator.clipboard.writeText(result.backup);
    show(message, {status: "success", message: "Copied. Now open Groot from your Home Screen icon and press Paste my deadlines."});
  } catch {
    show(message, {status: "error", message: "This browser didn't allow copying. Use Download backup, then Restore a backup in the other one."});
  }
}

async function pasteDeadlines(message) {
  let text = "";
  try {
    text = await navigator.clipboard.readText();
  } catch {}
  if (!text) {
    // Reading the clipboard was refused or isn't supported: paste into the box by hand instead
    document.getElementById("move-box").hidden = false;
    document.getElementById("move-box").scrollIntoView({block: "center"});
    show(message, {status: "working", message: "Touch and hold in the box, choose Paste, then press Add these."});
    return;
  }
  addMoved(text, message);
}

function addMoved(text, message) {
  const result = run("merge", JSON.stringify({backup: text}));
  if (result.status === "success") {
    try {
      session.setItem(FLASH, result.message);  // shown after the reload, like a restored backup
      local.setItem(MOVE_SEEN, "yes");
    } catch {}
    location.reload();
  } else {
    show(message, result);
  }
}

// In a Home Screen icon that has no deadlines yet, offer to paste them from Safari
function suggestMove() {
  const installed = navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
  let count = 0;
  let seen = null;
  try {
    count = JSON.parse(local.getItem(KEYS.deadlines) || "[]").length;
    seen = local.getItem(MOVE_SEEN);
  } catch {}
  const tip = document.getElementById("move-tip");
  tip.hidden = !installed || count > 0 || seen === "yes";
  const message = document.getElementById("move-tip-message");
  document.getElementById("move-tip-paste").addEventListener("click", () => pasteDeadlines(message));
  document.getElementById("move-tip-no").addEventListener("click", () => {
    tip.hidden = true;
    try {
      local.setItem(MOVE_SEEN, "yes");
    } catch {}
  });
}

try {
  timing.pageStart = performance.now();
  offerRealBrowser();  // first, so nobody waits for Groot to load in the wrong browser
  showSavedWhileLoading();
  await start();
  timing.drawStart = performance.now();
  const groot = document.getElementById("groot");
  groot.hidden = true;  // until its buttons work: a click before home.js has loaded would do nothing
  groot.innerHTML = browser.home_html();
  homeScript = await import("./static/home.js");  // the laptop version's own script, which now talks to browser.py
  setUpWebsiteButtons();
  groot.hidden = false;
  document.getElementById("loading").remove();
  suggestHomeScreen();
  suggestMove();
  remindAboutBackups();
  showTiming();
} catch (error) {
  console.error(error);
  const loading = document.getElementById("loading");
  loading.replaceChildren();
  const note = document.createElement("p");
  note.textContent =
    "Groot could not start. Check your internet connection, then reload the page. If it still does not start, " +
    "this browser may be too old: Groot needs Safari 16.4 or newer (on an iPhone, iOS 16.4), or a recent " +
    "Chrome, Edge or Firefox. Any deadlines you saved are still in this browser.";
  note.className = "message error";
  loading.append(note);
}
