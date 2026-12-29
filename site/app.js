// Every value from jobs.json goes in with textContent, and only web addresses become links.
const PAGE = 40;
const STALE_DAYS = 3;
const LEVELS = { intern: "Internship", "co-op": "Co-op", new_grad: "New grad", full_time: "Full-time" };
const FIELDS = { SWE: "Software", "AI/ML": "AI and ML", "Data Science": "Data", Quantum: "Quantum" };
const STATES = Object.fromEntries(
  ("alabama al,alaska ak,arizona az,arkansas ar,california ca,colorado co,connecticut ct,delaware de,florida fl,georgia ga," +
   "hawaii hi,idaho id,illinois il,indiana in,iowa ia,kansas ks,kentucky ky,louisiana la,maine me,maryland md,massachusetts ma," +
   "michigan mi,minnesota mn,mississippi ms,missouri mo,montana mt,nebraska ne,nevada nv,new hampshire nh,new jersey nj," +
   "new mexico nm,new york ny,north carolina nc,north dakota nd,ohio oh,oklahoma ok,oregon or,pennsylvania pa,rhode island ri," +
   "south carolina sc,south dakota sd,tennessee tn,texas tx,utah ut,vermont vt,virginia va,washington wa,west virginia wv," +
   "wisconsin wi,wyoming wy").split(",").map((s) => [s.slice(0, -3), s.slice(-2).toUpperCase()]));

const $ = (id) => document.getElementById(id);
const form = $("filters");
let jobs = [];
let found = [];
let shown = 0;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function webAddress(value) {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}

function day(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" :
    date.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
}

// A state name and its two letters find the same jobs. The letters only count in capitals, as a whole word.
function placeTest(query) {
  if (!query) return () => true;
  const lower = query.toLowerCase();
  if (lower === "remote") return (job) => job.remote || /remote/i.test(job.location);
  const code = lower.length === 2 ? lower.toUpperCase() : STATES[lower];
  const name = lower.length === 2 ? Object.keys(STATES).find((state) => STATES[state] === code) : lower;
  const byCode = code && new RegExp(`\\b${code}\\b`);
  return (job) => Boolean(byCode?.test(job.location) || (name && String(job.location).toLowerCase().includes(name)));
}

function row(job) {
  const item = element("li", "", "job");
  const main = element("div", "", "main");
  const who = element("p", "", "who");
  who.append(element("b", job.company), element("span", job.location));
  main.append(element("h3", job.title), who);

  const facts = element("div", "", "facts");
  const kind = [LEVELS[job.level], FIELDS[job.type], job.remote ? "Remote" : ""].filter(Boolean).join(", ");
  facts.append(element("p", kind), element("p", day(job.posted) ? `Posted ${day(job.posted)}` : "No posting date"));
  item.append(main, facts);

  const href = webAddress(job.url);
  if (href) {
    const link = element("a", "Open posting", "button line");
    link.href = href;
    link.rel = "noopener noreferrer";
    link.setAttribute("aria-label", `Open posting: ${job.title} at ${job.company}`);
    item.append(link);
  }
  return item;
}

function showMore() {
  const next = found.slice(shown, shown + PAGE).map(row);
  $("list").append(...next);
  shown += next.length;
  $("more").hidden = shown >= found.length;
  return next[0];
}

function apply() {
  const { keyword, place, level, type, remote } = form.elements;
  const words = keyword.value.toLowerCase().split(/\s+/).filter(Boolean);
  const there = placeTest(place.value.trim());
  found = jobs.filter((job) => {
    const text = `${job.title} ${job.company}`.toLowerCase();
    return words.every((word) => text.includes(word)) && there(job) &&
      (!level.value || job.level === level.value) &&
      (!type.value || job.type === type.value) &&
      (!remote.checked || job.remote);
  });
  shown = 0;
  $("list").replaceChildren();
  $("count").textContent = `${found.length.toLocaleString("en-US")} of ${jobs.length.toLocaleString("en-US")} jobs, newest first`;
  $("message").textContent = found.length ? "" : "No jobs match. Clear a filter or try a shorter keyword.";
  showMore();
}

async function start() {
  $("message").textContent = "Loading the list.";
  try {
    const response = await fetch("jobs.json");
    if (!response.ok) throw new Error(response.status);
    const data = await response.json();
    jobs = data.jobs.slice().sort((a, b) => String(b.posted).localeCompare(String(a.posted)));
    const taken = day(data.generated_at);
    $("snapshot").textContent = `Snapshot taken ${taken || "on an unknown date"} from ${Number(data.boards_read) || 0} company boards.`;
    const age = Math.floor((Date.now() - new Date(data.generated_at)) / 86400000);
    if (age > STALE_DAYS) {
      $("stale").textContent = `This snapshot is ${age} days old. Some of these jobs have probably closed. Install the app to get a current list.`;
      $("stale").hidden = false;
    }
    form.hidden = false;
    apply();
  } catch {
    $("message").textContent = "The job list did not load. Reload the page to try again, or install the app below.";
  }
}

form.addEventListener("input", apply);
form.addEventListener("submit", (event) => event.preventDefault());
$("more").addEventListener("click", () => showMore()?.querySelector("a")?.focus());
start();
