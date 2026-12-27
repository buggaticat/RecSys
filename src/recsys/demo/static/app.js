const SPEED = 4;            // KuaiRand has no footage, so playback is a clock running at 4x.
const PAGE = 8;
const UNKNOWN_LENGTH = 18000;
const TIMEOUT_MS = 8000;
const MAX_INTERESTS = 30;
const $ = (selector, root = document) => root.querySelector(selector);
const make = (tag, properties) => Object.assign(document.createElement(tag), properties);
const feed = $("#feed");
const editor = $("#editor");
const toastBox = $("#toast");
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const touch = matchMedia("(pointer: coarse)");
const compact = new Intl.NumberFormat("en", { notation: "compact", maximumFractionDigits: 1 });
const segmenter = new Intl.Segmenter();
const graphemes = (text) => [...segmenter.segment(text)].map((part) => part.segment);
const HAN = /[\u3400-\u9fff]/;

let session = recall();
let profile = { interests: [], revision: 0 };
let active = null;
let lastPage = [];
let ended = false;
let edited = false;
let started = false;
let owed = Infinity;        // The widest refresh that failed, so the next load repeats it.
let saving = Promise.resolve();
let sending = Promise.resolve();
let loading = Promise.resolve();
const unsent = [];

// ---------- Server ----------
// When site data is blocked the session lives in memory until the page reloads.
function recall() {
  try { return localStorage.getItem("recsys-session"); } catch { return null; }
}
function remember(value) {
  try {
    if (value) localStorage.setItem("recsys-session", value);
    else localStorage.removeItem("recsys-session");
  } catch { /* Nothing to store it in. */ }
}

async function api(path, { method = "GET", body } = {}) {
  const headers = session ? { "X-Session": session } : {};
  if (body) headers["Content-Type"] = "application/json";
  let response;
  try {
    // Without a time limit, one request that never answers would block every later one.
    response = await fetch(`/api/${path}`, {
      method, headers, body: body && JSON.stringify(body), signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (error) {
    throw Object.assign(error, { offline: true });
  }
  if (!response.ok) {
    throw Object.assign(new Error(`${path}: ${response.status}`), { status: response.status, offline: response.status >= 500 });
  }
  if (document.body.classList.contains("offline")) {
    document.body.classList.remove("offline");
    hideToast();
  }
  return response.json();
}

function failed(error) {
  console.error(error);
  if (error.status === 404) {
    toast("The server no longer has this session.", { action: "Start again", run: startOver, sticky: true });
  } else if (error.offline) {
    document.body.classList.add("offline");
    toast("Can’t reach the demo server.", { action: "Try again", run: retry, sticky: true });
  } else {
    toast("That didn’t work. Try again.");
  }
}

function retry() {
  if (!started) return location.reload();
  flush();
  load();
}

function send(video, type) {
  unsent.push({ event_id: crypto.randomUUID(), video_id: video.video_id, type });
  return flush();
}

// Feedback waits in order until the server has it, so a dropped connection loses none.
// Each event keeps its ID, which makes sending it twice harmless.
function flush() {
  sending = sending.then(async () => {
    while (unsent.length) {
      try {
        await api("events", { method: "POST", body: unsent[0] });
      } catch (error) {
        if (error.offline || error.status === 404) throw error;
        console.error(error);   // The server refused this one, so sending it again cannot help.
      }
      unsent.shift();
    }
  }).catch(failed);
  return sending;
}

async function newSession() {
  session = null;
  profile = await api("sessions", { method: "POST" });
  session = profile.session;
  remember(session);
}

// ---------- Feed ----------
// Loads run one at a time, after pending feedback is saved, so a page always reflects it.
// `keep` is how many upcoming cards survive: all of them, the next one, or none.
function load(keep = Infinity) {
  loading = loading.then(async () => {
    const wanted = owed = Math.min(keep, owed);
    await Promise.all([saving, flush()]);
    if (wanted === Infinity && ended) return;
    const cards = [...feed.children];
    const position = cards.indexOf(active);
    // The end card is always replaced, because the new page decides whether the feed ends.
    const stale = cards.filter((card, index) => !card.video || index > position + wanted);
    const waiting = cards.slice(Math.max(position, 0)).filter((card) => card.video && !stale.includes(card));
    const query = new URLSearchParams({ limit: PAGE });
    waiting.forEach((card) => query.append("exclude", card.video.video_id));
    feed.setAttribute("aria-busy", "true");
    const page = await api(`feed?${query}`).finally(() => feed.removeAttribute("aria-busy"));
    owed = Infinity;
    // The viewer may have scrolled while the request ran. Never remove a video they can see.
    const reached = [...feed.children].indexOf(active);
    for (const card of stale) if (card.video && [...feed.children].indexOf(card) > reached) card.remove();
    const present = new Set([...feed.children].slice(Math.max(reached, 0)).map((card) => card.video?.video_id));
    lastPage = page.items;
    feed.append(...page.items.filter((item) => !present.has(item.video_id)).map(renderCard));
    ended = page.shortfall > 0;
    if (ended) feed.append(renderEnd());
    // The old end card goes last, so the next card slides into its place.
    for (const card of stale) {
      if (card.video) continue;
      if (card === active) active = null;
      card.remove();
    }
  }).catch(failed);
  return loading;
}

let serial = 0;
function renderCard(video) {
  const card = $("#card").content.firstElementChild.cloneNode(true);
  Object.assign(card, { video, elapsed: 0 });
  card.dataset.source = video.source;
  paint(card, video.topics[0]?.id);
  const topic = video.topics.at(-1)?.label ?? "KuaiRand";
  for (let row = 0; row < 7; row++) {
    const line = make("span", { textContent: `${topic} `.repeat(12) });
    line.style.animationDelay = `${-row * 5}s`;
    $(".drift", card).append(line);
  }

  const { text, complete } = titleOf(video);
  const title = $(".title", card);
  title.id = `title-${++serial}`;
  title.textContent = text || topic;
  const size = graphemes(title.textContent).length;
  card.style.setProperty("--size", size <= 8 ? "16cqw" : size <= 18 ? "11.8cqw" : "9.1cqw");
  card.setAttribute("aria-labelledby", title.id);
  for (const button of card.querySelectorAll(".rail button")) button.setAttribute("aria-describedby", title.id);

  $(".reason", card).textContent = video.reason;
  $(".reason", card).setAttribute("aria-label", `${video.reason}. Why this video?`);
  $(".avatar", card).style.setProperty("--face", video.creator_id * 47 % 360);
  $(".creator span", card).textContent = `Creator ${video.creator_id}`;
  $(".creator small", card).textContent = video.training_long_views
    ? `${compact.format(video.training_long_views)} long views` : "";
  // A caption that already fills the poster is not printed twice. Only its tags and mentions are.
  const words = complete ? video.caption.match(/[#@][^\s#@]+/g)?.join(" ") ?? "" : video.caption;
  const caption = $(".caption", card);
  for (const part of words.split(/(#[^\s#@]+)/)) {
    caption.append(make(part.startsWith("#") ? "b" : "span", { textContent: part }));
  }
  caption.hidden = !words;
  for (const node of [title, caption]) if (HAN.test(node.textContent)) node.lang = "zh-Hans";
  $(".tags", card).textContent = video.topics.map((entry) => entry.label).join(" / ");
  $(".tags", card).hidden = !video.topics.length;
  $(".mark", card).style.left = `${100 * video.long_view_ms / length(video)}%`;
  $(".mark", card).hidden = video.long_view_ms >= length(video);

  $(".poster", card).addEventListener("click", togglePause);
  $(".pause", card).addEventListener("click", togglePause);
  $(".like", card).addEventListener("click", () => like(card));
  $(".like", card).addEventListener("animationend", () => $(".like", card).classList.remove("pop"));
  $(".skip", card).addEventListener("click", () => notForMe(card));
  $(".info", card).addEventListener("click", () => explain(video));
  $(".reason", card).addEventListener("click", () => explain(video));
  $(".more", card).addEventListener("click", () => {
    const open = $(".meta", card).classList.toggle("open");
    $(".more", card).textContent = open ? "less" : "more";
    $(".more", card).setAttribute("aria-expanded", open);
  });
  tick(card);
  watcher.observe(card);
  return card;
}

function renderEnd() {
  const card = make("article", { className: "card note", inert: true });
  const frame = make("div", { className: "frame" });
  const box = make("div", { className: "end" });
  const heading = make("h2", { id: `title-${++serial}`, textContent: "You’ve seen every video in the catalog" });
  const again = make("button", { type: "button", className: "primary", textContent: "Start as a new viewer" });
  const change = make("button", { type: "button", className: "quiet", textContent: "Change interests" });
  again.addEventListener("click", startOver);
  change.addEventListener("click", () => openEditor($("#interests")));
  box.append(heading, make("p", { textContent: "A new viewer starts again from the most popular videos." }), again, change);
  frame.append(make("div", { className: "poster" }), box);
  card.append(frame);
  card.setAttribute("aria-labelledby", heading.id);
  watcher.observe(card);
  return card;
}

// The poster line is the cover text, or the caption without tags and mentions, or its first tags.
function titleOf(video) {
  const plain = video.caption.replace(/[#@][^\s#@]*/g, " ").replace(/\s+/g, " ").trim();
  const tags = video.caption.match(/#[^\s#@]+/g)?.slice(0, 2).join(" ") ?? "";
  // A cover text with no letter is an episode number or stray symbols, not a title.
  const cover = /\p{L}/u.test(video.cover_text) ? video.cover_text : "";
  const text = [cover, plain, tags].find((entry) => /[\p{L}\p{N}]/u.test(entry)) ?? "";
  const parts = graphemes(text);
  const cut = parts.length > 34;
  return { text: cut ? `${parts.slice(0, 33).join("")}…` : text, complete: text === plain && !cut };
}

// Twelve hues at three lightness steps give each broad topic its own poster colour. Hues 55 to
// 125 are left out because they turn brown and olive at this brightness. Each chroma stays
// just inside what a normal screen can show for that hue and step (0.16 at most), so no colour
// is clipped. White text keeps at least 5.1:1 contrast on the flat colour and 3.5:1 where the
// large title crosses a background letter, measured from screenshots.
const HUES = [10, 35, 135, 158, 182, 205, 230, 255, 277, 300, 322, 345];
const LIGHT = [0.33, 0.43, 0.52];
const TURN = 9;   // Degrees a dark topic's hue turns one way and a light topic's the other.
const CHROMA = [
  [0.125, 0.126, 0.079, 0.087, 0.059, 0.053, 0.057, 0.08, 0.16, 0.16, 0.154, 0.137],
  [0.16, 0.142, 0.118, 0.094, 0.072, 0.069, 0.08, 0.133, 0.16, 0.16, 0.16, 0.16],
  [0.16, 0.142, 0.158, 0.1, 0.084, 0.085, 0.11, 0.16, 0.16, 0.16, 0.16, 0.16],
];
// One row per hue: its dark, middle and light topic. The twelve most common topics take the
// middle step, so the cards that most often sit next to each other differ in hue.
const FAMILIES = [
  ["relationships", "comedy", "culture"], ["pets", "food", "fitness"], ["books", "sports", "military"],
  ["home", "arts", "rural"], ["travel", "music", "finance"], ["daily-life", "portraits", "health"],
  ["cars", "celebrity", "tech"], ["local-news", "film-tv", "education"], ["science-law", "dance", "astrology"],
  ["photography", "gaming", "oddities"], ["fashion", "anime", "politics"], ["beauty", "short-drama", "parenting"],
];
function paint(card, topic) {
  const hue = FAMILIES.findIndex((family) => family.includes(topic));
  if (hue < 0) return;   // No topic: the neutral colour from the stylesheet.
  const step = FAMILIES[hue].indexOf(topic);
  card.style.setProperty("--hue", HUES[hue] + (step - 1) * TURN);
  card.style.setProperty("--light", LIGHT[step]);
  card.style.setProperty("--chroma", CHROMA[step][hue]);
}

const watcher = new IntersectionObserver((entries) => {
  for (const entry of entries) if (entry.isIntersecting) activate(entry.target);
}, { root: feed, threshold: 0.6 });

// Only the card on screen can be reached by Tab or a screen reader. The others are inert.
function activate(card) {
  if (card === active) return;
  if (active) {
    if (active.contains(document.activeElement)) feed.focus({ preventScroll: true });
    if (active.video) setPaused(active, false);
    active.classList.remove("current");
    active.inert = true;
  }
  active = card;
  card.inert = false;
  card.classList.add("current");
  $("#previous").style.visibility = card.previousElementSibling ? "" : "hidden";
  if (!card.video) return;
  card.second = -1;
  if (!card.shown) {
    card.shown = true;
    send(card.video, "shown");
  }
  const caption = $(".caption", card);
  $(".more", card).hidden = !$(".meta", card).classList.contains("open") && caption.scrollHeight <= caption.clientHeight + 1;
  const cards = [...feed.children];
  if (cards.length - cards.indexOf(card) <= 3) load();
}

function move(step) {
  const target = step > 0 ? active?.nextElementSibling : active?.previousElementSibling;
  if (target) return target.scrollIntoView({ behavior: calm.matches ? "instant" : "smooth" });
  // Nothing is waiting below, so a slow or failed load is tried again.
  if (step > 0 && active && !ended) {
    toast("Loading more videos…");
    load();
  }
}

// ---------- Simulated playback ----------
const length = (video) => video.duration_ms ?? UNKNOWN_LENGTH;
const clock = (ms) => `${Math.floor(ms / 60000)}:${String(Math.floor(ms / 1000) % 60).padStart(2, "0")}`;

// The clock and bar are written once per video second, four times a real second, and the
// stylesheet glides the bar to where it will be by the next write. Writing on every frame
// kept the browser busy even when nothing else was happening.
function tick(card) {
  const second = Math.floor(card.elapsed / 1000);
  if (card.second === second) return;
  card.second = second;
  const total = length(card.video);
  $(".clock", card).textContent = `${clock(card.elapsed)} / ${card.video.duration_ms ? clock(total) : "–:––"}`;
  const gliding = card === active && !card.classList.contains("is-paused") && !calm.matches;
  $(".fill", card).style.transform = `scaleX(${Math.min(1, (card.elapsed + (gliding ? 1000 : 0)) / total)})`;
}

let previous = performance.now();
function frame(now) {
  const delta = Math.min(now - previous, 100);
  previous = now;
  if (active?.video && !active.classList.contains("is-paused") && !$("dialog[open]") && !document.hidden) {
    const card = active;
    card.elapsed += delta * SPEED;
    if (!card.counted && card.elapsed >= card.video.long_view_ms) {
      card.counted = true;
      card.classList.add("is-counted", "just-counted");
      setTimeout(() => card.classList.remove("just-counted"), 600);
      $(".counted", card).textContent = "Counted as a long view";
      send(card.video, "long_view");
      load(1);
    }
    card.elapsed %= length(card.video);
    tick(card);
  }
  requestAnimationFrame(frame);
}

function setPaused(card, paused) {
  card.classList.toggle("is-paused", paused);
  $(".pause", card).setAttribute("aria-pressed", paused);
}

function togglePause() {
  if (active?.video) setPaused(active, !active.classList.contains("is-paused"));
}

// ---------- Feedback ----------
function like(card) {
  const button = $(".like", card);
  const on = button.getAttribute("aria-pressed") !== "true";
  button.setAttribute("aria-pressed", on);
  button.classList.toggle("pop", on);
  $("span", button).textContent = on ? "Liked" : "Like";
  send(card.video, on ? "like" : "unlike");
  load(1);
}

function notForMe(card) {
  const button = $(".skip", card);
  if (button.getAttribute("aria-disabled") === "true") return;
  button.setAttribute("aria-disabled", "true");
  send(card.video, "not_interested");
  const topic = card.video.topics.at(-1)?.label;
  toast(topic ? `Got it. You’ll see less ${topic}.` : "Got it. You won’t see this video again.");
  feed.focus({ preventScroll: true });
  // Move on at once. The cards ahead are replaced behind the scroll.
  const waiting = Boolean(card.nextElementSibling);
  if (waiting) move(1);
  load(0).then(() => { if (!waiting && active === card) move(1); });
}

function explain(video) {
  const topic = video.topic?.label;
  const mix = {};
  for (const item of lastPage) mix[item.source] = (mix[item.source] ?? 0) + 1;
  const personal = profile.interests.length || mix.interest || mix.history;
  const sentence = {
    interest: `You picked ${topic}. Of its videos you haven’t seen, this is one of the most watched.`,
    history: `You liked or kept watching ${topic} videos in this session, so the feed is trying more.`,
    popularity: personal
      ? "One of the most-watched videos you haven’t seen. It isn’t based on your interests or activity. A few popular videos are mixed into every page."
      : "You haven’t picked interests yet, so the feed starts with what most past viewers watched.",
  }[video.source];

  const action = (label, run) => {
    const button = make("button", { type: "button", className: "secondary", textContent: label });
    button.addEventListener("click", () => { $("#why").close(); run(); });
    return button;
  };
  const edit = () => openEditor($("#interests"));
  const actions = make("div", { className: "why-actions" });
  if (video.source === "interest") {
    actions.append(action(`Show less ${topic}`, () => setInterest(video.topic, "less")), action("Edit interests", edit));
  } else if (video.source === "history") {
    actions.append(action(`More ${topic}`, () => setInterest(video.topic, "more")),
      action(`Less ${topic}`, () => setInterest(video.topic, "less")));
  } else {
    actions.append(action(profile.interests.length ? "Edit interests" : "Pick interests", edit));
  }

  const names = { interest: "from your interests", history: "from your activity", popularity: "popular" };
  const facts = [
    `Long views by past viewers: ${video.training_long_views.toLocaleString()}`,
    "A long view means watching 18 seconds, or the whole video if it is shorter.",
    `The last ${lastPage.length} videos loaded: ${Object.keys(names).filter((key) => mix[key])
      .map((key) => `${mix[key]} ${names[key]}`).join(", ") || "none"}`,
    "The dataset has no footage, so the clock is simulated and runs at 4× speed.",
  ];
  const list = make("ul");
  list.append(...facts.map((fact) => make("li", { textContent: fact })));
  const details = make("details");
  details.append(make("summary", { textContent: "How this feed works" }), list);
  $("#why-body").replaceChildren(
    make("p", { className: "why-label", textContent: video.reason }), make("p", { textContent: sentence }), actions, details);
  $("#why").showModal();
}

async function setInterest(topic, direction) {
  await saveInterests((saved) => [...saved.filter((entry) => entry.id !== topic.id), { id: topic.id, direction }]);
  ended = false;
  await load(0);
  toast(`You’ll see ${direction} ${topic.label}.`);
}

// ---------- Interests ----------
const chosen = (id) => profile.interests.some((entry) => entry.id === id);

// Every chip is a toggle. `found` marks a chip in the search results.
function chip(topic, found = false) {
  const button = make("button", { type: "button", className: "chip" });
  // The count reads "1,202 videos" to a screen reader and shows as a bare number.
  const count = make("small", { textContent: topic.videos.toLocaleString() });
  count.append(make("span", { className: "sr", textContent: " videos" }));
  button.append(topic.label, " ", count);
  button.dataset.topic = topic.id;
  button.setAttribute("aria-pressed", chosen(topic.id));
  button.addEventListener("click", async () => {
    const add = !chosen(topic.id);
    offer(topic);
    await saveInterests((saved) => [
      ...saved.filter((entry) => entry.id !== topic.id), ...(add ? [{ id: topic.id, direction: "more" }] : [])]);
    if (!found) return;
    $("#phrase").value = "";
    $("#matches").replaceChildren();
    $("#phrase").focus();
  });
  return button;
}

// A topic found by typing joins the popular ones, so every choice stays visible as a pressed chip.
function offer(topic) {
  if (!$(`#ideas [data-topic="${CSS.escape(topic.id)}"]`)) $("#ideas").append(chip(topic));
}

// Saves run in order, each starting from the last saved list, so quick edits all count.
function saveInterests(change) {
  edited = true;
  saving = saving.then(async () => {
    const interests = change(profile.interests).map(({ id, direction }) => ({ id, direction }));
    if (interests.length > MAX_INTERESTS) return toast(`You can keep up to ${MAX_INTERESTS} interests.`);
    profile = await api("interests", { method: "PUT", body: { interests } });
    renderInterests();
  }).catch(failed);
  return saving;
}

function renderInterests() {
  const { interests } = profile;
  const held = $("#chosen").contains(document.activeElement) ? document.activeElement.dataset.key : null;
  interests.forEach(offer);
  for (const button of document.querySelectorAll(".chip")) button.setAttribute("aria-pressed", chosen(button.dataset.topic));

  const control = (key, properties) => {
    const button = make("button", { type: "button", ...properties });
    button.dataset.key = key;
    return button;
  };
  const rows = interests.map((interest) => {
    const choice = make("div", { className: "choice" });
    choice.setAttribute("role", "group");
    choice.setAttribute("aria-label", `How much ${interest.label}`);
    for (const direction of ["more", "less"]) {
      const button = control(`${direction}:${interest.id}`, { textContent: direction === "more" ? "More" : "Less" });
      button.setAttribute("aria-pressed", interest.direction === direction);
      button.addEventListener("click", () => saveInterests(
        (saved) => saved.map((entry) => entry.id === interest.id ? { ...entry, direction } : entry)));
      choice.append(button);
    }
    const remove = control(`remove:${interest.id}`, { className: "remove", textContent: "×" });
    remove.setAttribute("aria-label", `Remove ${interest.label}`);
    remove.addEventListener("click", () => saveInterests((saved) => saved.filter((entry) => entry.id !== interest.id)));
    const row = make("li");
    row.append(make("strong", { textContent: interest.label }), choice, remove);
    return row;
  });
  if (interests.length > 1) {
    const clear = control("clear", { className: "clear", textContent: "Clear all" });
    clear.addEventListener("click", async () => {
      await saveInterests(() => []);
      if (!profile.interests.length) {
        toast("Interests cleared.", { action: "Undo", run: () => saveInterests(() => interests) });
      }
    });
    const row = make("li", { className: "last" });
    row.append(clear);
    rows.push(row);
  }
  $("#chosen").replaceChildren(...rows);
  $("#chosen-hint").textContent = interests.length
    ? "More adds a topic to your feed. Less shows it rarely."
    : "No interests yet, so your feed shows what’s popular.";
  // Rebuilding the list drops keyboard focus, so it goes back to the same control.
  if (held) ($(`#chosen [data-key="${CSS.escape(held)}"]`) ?? $("dialog[open] h2"))?.focus();

  $("#active-interests").replaceChildren(...interests.map((interest) => {
    const item = make("li");
    item.append(make("span", { textContent: interest.direction === "more" ? "More " : "Less " }), interest.label);
    return item;
  }));
  $("#interest-count").textContent = interests.length;
  $("#interest-count").hidden = !interests.length;
  $("#welcome .primary").textContent = interests.length ? `Show my feed (${interests.length})`
    : $(".card", feed) ? "Keep watching popular videos" : "Start with popular videos";
}

let typing;
$("#phrase").addEventListener("input", () => {
  clearTimeout(typing);
  typing = setTimeout(async () => {
    const text = $("#phrase").value.trim();
    if (text.length < 2 && !HAN.test(text)) return $("#matches").replaceChildren();
    try {
      const { suggestions } = await api("topics/resolve", { method: "POST", body: { text } });
      if (text !== $("#phrase").value.trim()) return;
      const box = make("div", { className: "chips" });
      box.append(...suggestions.map((topic) => chip(topic, true)));
      $("#matches").replaceChildren(suggestions.length ? box : make("p", {
        textContent: `Nothing in this catalog matches “${text}”. Try a broader word, or pick a topic below.`,
      }));
    } catch (error) { failed(error); }
  }, 180);
});
$("#phrase").addEventListener("keydown", (event) => {
  if (event.key === "Enter") $('#matches .chip[aria-pressed="false"]')?.click();
  // The first Escape empties the box. The dialog closes on the next one.
  if (event.key === "Escape" && $("#phrase").value) {
    event.preventDefault();
    $("#phrase").value = "";
    $("#matches").replaceChildren();
  }
});

function openEditor(dialog) {
  editor.hidden = false;
  $("#phrase").value = "";
  $("#matches").replaceChildren();
  $(".slot", dialog).append(editor);
  dialog.showModal();
  edited = false;
  // A keyboard can type at once. A phone keeps its on-screen keyboard closed until asked.
  (touch.matches ? $("h2", dialog) : $("#phrase")).focus();
}

// After an edit, the videos still waiting are replaced and the viewer moves on to the new ones.
async function refresh() {
  ended = false;
  await load(0);
  const named = profile.interests.slice(0, 3).map((entry) => `${entry.direction} ${entry.label}`).join(", ");
  toast(named ? `Feed updated: ${named}${profile.interests.length > 3 ? " and others" : ""}.` : "Feed updated: popular videos.");
  move(1);
}
$("#interests").addEventListener("close", () => { if (edited) refresh(); });

// ---------- Home and videos ----------
// The start screen is the home page. The address ends in #feed while videos are showing, so
// the browser's Back button returns home and Forward returns to the same video.
const FEED = "#feed";
const watching = () => location.hash === FEED;

function goHome() {
  // An edit made in the Interests panel just before leaving still has to reach the feed.
  const unseen = edited && $("#interests").open;
  for (const dialog of document.querySelectorAll("dialog[open]")) dialog.close();
  renderInterests();
  openEditor($("#welcome"));
  edited = unseen;
}
$("#home").addEventListener("click", () => {
  // When home is the page before this one, going back is the honest move. A viewer who
  // opened the videos directly has no such page, so the address changes in place.
  if (history.state?.from === "home") return history.back();
  history.replaceState(null, "", location.pathname + location.search);
  goHome();
});
window.addEventListener("popstate", () => {
  if (watching()) $("#welcome").close();
  else if (!$("#welcome").open) goHome();
});
$("#welcome").addEventListener("close", () => {
  if (!watching()) history.pushState({ from: "home" }, "", FEED);
  feed.focus();
  if (!$(".card", feed)) load();
  else if (edited) refresh();
});
$("#open-interests").addEventListener("click", () => openEditor($("#interests")));
$("#new-viewer").addEventListener("click", () => toast(
  "Start over as a new viewer, with no interests or activity?", { action: "Start over", run: startOver }));
$("#next").addEventListener("click", () => move(1));
$("#previous").addEventListener("click", () => move(-1));
for (const dialog of document.querySelectorAll("dialog")) {
  $("[data-close]", dialog).addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => document.body.append(toastBox));
}

function startOver() {
  remember(null);
  location.reload();
}

// A message shown while a dialog is open goes inside it. Outside, the dialog would cover it.
let hiding;
function toast(message, { action, run, sticky = false } = {}) {
  const host = $("dialog[open]") ?? document.body;
  if (toastBox.parentNode !== host) host.append(toastBox);
  $("span", toastBox).textContent = message;
  const button = $("button", toastBox);
  button.hidden = !action;
  button.textContent = action ?? "";
  button.onclick = () => { hideToast(); run(); };
  toastBox.classList.add("show");
  clearTimeout(hiding);
  if (!sticky) hiding = setTimeout(hideToast, action ? 7000 : 3200);
}

function hideToast() {
  toastBox.classList.remove("show");
  clearTimeout(hiding);
  // The words go after the fade, so a screen reader cannot find a stale message.
  hiding = setTimeout(() => {
    $("span", toastBox).textContent = "";
    $("button", toastBox).hidden = true;
  }, 300);
}

document.addEventListener("keydown", (event) => {
  if ($("dialog[open]") || event.ctrlKey || event.metaKey || event.altKey) return;
  const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
  if (key === " " && event.target.closest("button")) return;
  // Letters act only from inside the feed, so stray or dictated letters elsewhere do nothing.
  if ("jkl".includes(key) && !event.target.closest("#feed")) return;
  const actions = {
    ArrowDown: () => move(1), j: () => move(1), ArrowUp: () => move(-1), k: () => move(-1),
    " ": togglePause, l: () => active?.video && like(active),
  };
  const action = actions[key];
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
  (await api("topics")).forEach(offer);
  renderInterests();
  started = true;
  requestAnimationFrame(frame);
  if (returning && watching()) return load();
  // Anyone else starts at home, and a leftover #feed is taken off the address.
  if (location.hash) history.replaceState(null, "", location.pathname + location.search);
  openEditor($("#welcome"));
}
start().catch(failed).finally(() => document.body.classList.remove("starting"));
