const SPEED = 4;            // KuaiRand has no footage, so playback is a clock running at 4x.
const PAGE = 8;
const UNKNOWN_LENGTH = 18000;
const $ = (selector, root = document) => root.querySelector(selector);
const feed = $("#feed");
const editor = $("#editor");
const calm = matchMedia("(prefers-reduced-motion: reduce)");

let session = localStorage.getItem("recsys-session");
let profile = { interests: [], revision: 0 };
let active = null;
let lastPage = [];
let ended = false;
let edited = false;
let saving = Promise.resolve();
let sending = Promise.resolve();
let loading = Promise.resolve();

// ---------- Server ----------
async function api(path, { method = "GET", body } = {}) {
  const headers = session ? { "X-Session": session } : {};
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(`/api/${path}`, { method, headers, body: body && JSON.stringify(body) });
  if (!response.ok) throw Object.assign(new Error(`${path}: ${response.status}`), { status: response.status });
  return response.json();
}

function failed(error) {
  console.error(error);
  toast("The demo server didn’t respond. Check that it’s still running, then reload.");
}

function send(video, type) {
  const body = { event_id: crypto.randomUUID(), video_id: video.video_id, type };
  sending = sending.then(() => api("events", { method: "POST", body })).catch(failed);
}

async function newSession() {
  session = null;
  profile = await api("sessions", { method: "POST" });
  session = profile.session;
  localStorage.setItem("recsys-session", session);
}

// ---------- Feed ----------
// Loads run one at a time, after pending feedback is saved, so a page always reflects it.
function load(keep = Infinity) {
  loading = loading.then(async () => {
    await Promise.all([saving, sending]);
    const cards = [...feed.children];
    const position = cards.indexOf(active);
    // An end card is always stale here, because the new page decides whether the feed ends.
    const stale = keep === Infinity ? [] : cards.filter(
      (card, index) => index > position + keep || (index > position && !card.video));
    if (!stale.length && keep === Infinity && ended) return;
    const waiting = cards.slice(Math.max(position, 0)).filter((card) => card.video && !stale.includes(card));
    const query = new URLSearchParams({ limit: PAGE });
    waiting.forEach((card) => query.append("exclude", card.video.video_id));
    const page = await api(`feed?${query}`);
    // The viewer may have scrolled while the request ran. Never remove what they can see.
    const reached = [...feed.children].indexOf(active);
    stale.filter((card) => [...feed.children].indexOf(card) > reached).forEach((card) => card.remove());
    const present = new Set([...feed.children].slice(Math.max(reached, 0)).map((card) => card.video?.video_id));
    lastPage = page.items;
    feed.append(...page.items.filter((item) => !present.has(item.video_id)).map(renderCard));
    ended = page.shortfall > 0;
    if (ended) feed.append(renderEnd());
  }).catch(failed);
  return loading;
}

function renderCard(video) {
  const card = $("#card").content.firstElementChild.cloneNode(true);
  card.video = video;
  card.elapsed = 0;
  card.dataset.source = video.source;
  card.style.setProperty("--hue", hue(video.topics[0]?.id ?? "none"));
  const topic = video.topics.at(-1)?.label ?? "KuaiRand";
  for (let row = 0; row < 7; row++) {
    const line = document.createElement("span");
    line.textContent = `${topic} `.repeat(12);
    line.style.animationDelay = `${-row * 5}s`;
    $(".drift", card).append(line);
  }
  const title = titleOf(video) || topic;
  $(".title", card).textContent = title;
  card.style.setProperty("--size", title.length <= 8 ? "15cqw" : title.length <= 18 ? "11cqw" : "8.500cqw");
  $(".reason", card).textContent = video.reason;
  $(".creator", card).textContent = `Creator ${video.creator_id}`;
  for (const part of video.caption.split(/(#[^\s#@]+)/)) {
    const node = document.createElement(part.startsWith("#") ? "b" : "span");
    node.textContent = part;
    $(".caption", card).append(node);
  }
  $(".caption", card).hidden = !video.caption;
  $(".tags", card).textContent = video.topics.map((entry) => entry.label).join(" / ");
  $(".mark", card).style.left = `${100 * video.long_view_ms / length(video)}%`;
  $(".mark", card).hidden = video.long_view_ms >= length(video);
  $(".poster", card).addEventListener("click", togglePause);
  $(".like", card).addEventListener("click", () => like(card));
  $(".skip", card).addEventListener("click", () => notForMe(card));
  $(".info", card).addEventListener("click", () => explain(video));
  $(".like", card).setAttribute("aria-label", `Like: ${title}`);
  tick(card);
  watcher.observe(card);
  return card;
}

function renderEnd() {
  const card = document.createElement("article");
  card.className = "card";
  const box = document.createElement("div");
  box.className = "end";
  const heading = document.createElement("h2");
  heading.textContent = "You’ve seen every video in the catalog";
  const again = document.createElement("button");
  again.type = "button";
  again.className = "primary";
  again.textContent = "Start as a new viewer";
  again.addEventListener("click", startOver);
  box.append(heading, again);
  card.append(box);
  watcher.observe(card);
  return card;
}

// The poster line is the video's cover text, or its caption without tags and mentions.
function titleOf(video) {
  const plain = video.cover_text || video.caption.replace(/[#@][^\s#@]*/g, " ").replace(/\s+/g, " ").trim()
    || video.caption.match(/#[^\s#@]+/g)?.slice(0, 2).join(" ") || "";
  return plain.length > 34 ? `${plain.slice(0, 33)}…` : plain;
}

// Hues skip 55 to 125, which turns to brown and olive at poster brightness.
const HUES = {
  "film-tv": 262, anime: 325, gaming: 290, food: 32, sports: 148, comedy: 5, music: 305, "short-drama": 340,
  dance: 350, celebrity: 275, arts: 170, pets: 22, beauty: 335, portraits: 315, "daily-life": 220,
  "local-news": 240, relationships: 355, fashion: 298, cars: 250, travel: 200,
};
function hue(topic) {
  let hash = 7;
  for (const letter of topic) hash = (hash * 31 + letter.codePointAt(0)) % 9973;
  return HUES[topic] ?? 130 + hash % 250;
}

const watcher = new IntersectionObserver((entries) => {
  for (const entry of entries) if (entry.isIntersecting) activate(entry.target);
}, { root: feed, threshold: 0.6 });

function activate(card) {
  if (card === active) return;
  active?.classList.remove("playing", "is-paused");
  active = card;
  if (!card.video) return;
  card.classList.add("playing");
  if (!card.shown) {
    card.shown = true;
    send(card.video, "shown");
  }
  const cards = [...feed.children];
  if (cards.length - cards.indexOf(card) <= 3) load();
}

function move(step) {
  const target = step > 0 ? active?.nextElementSibling : active?.previousElementSibling;
  target?.scrollIntoView({ behavior: calm.matches ? "instant" : "smooth" });
}

// ---------- Simulated playback ----------
const length = (video) => video.duration_ms ?? UNKNOWN_LENGTH;
const clock = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, "0")}`;

function tick(card) {
  const total = length(card.video);
  $(".fill", card).style.transform = `scaleX(${card.elapsed / total})`;
  const label = `${clock(card.elapsed)} / ${card.video.duration_ms ? clock(total) : "unknown length"}, simulated at ${SPEED}×`;
  if ($(".clock", card).textContent !== label) $(".clock", card).textContent = label;
}

let previous = performance.now();
function frame(now) {
  const delta = Math.min(now - previous, 100);
  previous = now;
  if (active?.video && !active.classList.contains("is-paused") && !$("dialog[open]") && !document.hidden) {
    const { video } = active;
    active.elapsed += delta * SPEED;
    if (!active.counted && active.elapsed >= video.long_view_ms) {
      active.counted = true;
      active.classList.add("is-counted");
      $(".counted", active).textContent = "Counted as a long view";
      send(video, "long_view");
      load(1);
    }
    active.elapsed %= length(video);
    tick(active);
  }
  requestAnimationFrame(frame);
}

function togglePause() {
  if (!active?.video) return;
  const paused = active.classList.toggle("is-paused");
  active.classList.toggle("playing", !paused);
}

// ---------- Feedback ----------
function like(card) {
  const button = $(".like", card);
  const on = button.getAttribute("aria-pressed") !== "true";
  button.setAttribute("aria-pressed", on);
  $("span", button).textContent = on ? "Liked" : "Like";
  send(card.video, on ? "like" : "unlike");
  load(1);
}

async function notForMe(card) {
  $(".skip", card).disabled = true;
  send(card.video, "not_interested");
  const topic = card.video.topics.at(-1)?.label;
  toast(topic ? `You’ll see less ${topic}` : "Got it");
  await load(0);
  if (active === card) move(1);
}

function explain(video) {
  const lines = {
    interest: "You asked for more of this topic. Within a topic, videos are ordered by how many long views they had in the training log.",
    history: "You liked or watched enough of videos on this topic in this session.",
    popularity: "It’s one of the most long-viewed videos you haven’t seen yet. This is what a viewer with no interests or history gets.",
  };
  const mix = Object.groupBy(lastPage, (item) => item.source);
  const rows = [
    ["Reason", video.reason],
    ["Long views in training", video.training_long_views.toLocaleString()],
    ["Counts as a long view", `after ${Math.round(video.long_view_ms / 1000)} s of the video`],
    ["Latest page", ["interest", "history", "popularity"].filter((key) => mix[key])
      .map((key) => `${mix[key].length} from ${key === "interest" ? "interests" : key}`).join(", ") || "No more videos"],
  ];
  const list = document.createElement("dl");
  for (const [term, detail] of rows) {
    list.append(Object.assign(document.createElement("dt"), { textContent: term }),
      Object.assign(document.createElement("dd"), { textContent: detail }));
  }
  $("#why-body").replaceChildren(Object.assign(document.createElement("p"), { textContent: lines[video.source] }), list);
  $("#why").showModal();
}

// ---------- Interests ----------
function chip(topic) {
  const button = Object.assign(document.createElement("button"), { type: "button", className: "chip" });
  button.append(topic.label, Object.assign(document.createElement("small"), { textContent: `${topic.videos} videos` }));
  button.addEventListener("click", async () => {
    await saveInterests((saved) => [...saved.filter((entry) => entry.id !== topic.id), { id: topic.id, direction: "more" }]);
    $("#phrase").value = "";
    $("#matches").replaceChildren();
    $("#phrase").focus();
  });
  return button;
}

// Saves run in order, each starting from the last saved list, so quick edits all count.
function saveInterests(change) {
  edited = true;
  saving = saving.then(async () => {
    const interests = change(profile.interests).map(({ id, direction }) => ({ id, direction }));
    profile = await api("interests", { method: "PUT", body: { interests } });
    renderInterests();
  }).catch(failed);
  return saving;
}

function renderInterests() {
  const { interests } = profile;
  const rows = interests.map((interest) => {
    const row = document.createElement("li");
    const choice = Object.assign(document.createElement("div"), { className: "choice" });
    choice.setAttribute("role", "group");
    choice.setAttribute("aria-label", `How much ${interest.label}`);
    for (const direction of ["more", "less"]) {
      const button = Object.assign(document.createElement("button"), { type: "button", textContent: direction === "more" ? "More" : "Less" });
      button.setAttribute("aria-pressed", interest.direction === direction);
      button.addEventListener("click", () => saveInterests(
        (saved) => saved.map((entry) => entry.id === interest.id ? { ...entry, direction } : entry)));
      choice.append(button);
    }
    const remove = Object.assign(document.createElement("button"), { type: "button", className: "remove", textContent: "×" });
    remove.setAttribute("aria-label", `Remove ${interest.label}`);
    remove.addEventListener("click", () => saveInterests((saved) => saved.filter((entry) => entry.id !== interest.id)));
    row.append(Object.assign(document.createElement("strong"), { textContent: interest.label }), choice, remove);
    return row;
  });
  if (interests.length > 1) {
    const clear = Object.assign(document.createElement("button"), { type: "button", className: "clear", textContent: "Clear all" });
    clear.addEventListener("click", () => saveInterests(() => []));
    rows.push(clear);
  }
  $("#chosen").replaceChildren(...rows);
  $("#active-interests").replaceChildren(...interests.map((interest) => {
    const item = document.createElement("li");
    item.append(Object.assign(document.createElement("span"), { textContent: interest.direction === "more" ? "More " : "Less " }), interest.label);
    return item;
  }));
  $("#interest-count").textContent = interests.length;
  $("#interest-count").hidden = !interests.length;
  $("#welcome .primary").textContent = interests.length ? "Show my feed" : "Continue without interests";
}

let typing;
$("#phrase").addEventListener("input", () => {
  clearTimeout(typing);
  typing = setTimeout(async () => {
    const text = $("#phrase").value.trim();
    if (text.length < 2 && !/[\u3400-\u9fff]/.test(text)) return $("#matches").replaceChildren();
    try {
      const { suggestions } = await api("topics/resolve", { method: "POST", body: { text } });
      if (text !== $("#phrase").value.trim()) return;
      const box = document.createElement("div");
      box.className = "chips";
      box.append(...suggestions.map(chip));
      $("#matches").replaceChildren(suggestions.length ? box : Object.assign(document.createElement("p"), {
        textContent: `Nothing in this catalog matches “${text}”. Try a broader word, or pick a topic below.`,
      }));
    } catch (error) { failed(error); }
  }, 180);
});
$("#phrase").addEventListener("keydown", (event) => {
  if (event.key === "Enter") $("#matches .chip")?.click();
});

function openEditor(dialog) {
  edited = false;
  editor.hidden = false;
  $("#phrase").value = "";
  $("#matches").replaceChildren();
  $(".slot", dialog).append(editor);
  dialog.showModal();
  // Keep the on-screen keyboard closed until a phone viewer asks for it.
  if (matchMedia("(pointer: coarse)").matches) $("h1, h2", dialog).focus();
}

$("#interests").addEventListener("close", async () => {
  if (!edited) return;
  ended = false;
  await load(0);
  toast("Feed updated");
  move(1);
});
$("#welcome").addEventListener("close", () => { load(); feed.focus(); });
$("#open-interests").addEventListener("click", () => openEditor($("#interests")));
$("#new-viewer").addEventListener("click", startOver);
$("#next").addEventListener("click", () => move(1));
$("#previous").addEventListener("click", () => move(-1));
for (const button of document.querySelectorAll("[data-close]")) {
  button.addEventListener("click", () => button.closest("dialog").close());
}

function startOver() {
  localStorage.removeItem("recsys-session");
  location.reload();
}

let hiding;
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").classList.add("show");
  clearTimeout(hiding);
  hiding = setTimeout(() => $("#toast").classList.remove("show"), 3200);
}

document.addEventListener("keydown", (event) => {
  if ($("dialog[open]") || event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key === " " && event.target.closest("button")) return;
  const actions = {
    ArrowDown: () => move(1), j: () => move(1), ArrowUp: () => move(-1), k: () => move(-1),
    " ": togglePause, l: () => active?.video && like(active),
  };
  const action = actions[event.key.length === 1 ? event.key.toLowerCase() : event.key];
  if (!action) return;
  event.preventDefault();
  if (!event.repeat) action();
});

// ---------- Start ----------
async function start() {
  let returning = Boolean(session);
  try {
    if (session) profile = await api("profile");
  } catch (error) {
    if (error.status !== 404) throw error;
    returning = false;
  }
  if (!returning) await newSession();
  $("#ideas").append(...(await api("topics")).map(chip));
  renderInterests();
  if (returning) load();
  else openEditor($("#welcome"));
  requestAnimationFrame(frame);
}
start().catch(failed);
