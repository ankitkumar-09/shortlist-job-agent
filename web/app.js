"use strict";

const byId = id => document.getElementById(id);
const emptySession = () => ({preferences: {}, turns: [], results: [], answer: ""});
const ui = {session: emptySession(), busy: false, ready: false, detailRequest: 0};
const number = new Intl.NumberFormat();

function node(tag, text, style) {
  const element = document.createElement(tag);
  if (text !== undefined && text !== null) element.textContent = text;
  if (style) element.className = style;
  return element;
}

function action(label, run, style = "text-button") {
  const button = node("button", label, style);
  button.type = "button";
  button.addEventListener("click", run);
  return button;
}

async function api(path, options = {}) {
  const response = await fetch(path, {credentials: "same-origin", cache: "no-store", ...options});
  if (!response.ok) {
    let detail = "";
    try {
      const body = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
    } catch { /* The server can return a non-JSON error page. */ }
    throw new Error(detail || `Request failed (HTTP ${response.status}).`);
  }
  if (response.status === 204) return null;
  const raw = await response.text();
  return raw ? JSON.parse(raw) : null;
}

function showNotice(message = "", retry) {
  const notice = byId("notice");
  notice.replaceChildren();
  notice.hidden = !message;
  if (!message) return;
  notice.append(document.createTextNode(message));
  if (retry) notice.append(action("Retry", retry));
}

function controls() {
  const blocked = ui.busy || !ui.ready;
  byId("submit-button").disabled = blocked;
  byId("reset-button").disabled = blocked;
  byId("history-button").disabled = blocked;
  byId("search-input").disabled = blocked;
  byId("suggestions").querySelectorAll("button").forEach(button => { button.disabled = blocked; });
  byId("submit-label").textContent = ui.busy ? "Searching…" : ui.session.turns.length ? "Update matches" : "Find matches";
  byId("matches").setAttribute("aria-busy", String(blocked));
}

function postingLink(url) {
  try {
    const target = new URL(url);
    if (!["https:", "http:"].includes(target.protocol) || target.username || target.password) return null;
    const link = node("a", "Source posting");
    link.href = target.href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  } catch { return null; }
}

function metadata(values) {
  const row = node("div", null, "metadata");
  for (const value of values.filter(Boolean)) row.append(node("span", value));
  return row;
}

function excerpt(text) {
  const figure = node("figure", null, "evidence");
  figure.append(node("figcaption", "From the posting"), node("blockquote", text));
  return figure;
}

function openPanel(title) {
  ui.detailRequest += 1;
  byId("panel-title").textContent = title;
  const body = byId("panel-body");
  body.replaceChildren();
  if (!byId("panel").open) byId("panel").showModal();
  return body;
}

function displayDate(value, includeTime = false) {
  if (!value) return "";
  const date = new Date(value);
  if (!Number.isFinite(date.getTime())) return "";
  return date.toLocaleString(undefined, includeTime
    ? {dateStyle: "medium", timeStyle: "short"}
    : {dateStyle: "medium"});
}

async function showDetail(job) {
  const body = openPanel(job.title);
  const request = ui.detailRequest;
  body.append(node("p", "Loading posting…", "muted"));
  try {
    const detail = await api("/api/jobs/" + encodeURIComponent(job.id));
    if (ui.detailRequest !== request || !byId("panel").open) return;
    body.replaceChildren(metadata([detail.company, detail.location]));
    if (job.evidence) body.append(excerpt(job.evidence));
    if (job.eligibility) body.append(node("p", job.eligibility, "eligibility"));
    if (detail.description) body.append(node("p", detail.description, "description"));
    const seen = displayDate(detail.first_seen);
    if (seen) body.append(node("p", "First indexed " + seen, "muted"));
    const link = postingLink(detail.url);
    if (link) body.append(link);
  } catch (error) {
    if (ui.detailRequest !== request || !byId("panel").open) return;
    body.replaceChildren(node("p", "Could not load the posting. " + error.message), action("Retry", () => showDetail(job)));
    const link = postingLink(job.url);
    if (link) {
      const source = node("p");
      source.append(link);
      body.append(source);
    }
  }
}

function jobCard(job) {
  const card = node("article", null, "posting");
  card.append(metadata([job.company, job.location]));
  const title = node("h3");
  title.append(action(job.title, () => showDetail(job), ""));
  card.append(title);
  if (job.evidence) card.append(excerpt(job.evidence));
  if (job.eligibility) card.append(node("p", job.eligibility, "eligibility"));
  const links = node("div", null, "actions");
  links.append(action("View details", () => showDetail(job)));
  const link = postingLink(job.url);
  if (link) links.append(link);
  card.append(links);
  return card;
}

function showPreferences(prefs) {
  const list = byId("preferences");
  list.replaceChildren();
  const rows = [
    ["Focus", prefs.query], ["Location", prefs.location], ["Country", prefs.country],
    ["Remote", {only: "Required", include: "Included", onsite: "On-site only"}[prefs.remote]],
    ["Role type", prefs.internship === true ? "Internship" : ""],
    ["First seen", prefs.new_days > 0 ? `Past ${prefs.new_days} ${prefs.new_days === 1 ? "day" : "days"}` : ""]
  ];
  for (const [label, value] of rows) {
    if (!value) continue;
    const row = node("div");
    row.append(node("dt", label), node("dd", value));
    list.append(row);
  }
  byId("preference-empty").hidden = list.childElementCount > 0;
  byId("reset-button").hidden = !ui.session.turns.length && !list.childElementCount;
}

function render() {
  const {preferences, turns, results, answer} = ui.session;
  const searched = Boolean(turns.length || results.length || answer);
  byId("prompt-label").textContent = searched ? "Refine your search" : "What are you looking for?";
  byId("search-input").placeholder = searched
    ? "Add a location, change a skill, or ask for newer openings."
    : "Find backend internships in Bengaluru where I can use Python and SQL.";
  byId("suggestions").hidden = searched;
  const count = `${results.length} ${results.length === 1 ? "opening" : "openings"}`;
  byId("result-count").textContent = searched ? count : "";
  byId("answer").textContent = answer;
  byId("answer").hidden = !answer;
  byId("search-status").textContent = searched ? `${count} returned.` : "";
  const list = byId("results");
  list.replaceChildren();
  if (results.length) {
    list.append(...results.map(jobCard));
  } else {
    const box = node("div", null, "empty");
    const icon = node("span", null, "sheet-icon");
    icon.setAttribute("aria-hidden", "true");
    box.append(icon, node("p", searched ? "No matches. Try broadening a location or role preference." : "Matching openings will appear here after your first search."));
    list.append(box);
  }
  showPreferences(preferences);
  controls();
}

async function restore() {
  ui.ready = false;
  controls();
  showNotice();
  try {
    const saved = await api("/api/session");
    ui.session = {...emptySession(), ...saved};
    ui.ready = true;
    render();
  } catch (error) {
    byId("results").replaceChildren(node("div", "Your search history is unavailable.", "empty"));
    byId("matches").setAttribute("aria-busy", "false");
    showNotice("Could not open your workspace. " + error.message, restore);
  }
}

async function indexStatus() {
  const footer = byId("index-footer");
  footer.textContent = "Checking index…";
  try {
    const status = await api("/api/status");
    byId("openings").textContent = number.format(status.active_jobs);
    const boards = typeof status.boards === "number" ? status.boards : Object.keys(status.boards || {}).length;
    byId("boards").textContent = number.format(boards);
    const date = displayDate(status.updated_at, true);
    footer.textContent = date ? "Updated " + date : "Awaiting first index update";
  } catch (error) {
    byId("openings").textContent = "—";
    byId("boards").textContent = "—";
    footer.replaceChildren(document.createTextNode("Index status unavailable."), action("Retry", indexStatus));
  }
}

async function submit(event) {
  event.preventDefault();
  if (ui.busy || !ui.ready) return;
  const input = byId("search-input");
  const message = input.value.trim();
  if (!message) { input.focus(); return; }
  ui.busy = true;
  showNotice();
  controls();
  byId("search-status").textContent = "Searching openings…";
  try {
    const response = await api("/api/chat", {
      method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({message})
    });
    ui.session = {
      preferences: response.preferences || {}, results: response.results || [], answer: response.answer || "",
      turns: response.turns || [...ui.session.turns, {query: message, answer: response.answer || ""}]
    };
    input.value = "";
    render();
  } catch (error) {
    byId("search-status").textContent = "Search failed.";
    showNotice("Could not complete the search. " + error.message);
  } finally {
    ui.busy = false;
    controls();
    input.focus({preventScroll: true});
  }
}

function showHistory() {
  const body = openPanel("Search history");
  if (!ui.session.turns.length) {
    body.append(node("p", "Your searches and follow-ups will appear here."));
    return;
  }
  for (const turn of [...ui.session.turns].reverse()) {
    const entry = node("article", null, "history-entry");
    entry.append(node("p", turn.query, "history-query"), node("p", turn.answer, "history-answer"));
    body.append(entry);
  }
}

function confirmReset() {
  const body = openPanel("Clear this search?");
  body.append(node("p", "This clears your saved preferences, matches, and search history for this session."));
  const actions = node("div", null, "dialog-actions");
  const cancel = action("Keep search", () => byId("panel").close(), "secondary");
  const clear = action("Clear search", async () => {
    if (ui.busy) return;
    ui.busy = true;
    controls();
    clear.disabled = true;
    try {
      await api("/api/session", {method: "DELETE"});
      ui.session = emptySession();
      byId("search-input").value = "";
      showNotice();
      byId("panel").close();
      render();
    } catch (error) {
      byId("panel").close();
      showNotice("Could not clear the search. " + error.message);
    } finally {
      ui.busy = false;
      controls();
      byId("search-input").focus();
    }
  }, "primary");
  actions.append(cancel, clear);
  body.append(actions);
  cancel.focus();
}

byId("search-form").addEventListener("submit", submit);
byId("search-input").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    byId("search-form").requestSubmit();
  }
});
byId("suggestions").addEventListener("click", event => {
  const button = event.target.closest("[data-query]");
  if (!button || !ui.ready || ui.busy) return;
  byId("search-input").value = button.dataset.query;
  byId("search-form").requestSubmit();
});
byId("history-button").addEventListener("click", showHistory);
byId("reset-button").addEventListener("click", confirmReset);
byId("close-panel").addEventListener("click", () => byId("panel").close());
byId("panel").addEventListener("close", () => { ui.detailRequest += 1; });
restore();
indexStatus();
