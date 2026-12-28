# Motion and micro-interactions for the vertical feed demo (plain CSS and JavaScript, as of 24 December 2026)

Scope: motion, feedback and the browser features that enable them, for a three-file page (index.html, style.css, app.js) with no framework and no build step. Layout conventions and still visual design are covered by other researchers.

How to read the support data: every version and Baseline status below was read on 24 December 2026 from two live tables, the webstatus.dev feature API (one record per feature) and MDN's browser-compat-data API (one record per property or event). Where the two differ, both are given. All code in these notes is an untested sketch written against the page's current selectors (`.like`, `.poster`, `.card.playing`, `.is-paused`, `#toast`, `dialog`, `.fill`, `.mark`, `.counted`, and the `calm` media-query object in app.js).

## 1. Which small interactions matter most in a short-video feed, and what are typical durations and easings?

### Takeaway
Ten small interactions cover almost all of the "alive" feeling, and seven of them are CSS-only changes of 3 to 15 lines. The numbers that respected sources agree on are: press feedback 100 to 160 ms, most UI under 300 ms, sheets and dialogs 200 to 500 ms, toasts 300 to 400 ms in and about 3 s on screen, an ease-out curve for anything entering or leaving, and overshoot (spring) reserved for rare, celebratory moments such as the like.

### Cited Findings

Durations and easings
- Emil Kowalski's own standards file gives durations by element: button press feedback 100–160 ms; tooltips and small popovers 125–200 ms; dropdowns 150–250 ms; modals and drawers 200–500 ms; toasts 400 ms with `ease` (his Sonner library); stagger between grouped items 30–80 ms. General rule: UI animation stays under 300 ms, with modals, drawers, sheets and toasts as the exceptions. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md) (read 2026-12-24)
- The same file gives easings: `ease-out` for entering or exiting, `ease-in-out` for moving on screen, `ease` for hover and colour, `linear` for constant motion such as progress; never `ease-in` on UI. Custom curves: `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`, `--ease-in-out: cubic-bezier(0.77, 0, 0.175, 1)`, `--ease-drawer: cubic-bezier(0.32, 0.72, 0, 1)`. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Press feedback: `scale(0.97)` on `:active` with `transition: transform 160ms` and the custom ease-out; suggested range 0.95–0.98. Entering elements should never start from `scale(0)`; start from 0.9–0.97 with `opacity: 0`. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Animations "should also usually be shorter than 300ms"; `ease-out` "starts fast and slows down at the end". — [Emil Kowalski, "Great Animations"](https://emilkowal.ski/ui/great-animations) (undated page, read 2026-12-24)
- Material 3 duration tokens run from 50 ms (short1) through 100, 150, 200 (short4), 250, 300, 350, 400 (medium4), 450–600 (long1–4) to 700–1000 ms (extra long); duration should grow with the area or distance covered. — [Material Components Android, Motion.md](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md) (read 2026-12-24)
- Material 3 easing tokens: standard `cubic-bezier(0.2, 0, 0, 1)`; standard decelerate (entering) `cubic-bezier(0, 0, 0, 1)`; standard accelerate (exiting) `cubic-bezier(0.3, 0, 1, 1)`; emphasized decelerate (entering) `cubic-bezier(0.05, 0.7, 0.1, 1)`; emphasized accelerate (exiting) `cubic-bezier(0.3, 0, 0.8, 0.15)`. — [Material Components Android, Motion.md](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md)
- Material's newer spring tokens separate "spatial" springs (things that move, damping 0.9, slight overshoot) from "effects" springs (colour and opacity, damping 1, no overshoot); stiffness 1400 for small components such as buttons, 700 for elements that partly cover the screen such as bottom sheets, 300 for full-screen moves. — [Material Components Android, Motion.md](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md)

How real apps do each interaction
- Like (heart): Twitter's heart was a 29-frame image sprite. The sequence is: heart shrinks to nothing, a filled circle expands and changes colour, the circle hollows into a ring, seven pairs of particles appear, and the heart grows back past full size and settles. Ana Tudor's CSS recreation runs 1 s with `cubic-bezier(.17, .89, .32, 1.49)` (an overshooting ease-out) on the heart and `cubic-bezier(.21, .61, .35, 1)` on the circle and particles. — [CSS-Tricks, "Recreating the Twitter Heart Animation"](https://css-tricks.com/recreating-the-twitter-heart-animation/) (29 June 2016)
- Double-tap to like: recreations of the Reels and TikTok effect place a heart at the tap position, give it a rotation, pop it with a small overshoot and let it rise or fly away; one web tutorial applies a random rotation to each heart and scales it up then slightly down for the bounce. These are reconstructions, not teardowns of the apps. — [pub.dev tiktok_double_tap_like](https://pub.dev/packages/tiktok_double_tap_like/versions); [Daily Dev Tips, "Double-click to like Instagram effect in JavaScript"](https://daily-dev-tips.com/posts/double-click-to-like-instagram-effect-in-javascript) (both seen in search results 2026-12-24, not read in full)
- `touch-action: manipulation` enables panning and pinch zoom "but disable[s] additional non-standard gestures such as double-tap to zoom", which "removes the need for browsers to delay the generation of click events". It is Baseline widely available (since September 2019). — [MDN touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/touch-action)
- Not interested: TikTok's own description is "long-press on that video and tap the Not Interested icon. You'll be shown less of that sort of video in the future." — [TikTok Newsroom](https://newsroom.tiktok.com/limiting-unwanted-content/?lang=en) (25 April 2019, quoted in search results)
- TikTok offers no undo for Not interested, according to two third-party guides. — [ContentStudio](https://contentstudio.io/blog/how-to-undo-not-interested-on-tiktok) (6 December 2026); [Tech With Tech](https://techwithtech.com/?p=39282) (secondary sources, seen in search results)
- Toasts: Adam Argyle's reference toast uses an `<output role="status">` element, fades and slides in over 0.3 s with `ease`, stays 3 s, fades out over 0.3 s, and only travels a distance (5vh) when the viewer has not asked for reduced motion: "Everyone gets some animation, but only some users have the toast travel a distance." It waits for `toast.getAnimations()` to finish (`Promise.allSettled`) before removing the element. — [web.dev, "Building a toast component"](https://web.dev/articles/building/a-toast-component)
- The same article says its toasts are deliberately not interactive ("they're not meant to be dismissed or persist") and recommends a different pattern when the message needs an action. — [web.dev, "Building a toast component"](https://web.dev/articles/building/a-toast-component)
- Material recommends an "Undo" action on a snackbar to let people amend a choice; Angular Material advises against an auto-dismiss duration on a snackbar that has an action, because screen-reader users may need time to reach it. — [material.io snackbars](https://material.io/components/snackbars); [Angular Material snack-bar](https://material.angular.io/components/snack-bar) (both from search-result summaries, 2026-12-24)
- Sheets and dialogs: Emil Kowalski's range for modals and drawers is 200–500 ms and his drawer curve is `cubic-bezier(0.32, 0.72, 0, 1)`; Material assigns the "default spatial" spring to "animations that partially cover the screen, such as bottom sheets". — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md); [Material Motion.md](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md)
- Loading skeletons: "If a page takes less than 1 second to load, skeleton screens or spinners aren't necessary." Skeletons suit full-page waits under 10 seconds; a pulse or shimmer shows the system is working but "can potentially be distracting, annoying, or even create accessibility problems". — [Nielsen Norman Group, "Skeleton Screens 101"](https://www.nngroup.com/articles/skeleton-screens/) (4 June 2023, reviewed 2 September 2026)
- First-visit hint: Wikimedia found in usability testing that some people did not realise a redesigned feed scrolled upward, and planned a gesture hint that shows for about two seconds, once per install. — [Wikimedia Phabricator T427677](https://phabricator.wikimedia.org/T427677) (from a search-result summary)
- Material's gesture-education guidance pairs a short text cue with "hint motion", where the gesture is partly performed for the viewer. — [Material Design 1, Gesture education](https://m1.material.io/growth-communications/gesture-education.html) (older guideline, from a search-result summary)
- Haptics: Apple's guidance is to use haptics to complement visual feedback, match their intensity to the animation, keep them short and tied to discrete events, avoid overuse ("the best haptic experience is one that people may not be conscious of, but miss when it's turned off") and make them optional. — [Apple Human Interface Guidelines, Playing haptics](https://developer.apple.com/design/human-interface-guidelines/playing-haptics) (read 2026-12-24)
- `navigator.vibrate()` takes a duration in ms or a pattern array, needs sticky user activation, and may do nothing in silent or Do Not Disturb mode. — [MDN Navigator.vibrate](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/vibrate)
- On iPhone the only web route to haptics has been a hack: Safari 17.4 added `<input type="checkbox" switch>`, which taps the Taptic Engine when toggled, and small libraries click a hidden one. One such library's README says Apple closed this in iOS 26.5; I found no Apple or WebKit confirmation. — [ios-haptics README](https://unpkg.com/ios-haptics@3.1.1/README.md); [WebKit bug 285120](https://bugs.webkit.org/show_bug.cgi?id=285120)

### Inferences

#### Timing sheet (my synthesis of the sources above)

| Interaction | Duration | Easing | Basis |
| --- | --- | --- | --- |
| Button press scale | 100–160 ms | strong ease-out `cubic-bezier(0.23, 1, 0.32, 1)` | Emil Kowalski |
| Like pop on the rail | 350–450 ms | ease-out with one overshoot keyframe, or a `linear()` spring | Twitter heart recreation is 1 s; shortened because this heart is small and pressed often |
| Double-tap heart at the pointer | 700–900 ms total: pop in about 150 ms, hold, rise and fade | ease-out | Reconstructions of Reels and TikTok; no primary figure found |
| Pause and play icon | 150–200 ms | ease-out | Under-300 ms rule |
| Card settle after a swipe | 250–350 ms, 30–80 ms stagger | ease-out | Emil Kowalski's stagger range; Material medium durations |
| Bottom sheet or dialog in | 300–400 ms | `cubic-bezier(0.32, 0.72, 0, 1)` or Material emphasized decelerate | Emil Kowalski; Material |
| Bottom sheet or dialog out | about 200 ms | ease-out | Shorter exit is convention; I did not find a primary figure |
| Toast in / out | 200–400 ms in, about 150–300 ms out, 3 s on screen, about 5–6 s if it carries Undo | ease or ease-out | Argyle (0.3 s, 3 s); Sonner (400 ms); the Undo figure is my judgement |
| Long-view milestone tick | 300–400 ms | ease-out | Under-300 ms rule, slightly longer because it happens once per card |
| First-visit hint | 1 s nudge, at most twice, about 2 s of text | ease-in-out | Wikimedia (2 s, once) |
| Haptic tick | 8–15 ms | n/a | Apple: short, discrete; the number is my judgement |
| Skeleton sheen | 1.2–1.6 s loop, only if a load is slow | linear | NN/g thresholds; loop length is common practice, unsourced |

#### Shared tokens (add once)

```css
:root {
  --ease-out: cubic-bezier(0.23, 1, 0.32, 1);    /* strong ease-out for anything entering, leaving or pressed */
  --ease-sheet: cubic-bezier(0.32, 0.72, 0, 1);  /* sheets and drawers */
}
```

Rule for every sketch below: fades (opacity, colour) are written unconditionally; movement (translate, scale, rotate, keyframes) is written inside `@media (prefers-reduced-motion: no-preference)`. In JavaScript the page already has `calm.matches` for the same test. The page's current reduced-motion rule, `* { transition: none !important; }`, also removes harmless fades and should be dropped once movement is opt-in (see section 6).

#### Shortlist, ordered by feel gained per line of code

**1. Like pop on the rail heart (CSS only, about 10 lines).** Real apps: an overshooting heart plus a burst (Twitter, above). Sketch: keyed on the `aria-pressed` attribute the page already sets, so no JavaScript changes and unliking stays instant.

```css
.like { position: relative; }
.like svg { transition: transform .16s var(--ease-out), fill .15s, stroke .15s; }
@media (prefers-reduced-motion: no-preference) {
  .like[aria-pressed="true"] svg { animation: like-pop .4s var(--ease-out); }
  .like[aria-pressed="true"]::before {           /* one ring stands in for a particle system */
    content: ""; position: absolute; top: 2px; left: 50%; width: 46px; height: 46px; margin-left: -23px;
    border-radius: 50%; border: 2px solid var(--like); pointer-events: none; opacity: 0;
    animation: like-ring .5s var(--ease-out);
  }
}
@keyframes like-pop  { 0% { scale: .6; } 45% { scale: 1.25; } 100% { scale: 1; } }
@keyframes like-ring { 0% { scale: .7; opacity: .9; } 100% { scale: 1.8; opacity: 0; } }
```

Support: CSS animations and the individual `scale` property are Baseline widely available. Reduced motion: the heart simply turns red with a 150 ms colour fade.

**2. Sheets and dialogs that slide and fade (CSS only, about 14 lines).** Real apps: bottom sheets rise from the edge on phones; centred dialogs fade with a short rise on desktop. Sketch uses `@starting-style` for the entry and `allow-discrete` on `display` and `overlay` for the exit:

```css
dialog, dialog::backdrop {
  opacity: 0;
  transition: opacity .2s var(--ease-out), translate .2s var(--ease-out),
              overlay .2s allow-discrete, display .2s allow-discrete;
}
dialog[open], dialog[open]::backdrop { opacity: 1; }
@starting-style { dialog[open], dialog[open]::backdrop { opacity: 0; } }   /* must follow the [open] rule */

@media (min-width: 900px) { dialog { --from: 0 16px; } }                    /* centred card: short rise */
@media (prefers-reduced-motion: no-preference) {
  dialog:not(#welcome) { translate: var(--from, 0 100%); }                 /* closed: below the edge */
  dialog:not(#welcome)[open] { translate: 0 0; transition-duration: .35s; transition-timing-function: var(--ease-sheet); }
  @starting-style { dialog:not(#welcome)[open] { translate: var(--from, 0 100%); } }
}
```

Support: entry works in Chrome and Edge 117+, Safari 17.5+ and Firefox 129+. The exit needs `display` to be transitionable, which Firefox still does not support, so Firefox closes the dialog instantly; `overlay` is Chromium-only, so in Safari the exit runs but the dialog leaves the top layer (and loses its backdrop) at once. Both are acceptable fallbacks. Reduced motion: fade only, no travel.

**3. The new card settles (CSS only, about 7 lines).** Real apps: captions and action buttons feel attached to the video and come to rest with it. Sketch rides on the `.playing` and `.is-paused` classes the page already toggles when the IntersectionObserver picks the active card:

```css
.meta > *, .rail button { transition: opacity .25s var(--ease-out), translate .35s var(--ease-out); }
.card:not(.playing, .is-paused) :is(.meta > *, .rail button) { opacity: .5; }
@media (prefers-reduced-motion: no-preference) {
  .card:not(.playing, .is-paused) :is(.meta > *, .rail button) { translate: 0 10px; }
  .meta > :nth-child(2), .rail button:nth-child(2) { transition-delay: 40ms; }
  .meta > :nth-child(3), .rail button:nth-child(3) { transition-delay: 80ms; }
  .meta > :nth-child(4) { transition-delay: 120ms; }
}
```

Optional showcase, now that scroll-driven animations are in every engine: tie the poster title's size and opacity to the card's position, so it grows into place as the card arrives and the viewer's finger controls it.

```css
@supports (animation-timeline: view()) {
  @media (prefers-reduced-motion: no-preference) {
    .card { view-timeline: --card block; }
    .title { animation: arrive linear both; animation-timeline: --card; }  /* timeline after the shorthand */
  }
}
@keyframes arrive { 0%, 100% { opacity: .25; scale: .92; } 50% { opacity: 1; scale: 1; } }
```

A named timeline on `.card` is used because `.poster` has `overflow: hidden`, which makes it the nearest scroll container for an anonymous `view()`. Support: the class-based version works everywhere; the scroll-driven version needs Chrome and Edge 115+, Safari 26+ or Firefox 159+ (27 October 2026), hence the `@supports` guard. Reduced motion: opacity dip only for the first; nothing for the second.

**4. Pause and play feedback (CSS only, 5 lines).** Real apps show a large translucent glyph that pops when playback stops. Sketch: the icon arrives from slightly larger and, because it is a transition, leaves by growing and fading when playback resumes.

```css
.paused { transition: opacity .15s var(--ease-out); }
@media (prefers-reduced-motion: no-preference) {
  .paused { scale: 1.4; transition: opacity .15s var(--ease-out), scale .2s var(--ease-out); }
  .is-paused .paused { scale: 1; }
}
```

Support: universal. Reduced motion: the existing 150 ms fade.

**5. Tactile presses and a haptic tick (4 lines of CSS, 2 of JavaScript).** The rail already scales to 0.88 in 120 ms; extend a gentler press to every button and add a 10 ms vibration where the platform has one.

```css
.rail button:active svg { transform: scale(.92); }
.primary, .chip, .bar button, .step button { transition: scale .16s var(--ease-out), background-color .15s; }
.primary:active, .chip:active, .bar button:active, .step button:active { scale: .97; }
```
```js
const buzz = (pattern) => navigator.vibrate?.(pattern);   // Android Chrome in practice; does nothing elsewhere
// in like(): if (on) buzz(10);        at the long-view milestone: buzz([8, 40, 8]);
```

Support: the Vibration API is not Baseline: Chrome and Edge only (meaningful on Android), removed from desktop Firefox in 129, never in Safari. Do not use the iOS checkbox hack; it is reported closed. Reduced motion: a 3 % press is small enough to keep; haptics are not governed by the motion setting, so keep them rare and short.

**6. Long-view milestone and progress bar (CSS only, about 8 lines).** This is the one moment unique to this demo: the bar crossing the mark is when the recommender counts a long view. Make it visible: the mark ticks, the label rises in, the bar changes colour with a fade, and the bar thickens while paused.

```css
.fill { transition: background-color .3s; }             /* colour only; never transition the transform that requestAnimationFrame drives */
.track { transform-origin: bottom; transition: scale .15s var(--ease-out); }
.is-paused .track { scale: 1 2; }
@media (prefers-reduced-motion: no-preference) {
  .is-counted .mark { animation: tick .4s var(--ease-out); }
  .is-counted .counted { animation: rise .3s var(--ease-out); }
}
@keyframes tick { 40% { scale: 1 2.4; background: var(--signal); } }
@keyframes rise { from { opacity: 0; translate: 0 6px; } }
```

Support: universal. Reduced motion: colour change and label appear without movement.

**7. Double-tap or double-click to like, with a heart where the pointer is (about 22 lines of JavaScript, 2 of CSS).** The signature short-video gesture. One tap still pauses, but 250 ms later, so the page can tell whether a second tap is coming; a double tap only ever likes (it never unlikes).

```js
let lastTap = 0, pausing;
function tapPoster(event, card) {          // in renderCard: poster.addEventListener("click", (e) => tapPoster(e, card))
  if (performance.now() - lastTap < 300) {
    clearTimeout(pausing); lastTap = 0;
    if ($(".like", card).getAttribute("aria-pressed") !== "true") like(card);
    heartAt(event, card);
  } else {
    lastTap = performance.now();
    pausing = setTimeout(togglePause, 250);
  }
}
function heartAt(event, card) {
  const poster = $(".poster", card), box = poster.getBoundingClientRect();
  const heart = $(".like svg", card).cloneNode(true);
  heart.setAttribute("class", "burst");
  heart.style.left = `${event.clientX - box.left}px`;
  heart.style.top = `${event.clientY - box.top}px`;
  poster.append(heart);
  const tilt = Math.random() * 30 - 15;
  const at = (y, size) => `translateY(${y}px) rotate(${tilt}deg) scale(${size})`;
  const frames = calm.matches
    ? [{ opacity: 0 }, { opacity: 1, offset: .2 }, { opacity: 1, offset: .7 }, { opacity: 0 }]
    : [{ opacity: 0, transform: at(0, .5) }, { opacity: 1, transform: at(0, 1.2), offset: .2 },
       { opacity: 1, transform: at(0, 1), offset: .4 }, { opacity: 0, transform: at(-60, 1.1) }];
  heart.animate(frames, { duration: 800, easing: "ease-out" }).finished.then(() => heart.remove());
}
```
```css
.poster { touch-action: manipulation; }   /* no double-tap zoom, no click delay */
.burst { position: absolute; z-index: 2; width: 96px; height: 96px; margin: -48px 0 0 -48px; fill: var(--like); stroke: none; pointer-events: none; }
```

Support: the Web Animations API is Baseline widely available (Chrome 84, Firefox 75, Safari 14). Reduced motion: the heart fades in and out in place, no scale, tilt or rise. Trade-off to accept knowingly: pause now responds 250 ms late on a single tap.

**8. "Not for me" leaves visibly, and the toast can carry Undo (2 lines of CSS, about 14 of JavaScript).** Today the card just scrolls away. Dim and shrink it first so the cause and effect are obvious, then scroll.

```css
.dismissed .frame { opacity: .35; transition: opacity .2s var(--ease-out), scale .2s var(--ease-out); }
@media (prefers-reduced-motion: no-preference) { .dismissed .frame { scale: .96; } }
```
```js
// in notForMe(card), before `await load(0)`:  card.classList.add("dismissed");
function toast(message, undo) {
  const box = $("#toast");
  box.replaceChildren(message);
  if (undo) {
    const button = Object.assign(document.createElement("button"), { type: "button", textContent: "Undo" });
    button.addEventListener("click", () => { undo(); box.classList.remove("show"); });
    box.append(button);
  }
  const wait = () => { clearTimeout(hiding); hiding = setTimeout(() => box.classList.remove("show"), undo ? 6000 : 3200); };
  box.onpointerenter = box.onfocusin = () => clearTimeout(hiding);   // hold while hovered or focused
  box.onpointerleave = box.onfocusout = wait;
  box.classList.add("show");
  wait();
}
```

Also needed: `#toast.show { pointer-events: auto; }` and a style for the button. Reduced motion: dim without shrinking; toast fades without sliding. Two things outside motion that the report writer should know: (a) the server accepts only `shown`, `long_view`, `like`, `unlike` and `not_interested` events (the `type` field in src/recsys/demo/app.py), so an Undo for "Not for me" needs a new event type on the backend, whereas Undo for a like can already send `unlike`; (b) TikTok itself has no undo here, so a plain confirmation toast is a defensible, simpler choice.

**9. First-visit hint that the feed scrolls (about 10 lines of JavaScript).** Shown once per browser, cancelled by the first scroll: a line of text plus a small upward nudge that lets the next card peek in.

```js
function hint() {                       // call once, after a new viewer's first page has loaded
  if (localStorage.getItem("recsys-hinted") || !active?.nextElementSibling) return;
  localStorage.setItem("recsys-hinted", "1");
  toast("Swipe up, scroll, or press ↓ for the next video");
  if (calm.matches) return;
  const runs = [active, active.nextElementSibling].map((card) => $(".frame, .end", card).animate(
    [{ translate: "0 0" }, { translate: "0 -12%", offset: .4 }, { translate: "0 0" }],
    { duration: 1000, delay: 1500, iterations: 2, easing: "ease-in-out" }));
  feed.addEventListener("scroll", () => runs.forEach((run) => run.cancel()), { once: true });
}
```

The nudge moves the `.frame` inside each card, not the `.card`, because the cards are the scroll-snap targets (see section 5). Support: universal. Reduced motion: text only.

**10. Loading placeholder (lowest priority; about 6 lines of CSS plus bookkeeping in `load()`).** The server is local, so pages normally arrive far inside NN/g's one-second threshold and a skeleton would only flicker. If it is added at all, show a ghost card only when a request has been pending for several hundred milliseconds, and animate a sheen with `translate` on a pseudo-element (compositor-friendly) instead of `background-position`.

```css
.ghost .poster { background: var(--panel); }
.ghost .poster::before { content: ""; position: absolute; inset: 0; translate: -100% 0;
  background: linear-gradient(100deg, transparent 40%, rgb(255 255 255 / .06) 50%, transparent 60%); }
@media (prefers-reduced-motion: no-preference) { .ghost .poster::before { animation: sheen 1.4s linear infinite; } }
@keyframes sheen { to { translate: 100% 0; } }
```

Reduced motion: a static grey card. I would skip this item unless the feed request is ever slow.

Most feel for least code: items 1 to 6 are roughly 50 lines of CSS and two lines of JavaScript in total and need no structural change. Item 7 is the most recognisable short-video gesture but changes how a single tap behaves. Items 8 to 10 are optional.

Other inferences
- The toast is a fixed element with `z-index: 20`, while `showModal()` dialogs sit in the browser's top layer, so a toast raised while a dialog is open (for example the "server didn't respond" message during the welcome screen) is probably hidden behind it. Giving the toast `popover="manual"` and calling `showPopover()` would lift it into the top layer; the Popover API is Baseline newly available. Not tested.
- The like pop will also play when the viewer presses L. Emil Kowalski's rule against animating keyboard actions targets very frequent actions; a like is occasional and the pop confirms a state change, so I would keep it but not add the big pointer heart for the keyboard path.
- Arrow-key navigation uses `scrollIntoView({ behavior: "smooth" })`, whose duration the browser chooses. It preserves the sense of place, so I would keep it, but it is the one animation here that conflicts with the "do not animate keyboard actions" advice.

### Gaps
- I found no primary-source teardown (official engineering post or frame-by-frame measurement) of TikTok, Reels or Shorts animation timings. The like and double-tap figures come from recreations and from the Twitter heart write-up.
- TikTok's help page on liking could not be read (it renders only a title to automated clients), so "double-tap the video to like" is confirmed only through third-party recreations, not TikTok's own text.
- I did not find a sourced value for how long apps wait before treating a tap as a single tap; 250–300 ms is my judgement.
- The claim that exits should be shorter than entries is common practice; I did not find it stated with numbers in the Material or Apple pages I could read.
- Pause and play "bezel" behaviour in TikTok and YouTube is from general familiarity, not a cited source.
- Whether `dblclick` fires reliably for touch input in every mobile browser was not verified, which is why the sketch times `click` events itself.

## 2. Which web platform features make these simple without a library, and what is their support as of December 2026?

### Takeaway
Everything the shortlist needs is in all four browsers today: `@starting-style`, `linear()`, the Web Animations API, individual transform properties, `:has()`, container queries, the Popover API, `scrollend`, same-document view transitions and, since Firefox 159 on 27 October 2026, scroll-driven animations. The features to treat as Chromium-only enhancements are the scroll snap events, `overlay`, `interpolate-size`, scroll-state container queries and vibration; Firefox still cannot transition `display`, so dialog exit animations do not run there.

### Cited Findings

Support table (read 24 December 2026). "Newly" means Baseline newly available: in the latest version of every core browser. "Widely" means Baseline widely available: 30 months after that. "Limited" means not Baseline.

| Feature | Chrome and Edge | Safari (macOS and iOS) | Firefox | Baseline | Verdict for this page |
| --- | --- | --- | --- | --- | --- |
| Same-document View Transitions (`document.startViewTransition`) | 111 (Mar 2023) | 18 (Sep 2024) | 144 (14 Oct 2025) | Newly, since 2025-10-14 | Optional: cross-fade the feed when interests change |
| Scroll-driven animations (`animation-timeline`, `scroll()`, `view()`) | 115 (Jul 2023) | 26 (15 Sep 2025) | 159 (27 Oct 2026) | Newly, since 2026-10-27 | Optional, behind `@supports` (item 3) |
| `scrollsnapchange`, `scrollsnapchanging` events | 129 (Sep 2024) | No | No | Limited | Enhancement only; keep IntersectionObserver |
| `scrollend` event | 114 (May 2023) | 26.2 (12 Dec 2025) | 109 (Jan 2023) | Newly, since 2025-12-12 | Usable for "came to rest" logic, with a fallback for Safari before 26.2 |
| `@starting-style` | 117 (Sep 2023) | 17.5 (May 2024) | 129 (6 Aug 2024) | Newly, since 2024-08-06 | Use (item 2) |
| `transition-behavior: allow-discrete` | 117 | 17.4 (property); `display` transitions from 18 | 129, partial: `display` and `content-visibility` are not transitionable | Newly, since 2024-08-06 (per webstatus.dev, despite the Firefox gap) | Use; Firefox gets entry animation but instant exit |
| `overlay` property | 117 | No | No | Limited | Include in the transition list; ignored elsewhere |
| Popover API | 114 (compat data) / 116 (webstatus.dev) | 17; iOS 18.3 (27 Jan 2025) | 125 (Apr 2024) | Newly, since 2025-01-27 | Optional: put the toast in the top layer |
| `popover="hint"` | 151 (Jul 2026) | 27.3 (14 Dec 2026) | 153 (Jul 2026) | Newly, since 2026-12-14 | Not needed |
| CSS anchor positioning | `anchor-name` 125 (2024), `position-area` 129; webstatus.dev dates the full feature to 157 (3 Nov 2026) | 26 (core); 27 (14 Sep 2026) for the full feature | 147 (core); 162 (8 Dec 2026) for the full feature | Newly, since 2026-12-08 | Not needed; could anchor a "Why" popover to its button later |
| `interpolate-size` | 129 (Sep 2024) | Technology Preview only | No | Limited | Skip; nothing here animates to `height: auto` |
| `linear()` easing | 113 (May 2023) | 17.2 (11 Dec 2023) | 112 (Apr 2023) | Widely, since 2026-06-11 | Use freely for a spring |
| Web Animations API (`element.animate`, `getAnimations`, `finished`) | 84 (2020) | 14 (Sep 2020) | 75 (2020) | Widely, since 2023-03-16 | Use (items 7 and 9) |
| `:has()` | 105 (2022) | 15.4 (Mar 2022) | 121 (19 Dec 2023) | Widely, since 2026-06-19 | Use where it saves a class |
| Container queries (size) and `cq` units | 105 (2022) | 16 (Sep 2022) | 110 (14 Feb 2023) | Widely, since 2025-08-14 | Already used by the page |
| `content-visibility` | 85 (compat data) / 108 (webstatus.dev) | 18; `auto` value from 26 (15 Sep 2025) | 125 (compat data) / 130 (webstatus.dev) | Newly, since 2025-09-15 | Optional performance aid for off-screen cards |
| Vibration API (`navigator.vibrate`) | 32 (Chrome), 79 (Edge) | No; WebKit's standards position is "oppose" | Desktop: removed in 129. Android: listed from 79 as partial | Limited | One optional line (item 5) |
| Individual `translate`, `scale`, `rotate` properties | 104 (Aug 2022) | 14.1 (2021) | 72 (2020) | Widely, since 2025-02-05 | Use; they compose with `transform` |
| `prefers-reduced-motion` | 74 | 10.1 | 63 | Widely | Already used |
| IntersectionObserver | 58 | 12.1 | 55 | Widely | Already used |
| Invoker commands (`command`, `commandfor`) | 135 (Apr 2025) | 26.2 (12 Dec 2025) | 144 (14 Oct 2025) | Newly, since 2025-12-12 | Optional: open and close dialogs with no JavaScript |
| `<dialog closedby>` (light dismiss) | 134 (Mar 2025) | 27.3 (14 Dec 2026) | 141 (Jul 2025) | Newly, since 2026-12-14 | Optional: tap the backdrop to close; ten days old in Safari |
| Scroll-state container queries (`scroll-state(snapped: y)`) | 133 (Feb 2025) for `snapped`; webstatus.dev lists 144 for the full feature | No | No | Limited | Skip; the `.playing` class already does this |
| Scroll-triggered animations (`animation-trigger`) | 146 | No | No | Limited | Skip |

Sources for the table, one per row group:
- View transitions, scroll-driven animations, scroll snap events, scrollend, `@starting-style`, `transition-behavior`, popover, anchor positioning, `interpolate-size`, `linear()`, Web Animations, `:has()`, container queries, `content-visibility`, vibration, `overlay`, individual transforms, `prefers-reduced-motion`, IntersectionObserver, invoker commands, `closedby`, `popover="hint"`, scroll-state queries: Baseline status, versions and dates — [webstatus.dev view-transitions](https://webstatus.dev/features/view-transitions); [scroll-driven-animations](https://webstatus.dev/features/scroll-driven-animations); [scroll-snap-events](https://webstatus.dev/features/scroll-snap-events); [scrollend](https://webstatus.dev/features/scrollend); [starting-style](https://webstatus.dev/features/starting-style); [transition-behavior](https://webstatus.dev/features/transition-behavior); [popover](https://webstatus.dev/features/popover); [anchor-positioning](https://webstatus.dev/features/anchor-positioning); [interpolate-size](https://webstatus.dev/features/interpolate-size); [linear-easing](https://webstatus.dev/features/linear-easing); [web-animations](https://webstatus.dev/features/web-animations); [has](https://webstatus.dev/features/has); [container-queries](https://webstatus.dev/features/container-queries); [content-visibility](https://webstatus.dev/features/content-visibility); [vibration](https://webstatus.dev/features/vibration); [overlay](https://webstatus.dev/features/overlay); [individual-transforms](https://webstatus.dev/features/individual-transforms); [prefers-reduced-motion](https://webstatus.dev/features/prefers-reduced-motion); [intersection-observer](https://webstatus.dev/features/intersection-observer); [invoker-commands](https://webstatus.dev/features/invoker-commands); [dialog-closedby](https://webstatus.dev/features/dialog-closedby); [popover-hint](https://webstatus.dev/features/popover-hint); [container-scroll-state-queries](https://webstatus.dev/features/container-scroll-state-queries) (all read through api.webstatus.dev on 2026-12-24)
- Per-property detail (Firefox cannot transition `display`; `overlay` and scroll snap events Chromium-only; `interpolate-size` in Safari preview only; `anchor-name` in Chrome 125, Firefox 147, Safari 26; `content-visibility: auto` in Safari 26; `navigator.vibrate` removed from Firefox 129; `animation-trigger` in Chrome 146 only) — MDN browser-compat-data, shown on [MDN transition-behavior](https://developer.mozilla.org/en-US/docs/Web/CSS/transition-behavior); [MDN overlay](https://developer.mozilla.org/en-US/docs/Web/CSS/overlay); [MDN scrollsnapchange](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollsnapchange_event); [MDN interpolate-size](https://developer.mozilla.org/en-US/docs/Web/CSS/interpolate-size); [MDN anchor-name](https://developer.mozilla.org/en-US/docs/Web/CSS/anchor-name); [MDN content-visibility](https://developer.mozilla.org/en-US/docs/Web/CSS/content-visibility); [MDN Navigator.vibrate](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/vibrate) (read through bcd.developer.mozilla.org on 2026-12-24)

Feature behaviour
- Firefox 159 shipped scroll-driven animations on by default, "closing the last major engine gap"; a Japanese report dates the release to 27 October 2026. — [InfoQ](https://infoq.com/news/2026/12/firefox-159-scroll-animations) (December 2026); [gihyo.jp](https://gihyo.jp/article/2026/10/css-scroll-driven-animations) (October 2026)
- A view progress timeline "tracks an element's position relative to its scroll container"; the minimal form is `animation: reveal linear; animation-timeline: view();`, the timeline must be declared after the `animation` shorthand, and these animations can "run off the main thread". — [Chrome for Developers, scroll-driven animations](https://developer.chrome.com/docs/css-ui/scroll-driven-animations) (published 5 May 2023)
- `@starting-style` and the rule it modifies have the same specificity, so the at-rule must come after the original rule; pseudo-elements such as `::backdrop` need their own standalone `@starting-style` block; `overlay` in the transition list defers removal from the top layer until the animation ends; closing does not use `@starting-style`, it transitions back to the element's default state. — [MDN @starting-style](https://developer.mozilla.org/en-US/docs/Web/CSS/@starting-style)
- Chrome's example for a dialog is `transition: translate 0.7s ease-out, overlay 0.7s ease-out allow-discrete, display 0.7s ease-out allow-discrete;`. If `transition-behavior` is written as its own declaration it must come after the `transition` shorthand, which otherwise resets it. — [Chrome for Developers, "Four new CSS features for smooth entry and exit animations"](https://developer.chrome.com/blog/entry-exit-animations) (updated 13 September 2024)
- `linear()` "only draws straight lines between a set of provided points"; values above 1 give overshoot, which makes springs possible in plain CSS. Limits: the duration is fixed, and an interrupted spring "turns around instantly, as though it hit a wall". Support was about 88 % of users in October 2025 and it has been in every major browser since December 2023. The recommended fallback is a custom property holding a `cubic-bezier()` that is overridden inside `@supports (animation-timing-function: linear(0, 1))`. — [Josh W. Comeau, "Springs and Bounces in Native CSS"](https://www.joshwcomeau.com/animation/linear-timing-function/) (28 October 2025, updated 5 May 2026)
- Same-document view transitions: call `document.startViewTransition(() => updateTheDOM())`, with a plain call as the fallback when the method is missing. The default is a cross-fade. Only one runs at a time ("If a new view transition starts while one is already running, the old transition skips to the end"), duplicate `view-transition-name` values make the transition skip, and while the update callback is pending "the page is frozen". — [Chrome for Developers, same-document view transitions](https://developer.chrome.com/docs/web-platform/view-transitions/same-document) (updated 25 September 2024)
- Scroll-state queries let CSS style a descendant of the snapped item with `@container scroll-state(snapped: y)`, provided the snap target has `container-type: scroll-state`; they behave like `scrollsnapchanging`, the early signal, not like `scrollsnapchange`. — [Chrome for Developers, "CSS scroll-state()"](https://developer.chrome.com/blog/css-scroll-state-queries) (15 January 2025)

### Inferences
- Two tables, two numbers: webstatus.dev reports the version in which a whole feature group landed, while MDN's compat data is per property. That is why anchor positioning shows Chrome 125 in one and Chrome 157 in the other, `content-visibility` shows Safari 18 and Safari 26, and popover shows Chrome 114 and 116. For this page the practical reading is the per-property one, since only core parts would be used.
- MDN's banner on the `content-visibility` page says Baseline "since September 2024" while webstatus.dev says 15 September 2025. The difference is consistent with `content-visibility: auto` arriving in Safari 26; either way it is Baseline newly available today.
- The latest stable browsers at the time of writing are at least Chrome and Edge 157, Firefox 162 and Safari 27.3 (the newest versions that appear with dates in the tables above), so every "Newly" row works in current desktop Chrome and in an up-to-date phone browser. A phone that has not updated since autumn 2025 would miss scroll-driven animations (Safari 26), `scrollend` (Safari 26.2) and `closedby`.
- Recommended use: `@starting-style` with `allow-discrete` (dialogs), the Web Animations API (pointer heart, hint), individual transform properties, and optionally `linear()` for a spring on the like. Nice to have: one `document.startViewTransition` around the feed rebuild after interests change. Skip for now: anchor positioning, `interpolate-size`, scroll-state queries, scroll-triggered animations.

### Gaps
- caniuse.com tables were not read directly (they are script-rendered); a search summary of caniuse agreed that the scroll snap events are unsupported in Firefox through 157 and Safari through 27.0. The two tables used above are the same upstream data that caniuse and MDN display.
- Usage-share percentages for each feature were not collected.
- BCD marks Firefox for Android's vibration support as "partial" without my having read the note that explains why.

## 3. For detecting the active card, is scrollsnapchange now preferable to IntersectionObserver, and what fallback is needed?

### Takeaway
No, not as the only mechanism. In December 2026 `scrollsnapchange` and `scrollsnapchanging` still exist only in Chrome and Edge (129 and later), so IntersectionObserver must stay as the path for Safari and Firefox. The event is the more exact signal ("the viewer came to rest on this card") and is worth a five-line enhancement only if impression accuracy matters more than simplicity.

### Cited Findings
- `scrollsnapchange` fires "just before `scrollend`, when scrolling is complete, and only if a new snap target was rested upon"; it does not fire while a finger is still down, and not when the snap target is unchanged. — [Chrome for Developers, "Scroll Snap Events"](https://developer.chrome.com/blog/scroll-snap-events) (undated; describes Chrome 129, September 2024)
- `scrollsnapchanging` fires "as soon as the browser has decided that the scroll gesture has or will result in a new snap target"; it can fire several times during a slow drag and once, with the final target, during a fling. — [Chrome for Developers, "Scroll Snap Events"](https://developer.chrome.com/blog/scroll-snap-events)
- Both events carry `snapTargetBlock` and `snapTargetInline`, each an element or `null`. The recommended detection is `if ('onscrollsnapchange' in window)`. — [Chrome for Developers, "Scroll Snap Events"](https://developer.chrome.com/blog/scroll-snap-events)
- The article describes the older approach, an IntersectionObserver that guesses the snapped item and then waits for `scrollend`, as something that only worked in limited cases. — [Chrome for Developers, "Scroll Snap Events"](https://developer.chrome.com/blog/scroll-snap-events)
- Support: Chrome and Edge 129 only; not in Firefox or Safari; Baseline status "limited". Mozilla's standards position is positive; WebKit has not stated one. — [webstatus.dev scroll-snap-events](https://webstatus.dev/features/scroll-snap-events) (2026-12-24); [MDN scrollsnapchange](https://developer.mozilla.org/en-US/docs/Web/API/Element/scrollsnapchange_event)
- `scrollend` is now in every engine (Chrome 114, Firefox 109, Safari 26.2 on 12 December 2025) and is Baseline newly available. — [webstatus.dev scrollend](https://webstatus.dev/features/scrollend)
- IntersectionObserver is Baseline widely available (Chrome 58, Firefox 55, Safari 12.1). — [webstatus.dev intersection-observer](https://webstatus.dev/features/intersection-observer)

### Inferences
- The page's observer uses `threshold: 0.6`, so a card becomes active when it is 60 % visible, which is mid-swipe. That is closer in spirit to `scrollsnapchanging` than to `scrollsnapchange`. It is good for motion (the settle animation in item 3 starts before the card lands) but it means a card the viewer peeks at and backs away from can be marked active, start its clock and send a `shown` event.
- If exact impressions matter, the cross-browser way to confirm "at rest" is `scrollend`, not the snap events: because every card is exactly one viewport tall, the resting card is `feed.children[Math.round(feed.scrollTop / feed.clientHeight)]`. A reasonable split is: IntersectionObserver drives visuals (early), `scrollend` or `scrollsnapchange` drives logging (exact).
- Sketch of the enhancement, if wanted (the observer stays for everything else):

```js
if ("onscrollsnapchange" in window) {
  feed.addEventListener("scrollsnapchange", (event) => event.snapTargetBlock && activate(event.snapTargetBlock));
} else {
  // existing IntersectionObserver path; optionally confirm on "scrollend" where it exists
}
```

- IntersectionObserver has two advantages worth keeping it for: it reports the first card on initial render without any scroll, and it reacts when cards are inserted or removed by `load()`. The snap events are scroll-driven, so the first card would need a manual `activate()` call.
- Recommendation for this page: leave detection as it is. It is correct, short and works in all four browsers; the event is an optional refinement.

### Gaps
- I did not verify whether `scrollsnapchange` fires when the snap target changes because of a layout change (cards removed by `load(0)`) as opposed to a scroll.
- No source measured how often the 0.6 threshold mislabels a peeked card; that is reasoning from the code.

## 4. What do Material Design, Apple's Human Interface Guidelines and respected interaction designers say about duration, easing and restraint?

### Takeaway
The sources agree on four rules: animate only when it explains something or confirms an action; keep it brief (most things under 300 ms); never make people wait for an animation or sit through the same flourish hundreds of times; and make motion optional. Crisp comes from short ease-out transitions that can be interrupted; gimmicky comes from long, bouncy, frequent or uninterruptible ones.

### Cited Findings
- Apple: "Add motion purposefully, supporting the experience without overshadowing it. Don't add motion for the sake of adding motion. Gratuitous or excessive animation can distract people and may make them feel disconnected or physically uncomfortable." — [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion) (read 2026-12-24)
- Apple: "Aim for brevity and precision in feedback animations. When animated feedback is brief and precise, it tends to feel lightweight and unobtrusive." — [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- Apple: "In apps, generally avoid adding motion to UI interactions that occur frequently." and "Let people cancel motion. As much as possible, don't make people wait for an animation to complete before they can do anything." — [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- Apple: "Make motion optional", and feedback motion should follow the gesture: "if someone reveals a view by sliding it down from the top, they don't expect to dismiss the view by sliding it to the side." — [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- Apple gives no millisecond values or easing curves on its Motion page. — [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- Material: choose duration by the size of the change (50–200 ms short, 250–400 ms medium, 450–600 ms long), decelerate curves for things entering, accelerate curves for things leaving, and springs with no overshoot for colour and opacity. — [Material Components Android, Motion.md](https://github.com/material-components/material-components-android/blob/master/docs/theming/Motion.md)
- Emil Kowalski: frequency decides whether to animate at all. Actions done 100 or more times a day get no animation; tens of times a day, remove or drastically reduce; occasional (modals, drawers, toasts), standard animation; rare or first-time (onboarding, celebrations), "delight is allowed". Keyboard-initiated actions should never be animated. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Emil Kowalski: prefer CSS transitions for anything triggered rapidly, because a transition "can be interrupted and smoothly transition to a new value" while keyframes restart from zero. Keep spring bounce between 0.1 and 0.3 "and avoid it in most UI". — [Emil Kowalski, "Great Animations"](https://emilkowal.ski/ui/great-animations); [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Emil Kowalski: gate hover motion with `@media (hover: hover) and (pointer: fine)`, since touch devices fire false hovers on tap. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Rauno Freiberg: repeated motion "does start to feel more like cognitive burden after seeing the same animation for the hundredth time"; "Truly fluid gestures are immediately responsive"; destructive actions should wait for the gesture to end ("The iOS App Switcher will never dismiss an app before the gesture ends"); and motion should show where something came from. — [Rauno Freiberg, "Invisible Details of Interaction Design"](https://rauno.me/craft/interaction-design) (July 2023)
- Josh Comeau: CSS springs made with `linear()` have a fixed duration and reverse abruptly when interrupted, so they suit one-shot flourishes more than rapidly toggled state. — [Josh W. Comeau, "Springs and Bounces in Native CSS"](https://www.joshwcomeau.com/animation/linear-timing-function/) (updated 5 May 2026)
- Adam Argyle's toast gives everyone a fade but moves the toast only for viewers who have not asked for reduced motion. — [web.dev, "Building a toast component"](https://web.dev/articles/building/a-toast-component)

### Inferences
- A motion budget for this page that follows all four sources: transitions (interruptible) for anything that toggles (press, pause, card settle, sheets, toast); keyframes only for one-shot confirmations (like pop, milestone tick, pointer heart, first-visit hint); overshoot only on the like; nothing over 400 ms except the pointer heart and the hint, both of which are rare.
- Frequency check against the shortlist: swiping to the next card is the most frequent action in the app, so the card settle must stay subtle (10 px, a third of a second) and must not delay reading or tapping. Likes, dismissals, dialogs and the long-view tick are occasional. The hint is first-run only.
- "Motion should follow the gesture" applies to the sheets: they rise from the bottom, so they should leave downward, which the transition-based sketch does automatically.
- The existing 38-second background drift is ambient, not feedback. It is defensible because it signals "playing" and stops on pause, but it is the first thing to remove if the page ever feels busy.

### Gaps
- The official Material 3 web pages (m3.material.io) could not be read by the fetch tool; token values come from Google's Material Components for Android documentation, which mirrors them.
- I did not find published guidance from Una Kravets specific to duration or restraint; her relevant work here is the entry and exit animation article cited in section 2.
- No source gives a tested number for "how much bounce is too much" on the web beyond Emil Kowalski's 0.1–0.3 range for JavaScript springs.

## 5. Performance: large text layers, many off-screen cards, compositor properties, will-change, and pausing off-screen animation

### Takeaway
Animate only `transform` (including `translate`, `scale`, `rotate`) and `opacity`, never add `will-change` unless a measured problem demands it, and make sure nothing animates on cards the viewer cannot see. The page's one real risk is the drifting texture: seven very wide text rows per card, each with its own infinite transform animation.

### Cited Findings
- "Where possible, restrict animations to `opacity` and `transform` to keep animations on the compositing stage." "Avoid any property that triggers layout or paint unless it's absolutely necessary." In the article's test, animating `top` and `left` dropped 50 % of frames while `transform` dropped none. — [web.dev, "How to create high-performance CSS animations"](https://web.dev/articles/animations-guide)
- Only two properties can be handled by the compositor alone: transforms and opacity. "Every layer you create requires memory and management, and that's not free"; "on devices with limited memory the impact on performance can far outweigh any benefit of creating a layer"; "Do not promote elements unnecessarily." — [web.dev, "Stick to compositor-only properties and manage layer count"](https://web.dev/articles/stick-to-compositor-only-properties-and-manage-layer-count)
- "Use the `will-change` property as a last resort to try to deal with existing performance problems. Don't use it to anticipate performance problems." Overuse "will result in excessive memory use"; if used, switch it on shortly before the change and off afterwards from script. `will-change: opacity` and similar also create a stacking context up front. — [MDN will-change](https://developer.mozilla.org/en-US/docs/Web/CSS/will-change)
- In Chrome, content is re-rastered when its transform scale changes unless it has `will-change: transform`; with it, the element is kept as a fixed bitmap, so content scaled up "will stay blurry". Chrome's advice: "avoid `will-change: transform`" unless re-rastering is too slow for a very fast animation. — [Chrome for Developers, "Re-rastering composited layers on scale change"](https://developer.chrome.com/blog/re-rastering-composite) (undated; describes Chrome 53)
- `content-visibility: auto` turns on layout, style and paint containment and, when the element is not relevant to the viewer, skips rendering its contents while keeping them in the DOM, the accessibility tree and find-in-page. A `contentvisibilityautostatechange` event fires when skipping starts or stops, "a convenient way for an app's code to start or stop rendering processes". — [MDN content-visibility](https://developer.mozilla.org/en-US/docs/Web/CSS/content-visibility)
- The CSS Working Group resolved in March 2021 that animation work is skipped in `content-visibility` subtrees while they are not rendered. — [W3C public-css-archive, CSS meeting bot, March 2021](https://lists.w3.org/Archives/Public/public-css-archive/2021Mar/0724.html) (from a search-result summary; current spec text not checked)
- Scroll-driven animations on `transform` and `opacity` can run off the main thread, unlike scroll listeners, which are delivered asynchronously and are "subject to jank". — [Chrome for Developers, scroll-driven animations](https://developer.chrome.com/docs/css-ui/scroll-driven-animations)
- During a view transition the old state is a screenshot, and the page is frozen while the update callback runs; animating width and height inside one runs layout every frame. — [Chrome for Developers, same-document view transitions](https://developer.chrome.com/docs/web-platform/view-transitions/same-document)
- With many `linear()` points (over 100 values) Josh Comeau measured no effect on frame rate. — [Josh W. Comeau, "Springs and Bounces in Native CSS"](https://www.joshwcomeau.com/animation/linear-timing-function/)
- Tools: Chrome DevTools' Performance panel (look for non-zero Rendering time during an animation), the Rendering tab's FPS meter and Paint Flashing, and the Layers view to see what was promoted and why. — [web.dev, "How to create high-performance CSS animations"](https://web.dev/articles/animations-guide)

### Inferences

Pitfall list for this page
1. The drift texture is the heaviest thing on the page. Each card has seven `.drift span` rows, each `width: max-content` holding the topic label twelve times at `15cqh` in weight 900, and each with its own 38 s infinite `transform` animation. An animated element normally gets its own compositor layer, and these are thousands of pixels wide, so the active card alone may hold seven large textures. The page already limits the damage by setting `animation-play-state: paused` on every card except the active one. What I could not confirm is whether a paused animation still keeps its layer; check the Layers view in DevTools with a dozen cards loaded. If layers pile up, apply the `animation` property only under `.playing` (accepting that the texture restarts from its offset) or add `content-visibility: auto` to `.card`.
2. `content-visibility: auto` is a cheap safety net for long sessions, because every card has a fixed height (`100dvh`), so there is no size estimate to get wrong. It should be tested with scroll snapping and with the IntersectionObserver before it is kept, since I found no source covering that combination.
3. Do not put `will-change` on the title, the drift rows or the cards. It costs memory on exactly the large text layers this page has, and on the title it would freeze the raster so that any scale-up looks blurry.
4. Never transform the snap targets. The cards are the scroll-snap areas and the IntersectionObserver targets; moving a `.card` with `translate` can shift what the browser considers snapped or visible. Every sketch above moves `.frame`, `.title`, `.meta` children or the rail instead. (This is from my reading of how snap areas work; I did not re-verify it against the specification today.)
5. Do not add a CSS transition to anything the `requestAnimationFrame` loop writes every frame. `.fill` gets a new `transform` each frame; a transition on `transform` there would restart 60 times a second and make the bar lag. Transition its colour only.
6. Keep per-frame work where it is: the loop touches one element's transform and, once a second, one text node. Do not add layout reads (`getBoundingClientRect`, `offsetHeight`) to that loop; the pointer-heart sketch reads the rectangle once per double tap, which is fine.
7. Prefer `translate`, `scale` and `opacity` over look-alikes: thicken the progress bar with `scale: 1 2`, not `height`; move the skeleton sheen with `translate`, not `background-position`; fade the dismissed card with `opacity`, not `filter`.
8. Avoid animating `filter: blur()`, `backdrop-filter`, `box-shadow` or `-webkit-text-stroke` on full-screen or very large text elements. The title's thick stroke is expensive to paint, which is harmless while it is painted once and then only moved or faded.
9. Remove one-shot elements when they finish. The pointer heart is removed in `finished.then(...)`; a viewer who double-taps twenty times should not leave twenty hidden nodes.
10. Use at most one view transition at a time and never around the like or the scroll. A second transition makes the first skip to its end, and each one snapshots the whole full-screen page.
11. Scroll-driven animations are cheap only for `transform` and `opacity`. Driving colours, sizes or text properties from scroll would put work back on the main thread.
12. The background `frame()` loop keeps running while a dialog is open or the tab is hidden; it already skips its work in those cases, and browsers throttle `requestAnimationFrame` in background tabs, so no change is needed.

When `will-change` helps: only for an element that is about to animate, that you have measured stuttering on its first frame, and only for the duration of that animation. Nothing on this page meets that bar today.

How to pause off-screen animation, in order of simplicity: (a) what the page does now, a class on the active card that sets `animation-play-state`; (b) `content-visibility: auto` on cards; (c) for JavaScript-driven effects, start them from `activate()` and cancel them when the card loses `.playing`.

### Gaps
- Whether Chromium keeps a compositor layer for an element whose animation is paused was not confirmed from a current source; it needs a look in DevTools on the real page.
- The current CSS Containment text on animations inside skipped content was not read; only the 2021 working-group resolution was found.
- No measurements were taken on the actual page (this was read-only research), so the drift texture's real memory cost on a laptop and on a phone is unknown.
- I found no source on how `content-visibility: auto` interacts with mandatory scroll snapping.

## 6. Accessibility: prefers-reduced-motion for each interaction, and the WCAG criteria that apply

### Takeaway
Treat reduced motion as "keep the feedback, remove the travel": fades and colour changes stay, while movement, scaling, bouncing, scroll-linked effects and the ambient drift go. Four WCAG criteria are relevant: 2.2.2 Pause, Stop, Hide (Level A) for the drift, 2.3.3 Animation from Interactions (Level AAA) for everything triggered by a tap, 2.3.1 Three Flashes (Level A) as a limit on the like burst, and 2.2.1 Timing Adjustable (Level A) plus 4.1.3 Status Messages (Level AA) for a toast that carries Undo.

### Cited Findings
- WCAG 2.3.3 Animation from Interactions (Level AAA): "Motion animation triggered by interaction can be disabled, unless the animation is essential to the functionality or the information being conveyed." Motion animation excludes changes of colour or opacity that leave the element's size, shape and position unchanged (an erratum removes blurring from that exclusion). Sufficient technique C39 is "Using the CSS prefers-reduced-motion query to prevent motion". — [W3C, Understanding SC 2.3.3](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html)
- WCAG 2.2.2 Pause, Stop, Hide (Level A) applies to moving content that "(1) starts automatically, (2) lasts more than five seconds, and (3) is presented in parallel with other content"; such content needs a way to pause, stop or hide it. Scrolling something into view counts as starting automatically. A loading animation that is the only content on screen is not "in parallel". — [W3C, Understanding SC 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)
- WCAG 2.3.1 Three Flashes or Below Threshold (Level A): "Web pages do not contain anything that flashes more than three times in any one second period", unless the flash is below the general and red flash thresholds; a small flashing area (about 341 × 256 CSS pixels or less) is under the threshold, and saturated red is a particular concern. — [W3C, Understanding SC 2.3.1](https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html)
- WCAG 2.2.1 Timing Adjustable (Level A) requires that a time limit can be turned off, adjusted or extended. A toast that disappears after 5 seconds does not set a time limit if the same information is available another way; "If the user has no other means of discovering the same information", each message must meet the criterion. — [W3C, Understanding SC 2.2.1](https://www.w3.org/WAI/WCAG22/Understanding/timing-adjustable.html)
- WCAG 4.1.3 Status Messages (Level AA): status messages must be programmatically determinable "through role or properties such that they can be presented to the user by assistive technologies without receiving focus"; `role="status"` is the listed ARIA technique. — [W3C, Understanding SC 4.1.3](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)
- The intent of `prefers-reduced-motion: reduce` is that interfaces "should minimize movement or animation, preferably to the point where all non-essential movement is removed". Parallax and zooming are named triggers: scroll-linked effects where "elements other than the main element associated with the scrolling move around a lot" can cause vestibular reactions including "dizziness, nausea, and migraine headaches". — [web.dev, "prefers-reduced-motion"](https://web.dev/articles/prefers-reduced-motion)
- The safer authoring pattern is to put decorative animation inside `@media (prefers-reduced-motion: no-preference)`, so that only people "explicitly OK with animations" get it; in JavaScript, use `matchMedia('(prefers-reduced-motion: reduce)')` and listen for `change`, because CSS updates itself but script-driven animation (including the Web Animations API) must be stopped by hand. — [web.dev, "prefers-reduced-motion"](https://web.dev/articles/prefers-reduced-motion)
- "A preference for 'reduced motion' doesn't mean the user wants no motion"; a subtler animation that still shows how things relate is appropriate. — [Chrome for Developers, same-document view transitions](https://developer.chrome.com/docs/web-platform/view-transitions/same-document)
- Under reduced motion, "keep opacity and color changes and remove transform-based motion"; reduced motion means fewer and gentler animations, not zero. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Apple: do not use motion as "the only way to communicate important information". — [Apple HIG, Motion](https://developer.apple.com/design/human-interface-guidelines/motion)
- `touch-action: none` can block zooming for people with low vision; `manipulation` keeps pan and pinch zoom. — [MDN touch-action](https://developer.mozilla.org/en-US/docs/Web/CSS/touch-action)
- `prefers-reduced-motion` is Baseline widely available (Chrome 74, Firefox 63, Safari 10.1). — [webstatus.dev prefers-reduced-motion](https://webstatus.dev/features/prefers-reduced-motion)

### Inferences

What each interaction does when the viewer asks for reduced motion

| Interaction | Default | Reduced motion |
| --- | --- | --- |
| Like on the rail | Pop with overshoot and a ring | Heart turns red with a 150 ms colour fade |
| Double-tap heart | Pops at the pointer, tilts, rises, fades | Fades in and out in place |
| Pause icon | Scales in from 1.4, grows and fades out | 150 ms fade |
| Card settle | Caption and rail rise 10 px with a stagger | Opacity change only |
| Scroll-driven title | Scales and fades with scroll position | Off |
| Sheets and dialogs | Slide up, or rise 16 px on desktop | Fade only |
| Long-view milestone | Mark ticks, label rises | Colour change, label appears |
| Not for me | Card dims and shrinks to 0.96 | Card dims |
| Toast | Fades and slides 12 px | Fades |
| First-visit hint | Text plus a peek of the next card | Text only |
| Press feedback | Scale to 0.97 or 0.92 | Could stay (3 to 8 % for about 150 ms); remove if being strict |
| Drift texture | Continuous | Off (already the case) |
| Skeleton sheen | Moving highlight | Static placeholder |
| Scrolling between cards | Smooth | Instant (already the case in `move()`) |

- The page's current rule `@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }` is stricter than the guidance asks for and has two side effects: it removes the fades that the sources say to keep, and `*` does not match `::backdrop` or other pseudo-elements, so those would still transition. Replacing it with the opt-in pattern (movement declared only inside `no-preference`) gives a cleaner result with less code.
- 2.2.2 and the drift: the texture starts automatically, runs longer than five seconds and sits beside other content, so it needs a pause mechanism. The page has one (tap or Space pauses playback, which pauses the drift), and reduced motion removes it entirely. The on-screen key hint mentions Space; that is probably enough, but a visible pause control would make the mechanism unmistakable.
- 2.3.3 is Level AAA, so it is a goal and not a legal minimum, but the page can meet it at almost no cost because every interaction above has a no-movement variant.
- 2.3.1 and the like: a single pop and one ring is one luminance change, far below three flashes per second. Rapidly repeating double taps should not stack flashing full-screen effects, which is another reason to keep the pointer heart small (96 px) and not flash the whole poster.
- 2.2.1 and Undo: Undo for a like is also available by pressing the like button again, so the toast is a convenience and its timeout is not a time limit. Undo for "Not for me" would have no other route unless the Interests dialog or another control can reverse it, so that toast should either stay until dismissed or pause while hovered or focused and remain long enough to reach by keyboard. A keyboard shortcut for undo would help, since the toast sits after the dialogs in the DOM.
- Double tap is an addition, not a replacement: the Like button and the L key remain, so the gesture is never the only way to like.
- `calm` is read each time it is used (`calm.matches`), so a viewer who flips the setting mid-session is respected for script-driven effects without a `change` listener.

### Gaps
- No user testing or assistive-technology testing was done; the mapping of criteria to this page is my reading of the W3C texts.
- I did not find WCAG guidance specific to haptics on the web. Apple's advice to make haptics optional is the nearest source.
- Whether a status region that contains a button is announced well by current screen readers was not verified.

## 7. Small, dependency-free, permissively licensed references worth studying

### Takeaway
There are four good ones, and none needs to be installed: copy a value or read the technique. Open Props (MIT) for ready-made easing and spring values, the Linear Easing Generator (Apache-2.0) to make a custom spring, Adam Argyle's GUI Challenges (Apache-2.0) for a complete plain-JavaScript toast, and Ana Tudor's Twitter-heart write-up for how a like burst is put together. Sonner and Vaul (both MIT) are React libraries, useful only to read for timing choices.

### Cited Findings
- Open Props is MIT licensed, about 5,600 stars, last pushed 11 October 2026. Its easing file includes `--ease-3: cubic-bezier(.25, 0, .3, 1)`, `--ease-out-3: cubic-bezier(0, 0, .3, 1)`, `--ease-out-5: cubic-bezier(0, 0, 0, 1)`, `--ease-elastic-out-3: cubic-bezier(.5, 1.25, .75, 1.25)` and five `linear()` springs. — [argyleink/open-props](https://github.com/argyleink/open-props); [props.easing.css](https://raw.githubusercontent.com/argyleink/open-props/main/src/props.easing.css) (read 2026-12-24)
- Open Props' gentlest spring, copied exactly: `--ease-spring-1: linear(0, 0.006, 0.025 2.8%, 0.101 6.1%, 0.539 18.9%, 0.721 25.3%, 0.849 31.5%, 0.937 38.1%, 0.968 41.8%, 0.991 45.7%, 1.006 50.1%, 1.015 55%, 1.017 63.9%, 1.001);` — [props.easing.css](https://raw.githubusercontent.com/argyleink/open-props/main/src/props.easing.css)
- A livelier one, about 16 % overshoot: `--ease-spring-3: linear(0, 0.009, 0.035 2.1%, 0.141 4.4%, 0.723 12.9%, 0.938 16.7%, 1.017, 1.077, 1.121, 1.149 24.3%, 1.159, 1.163, 1.161, 1.154 29.9%, 1.129 32.8%, 1.051 39.6%, 1.017 43.1%, 0.991, 0.977 51%, 0.974 53.8%, 0.975 57.1%, 0.997 69.8%, 1.003 76.9%, 1);` — [props.easing.css](https://raw.githubusercontent.com/argyleink/open-props/main/src/props.easing.css)
- The Linear Easing Generator by Jake Archibald and Adam Argyle "comes pre-loaded with all of the math required to convert spring parameters into a highly-optimized `linear()` string"; Easing Wizard is an alternative with a user-set duration. The generator's repository is Apache-2.0 (last pushed August 2024). — [Josh W. Comeau, "Springs and Bounces in Native CSS"](https://www.joshwcomeau.com/animation/linear-timing-function/); [jakearchibald/linear-easing-generator](https://github.com/jakearchibald/linear-easing-generator)
- GUI Challenges is Apache-2.0 (about 3,000 stars, last pushed February 2025) and holds the source of the toast described in section 1: three keyframes, CSS custom properties for duration and travel, and about 30 lines of plain JavaScript. — [argyleink/gui-challenges](https://github.com/argyleink/gui-challenges); [web.dev, "Building a toast component"](https://web.dev/articles/building/a-toast-component)
- Ana Tudor's article breaks the Twitter heart into stages with keyframe percentages (heart hidden until 17.5 %, circle full at 15 %, ring gone by 30 %, particles visible from 25 %), all in CSS. — [CSS-Tricks, "Recreating the Twitter Heart Animation"](https://css-tricks.com/recreating-the-twitter-heart-animation/) (29 June 2016)
- Emil Kowalski's animation standards file is a one-page checklist of durations, easings and "when not to animate" rules. — [emilkowalski/skills STANDARDS.md](https://raw.githubusercontent.com/emilkowalski/skills/main/skills/review-animations/STANDARDS.md)
- Sonner (toasts) and Vaul (drawers) are MIT licensed and actively maintained (pushed 21 and 23 December 2026). — [emilkowalski/sonner](https://github.com/emilkowalski/sonner); [emilkowalski/vaul](https://github.com/emilkowalski/vaul)
- MDN's `@starting-style` page has a complete popover-with-backdrop example in about 40 lines of CSS, and points to the `<dialog>` page for the dialog version. — [MDN @starting-style](https://developer.mozilla.org/en-US/docs/Web/CSS/@starting-style)
- Chrome's scroll-state article has a 15-line snapped-item example wrapped in `@supports (container-type: scroll-state)` and `prefers-reduced-motion: no-preference`, a good model of progressive enhancement even though the feature is Chromium-only. — [Chrome for Developers, "CSS scroll-state()"](https://developer.chrome.com/blog/css-scroll-state-queries) (15 January 2025)

### Inferences
- For the like pop, the explicit three-keyframe animation in item 1 is easier to read and tune than a spring. If a spring is wanted, paste `--ease-spring-3` as a custom property and animate `scale` from about 0.5 to 1 over 500 ms; because `linear()` is Baseline widely available, no `@supports` fallback is needed for current browsers.
- Copying one custom property from an MIT project is within its licence; keeping a one-line comment naming Open Props beside the value is the polite and simplest way to preserve attribution.
- Sonner and Vaul are React packages, so they are references for behaviour (hover pauses the toast timer, drawers follow the finger) and not code to lift into a no-build page.

### Gaps
- I did not find a small, dependency-free, licensed snippet specifically for the "heart at the tap point" effect; the tutorials found are blog posts without a stated licence, so the sketch in section 1 is written from scratch.
- Easing Wizard's licence and the generator's hosted URL were not checked.
- I did not audit the code quality of the tutorials seen only in search results.
