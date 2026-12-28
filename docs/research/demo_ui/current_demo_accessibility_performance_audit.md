# Current demo: accessibility, performance and robustness, measured on 24 December 2026

**What this is.** A measurement of the demo page as it exists today (`src/recsys/demo/static/index.html`, `style.css`, `app.js`; 3,663 + 9,883 + 16,969 bytes). Every number below was produced by a script on this laptop unless it is marked "from code" or sits under *Inferences*. Nothing in the repository was changed except this file. Suggested fixes are described, not applied; where a fix is marked "verified", the CSS or JavaScript was injected into the test browser only and the measurement repeated.

**How it was measured.** Real Google Chrome 159.0.8154.113 in headless mode, driven by playwright-core 1.66.1, with axe-core 4.14.1 injected for rule checks and the Chrome DevTools Protocol for performance numbers. The page was served by a private copy of `recsys demo` on port 8022 (bundle `runs/demo-v1/bundle.json`: 7,583 videos, 68 topics; a scratch SQLite file). Default viewport 1280×800 at device pixel ratio 1; "mobile" means 390×844 with touch emulation. Headless Chrome on this laptop composites with the GPU (AMD Radeon 780M and NVIDIA RTX 4070 Laptop were reported, `gpu_compositing: enabled`) and ticks at about 165 frames per second (about 1,105 to 1,128 frame starts per 6.7 seconds), so "dropped frames" are counted against 165 Hz, a stricter bar than a 60 Hz screen.

**Caveat on timing numbers.** The laptop was shared with other jobs throughout. During the performance runs the whole machine was 22 to 38 percent CPU-busy with 1.2 to 1.9 GB of 15.6 GB memory free (two of the fix-variant runs saw 48 to 73 percent). Counts (DOM nodes, layers, animations, contrast ratios, pixels) are exact. Frame rates and millisecond timings are from single runs under that load and should be read as "about".

**Standards.** WCAG criterion names and levels quoted without their own link (1.3.1 A, 1.4.3 AA, 1.4.4 AA, 1.4.10 AA, 1.4.12 AA, 2.4.3 A, 2.4.7 AA, 2.4.13 AAA, 2.5.3 A, 2.5.5 AAA, 3.1.2 AA, 4.1.2 A, 4.1.3 AA) were checked today against the [WCAG 2.2 Recommendation](https://www.w3.org/TR/WCAG22/), which also says that text that is "pure decoration" has no contrast requirement and that large text (at least 18 point, or 14 point bold) needs 3:1.

**Severity scale used here.** High: hides content or a focus indicator, or blocks an action, for a plausible viewer setup, and fails a WCAG 2.2 level A or AA criterion. Medium: fails an A or AA criterion in a secondary flow, or clearly degrades the experience. Low: polish, or only a AAA or best-practice miss.

**The findings that matter most, in order.**

1. High, narrow layout only (under 900 px wide, which includes a 1280 px window at 200 percent zoom): the focus ring on the feed scroller is completely hidden, and that is exactly where keyboard focus lands after the start screen closes. 0 ring pixels measured against 12,444 on desktop. A 2-rule CSS fix was verified.
2. High at 200 percent zoom and on short, wide windows: the poster title grows to 54 to 72 px and covers the top bar, the reason label and the caption on 7 of 8 cards. A one-line CSS cap was verified to clear all real cards at 640×400.
3. Medium: old cards are never removed and every card keeps seven animated texture rows, so the main thread's frame rate during scrolling fell from about 155 to about 73 frames per second between 32 and 215 cards in the page, and the share of frames with no fresh main-thread update rose from 7 to 56 percent. Scrolling itself stayed smooth because the compositor kept drawing. Two small fixes were verified: `content-visibility: auto` on cards (about 140 frames per second at 219 cards, identical pixels), and updating the progress bar only when the clock text changes (idle layer bookkeeping from about 1.1 seconds per 2 seconds to under 0.01).
4. Medium: no loading state and no request timeout. A feed request that never answers blocks every later load for good with no message; a 3-second delay shows an empty black feed for 3.7 seconds.
5. Medium: in the Interests dialog at 1366×768 with six topics, two chips receive keyboard focus while fully hidden behind the sticky Done button (WCAG 2.4.11). `scroll-padding-bottom` was verified to fix it.
6. Medium: the J, K and L shortcuts fire wherever focus is (pressing L while focused on the Interests button liked the video), with no way to turn them off (WCAG 2.1.4, level A).
7. Medium: keyboard focus is dropped to the page body after "Not for me" and after More, Less or Remove in the Interests editor.
8. Medium: screen-reader structure of the feed is thin: 0 of 8 cards have a name, there are 0 headings, "Not for me" and "Why" are named identically on every card, and pausing changes nothing in the accessibility tree.
9. Medium: when the server stops, feedback events are lost and never retried, the Like button still says "Liked", and nothing recovers by itself when the server returns.

Colour contrast is in good shape: every text and background pair in the normal phone and desktop layouts passes WCAG AA for all 252 hues the page can produce.

**Scripts and outputs.** These were temporary files and are not in the repository. Below, scripts are named directly, text and JSON results are under `out\`, and screenshots are under `shots\`.

| Script | What it does | Main outputs in `out\` |
| --- | --- | --- |
| `axe.mjs` | axe-core scan of eight states at desktop and mobile size | `axe-desktop.json`, `axe-mobile.json`, `.log` |
| `contrast.mjs` | Converts the three OKLCH colours to sRGB with Chrome's own canvas for every producible hue, measures where each text sits on the gradients, computes WCAG ratios, then checks against real screenshot pixels | `contrast.json`, `contrast.log` |
| `focus.mjs` | Keyboard-only journey: Tab order, shortcuts, dialog focus | `focus.log` |
| `ring.mjs` | Screenshots each control focused and unfocused and counts ring-coloured pixels that appeared | `ring-<size>.log`, `ring-<size>-fixed.log` |
| `obscured.mjs`, `layout.mjs` | Tab through dialogs checking whether the focused control is covered; overlap, cut-off and target-size checks at 18 viewport sizes | `obscured.log`, `layout-a/b/c.log`, `*-fixed*.log` |
| `semantics.mjs` | Accessibility-tree snapshots, names, states, language attributes | `semantics.log` |
| `motion.mjs` | Animation and scroll behaviour with and without reduced motion | `motion-reduce.log`, `motion-normal.log` |
| `perf.mjs` | Scrolls to 8, 50, 100, 200 cards; DOM, memory, layers, and a traced 10-step scroll; optional injected fix variants | `perf-base1.log`, `perf-cv.log`, `perf-inactive.log`, `perf-near.log`, `perf-tick4.log` |
| `net.py` | Sizes, headers and timings of static files and API calls | `net.log` |
| `robust.mjs`, `final.mjs` | Slow, hung and refused requests; background tab; blocked storage; real server stop | `robust-*.log`, `final.log` |

## Accessibility rules: what does an axe-core scan report in each main state, and which reports are real?

### Takeaway
axe-core 4.14.1 found three distinct rule violations across eight states, of which two are real but small (a button placed directly inside a list, and the Like button's visible word "Liked" missing from its accessible name) and one is a false alarm (low contrast on the decorative background texture). The start screen and the Why dialog scan clean. axe cannot see the larger problems in this audit (hidden focus ring, covered focus, shortcuts, feed structure), so a clean scan here does not mean accessible.

### Cited Findings
Results per state, desktop 1280×800 and mobile 390×844 [measured: `axe.mjs`, `out\axe-desktop.json`, `out\axe-mobile.json`]:

| State | Violations | "Needs review" items | Rules passed |
| --- | --- | --- | --- |
| Start screen, empty | 0 | 0 | 25 |
| Start screen, typed "basketball" with one match | 0 | 0 | 25 |
| Start screen, two topics chosen | 1: `list` | colour contrast on 4 chip elements; label mismatch on 2 Remove buttons | 26 desktop, 25 mobile |
| Feed card with yellow "Matches" label | desktop 2: `color-contrast` (4 texture rows), `page-has-heading-one`; mobile 1: `color-contrast` (5 rows) | colour contrast, 5 desktop and 8 mobile elements | 34, 33 |
| Feed card after Like | as above plus `label-content-name-mismatch` | as above | 33, 32 |
| Why dialog | 0 | 0 | 19 |
| Interests dialog, five topics and a "nothing matches" message | 1: `list` | colour contrast on 6 (desktop) or 4 (mobile) chip elements; label mismatch on 5 Remove buttons | 27 |
| Feed card with white "Popular" label | desktop 1: `page-has-heading-one`; mobile 0 | colour contrast, 10 and 13 elements | 32, 33 |

- Real, Low. `list` (WCAG 1.3.1, level A; axe impact "serious"): once two or more topics are chosen, the "Clear all" button is appended as a direct child of `<ul id="chosen">`; measured children were `LI, LI, BUTTON`. Fix: in `renderInterests`, wrap the button in an `<li>`, or append it after the list instead of inside it. [measured: `axe.mjs`, `semantics.mjs`]
- Real, Low. `label-content-name-mismatch` (WCAG 2.5.3 Label in Name, level A): after liking, the button shows "Liked" but its accessible name stays "Like: 这就是詹姆斯…". A speech-input user who says "click Liked" will not hit it. Fix: keep the visible word as "Like" and let the filled heart plus `aria-pressed="true"` show the state, or drop `aria-label` and name the button from its own text plus a visually hidden title. [measured: `axe.mjs`, `semantics.mjs`]
- False alarm. `color-contrast` 1.41:1 on `.drift span` (the large repeated topic word, for example foreground `#007e22` on `#006414`): this text is `aria-hidden` background texture, and WCAG 1.4.3 exempts pure decoration. axe still tests it because it is rendered text. It can be ignored, or silenced by drawing the texture from a `::before` with `content: attr(data-topic)` so that it is no longer DOM text. [measured: `axe.mjs`]
- Real, Low, best practice only (not a WCAG failure). `page-has-heading-one`: in the feed state the page has no headings at all; the only `<h1>` lives in the closed start dialog. It was reported at desktop size and not under mobile emulation; the reason for that difference was not investigated. Fix: make "RecSys" an `<h1>`, and see the feed-structure fix under the screen-reader question. [measured: `axe.mjs`; `semantics.mjs` counted 0 visible headings]
- False alarm. "Needs review: label mismatch" on the × buttons named "Remove Basketball" and so on: × is a symbol, not a text label, so 2.5.3 does not apply. [measured: `axe.mjs`]
- Resolved by hand. Every "needs review" colour-contrast item was caused by gradients, the poster's `::after` overlay or overlapping elements that axe cannot evaluate. All of them were computed separately and pass; see the contrast question. [measured: `contrast.mjs`]
- A ninth scan meant for the paused state is excluded: pressing Space while the Interests button had focus opened the Interests dialog instead of pausing, so that scan captured the wrong state. This is the browser's normal button behaviour, noted again under keyboard.

Already passes: axe reported nothing beyond the items above, so its checks on control names, ARIA attribute validity, document language and title, and zoom locking raised no problem in any state (19 to 34 rules passed per state). The browser console showed 0 errors or warnings in every state.

### Inferences
- An automated scan is a floor. Of the nine top findings in this audit, axe reported none.

### Gaps
- Windows High Contrast (forced colours) was not scanned or viewed.
- No second engine (for example Lighthouse or IBM Equal Access) was run for comparison.

## Contrast: across every hue the page can produce, what is the lowest ratio for each text and background pair, and which fall under WCAG 2.2 AA?

### Takeaway
Nothing fails in the normal phone and desktop layouts: the lowest text ratio anywhere over the poster is 4.31:1 for the large title (it needs 3:1) and every other text is at 5.8:1 or better. The only text that dips under AA is the 12 px "Like" label when the window is short and wide (640×400, which is a 1280×800 window at 200 percent zoom), at 4.31:1 for 54 of 252 hues. Two non-text items are weak: the text input's border (1.43:1) and the focus ring drawn inside a selected More or Less segment (1.32:1 against the white fill).

### Cited Findings
Method facts [measured: `contrast.mjs`, `out\contrast.log`]:
- The page can produce 252 integer hues: the 20 hand-picked ones plus the fallback range 130 to 379 (that is 130 to 359 and 0 to 19). The current bundle uses 36 of them as a first topic.
- Chrome's own sRGB rendering of `oklch(0.43 0.15 H)` (poster) has relative luminance 0.068 to 0.106 across those hues (darkest at hue 347, lightest at 190); the texture `oklch(0.51 0.17 H)` 0.115 to 0.173 (lightest at 188); the title stroke `oklch(0.17 0.05 H)` 0.004 to 0.006. Painted screenshot pixels matched the canvas conversion to within 1/255 on one channel for all 36 bundle hues.
- For each text the script took its highest position on real cards (24 cards on phones, 10 on desktop), worked out how dark the bottom gradient (`transparent` to 78 percent black over the lower 55 percent) or the top-bar gradient is at that point, and blended. "Over texture" is the worst case where a lighter texture glyph is directly behind the text. Text shadows were ignored, which is the conservative reading.

Lowest ratio over all 252 hues (first number over plain poster, second over a texture glyph):

| Text | 390×844 phone | 320×568 | 1280×800 desktop | 640×400 (200% zoom) | Needs |
| --- | --- | --- | --- | --- | --- |
| Poster title, white `#f6f5f2`, 48 to 96 px bold | 6.18 / 4.31 | 6.18 / 4.31 | 6.18 / 4.31 | 6.18 / 4.31 | 3 (large) |
| Creator, 15 px bold | 12.58 / 10.54 | 10.43 / 8.21 | 12.13 / 10.02 | 9.05 / 6.85 | 4.5 |
| Caption, 15 px | 13.33 / 11.40 | 11.45 / 9.28 | 12.94 / 10.95 | 10.37 / 8.15 | 4.5 |
| Topic tags, grey `#dddcd7`, 13 px | 12.12 / 10.98 | 11.37 / 10.02 | 11.97 / 10.78 | 10.39 / 8.83 | 4.5 |
| Playback clock, grey, 12 px | 12.77 / 11.85 | 12.38 / 11.32 | 12.69 / 11.74 | 11.86 / 10.64 | 4.5 |
| Rail label "Like", 12 px | 10.72 / 8.50 | 8.09 / 5.96 | 18.05 (on page background) | 6.18 / **4.31** | 4.5 |
| Rail label "Not for me" | 12.86 / 10.86 | 10.81 / 8.60 | 18.05 | 8.52 / 6.35 | 4.5 |
| Top bar "RecSys", 19 px heavy | 7.91 / 5.80 | 7.91 / 5.80 | 18.05 | 7.91 / 5.80 | 3 (large) |
| Top bar buttons, 15 px | 8.22 / 6.08 | 8.22 / 6.08 | 18.05 | 8.22 / 6.08 | 4.5 |

- Pixel check on real screenshots (text hidden, lightest pixel behind each text box, 36 bundle hues): phone title 4.34 at hue 197, creator 11.98, caption 12.95, tags 12.17, clock 11.82, rail label 8.54, brand 5.89, bar button 6.15; desktop title 4.34, creator 11.62, caption 12.58, tags 11.18, clock 11.79. These agree with the computed table. [measured: `contrast.mjs`]
- The title's fill against its own dark outline is at least 17.11:1 for every hue, so the glyph edges are always crisp even over texture. [measured]
- Reason labels: dark `#111` text on white `#f6f5f2` is 17.32:1 and on yellow `#ffd23f` is 13.08:1. The same pairs cover the toast, the primary button, the selected More or Less segment and the yellow count badge. [measured]
- Dark panels: muted grey `#a9a8a3` is 7.21:1 on the dialog panel `#1b1b1e` and 8.26:1 on the page background `#0b0b0c`; main text is 15.76:1 and 18.05:1; the input placeholder `#85847f` on `#101012` is 5.07:1. All pass 4.5:1. [measured]
- Non-text: the yellow focus ring against the poster is at least 4.67:1 and against texture 3.26:1; the red liked heart `#ff4d5e` on its 42 percent black disc is at least 3.81:1 (3.08:1 over texture); the white icon strokes at least 9.15:1. All pass the 3:1 that WCAG 1.4.11 asks for user-interface components and focus indicators. [measured; requirement: [Understanding 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)]

Problems:
- Low. At 640×400 the rail's "Like" label sits at 40 percent of the poster height, above where the gradient starts, so over a texture glyph it is 4.31:1, under 4.5:1 for 54 of 252 hues (163 to 215 and 218; in the bundle those are the topics with ids `arts` at 170, `education` at 197 and `travel` at 200). Over plain poster it is 6.18:1 and it has a text shadow. Fix: give rail labels a faint dark backing on narrow layouts (`.rail span { background: rgb(0 0 0 / .35); border-radius: 4px; padding: 0 4px; }`), or start the gradient higher when the window is short. Not tested.
- Low. The text input is marked only by a border of `#36363b` on `#1b1b1e` (1.43:1; 1.64:1 on the start screen) and a fill that differs from the panel by 1.11:1. WCAG says a boundary "is only required when there is no other visual way" to identify the control, and here a visible label and placeholder do that, so this is a soft miss, not a clear failure. Fix: `input { border-color: #77767a; }` (3.81:1 on the panel and 4.36:1 on the start screen by the same formula; not tried in the page). [measured: `contrast.mjs`; rule: [Understanding 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)]
- Low. The focus ring on a selected More or Less segment is drawn inside the button (`outline-offset: -3px`) on its white fill: the ring pixels differ from the unfocused pixels by only 1.31 to 1.32:1 (100 percent of ring pixels under 3:1). It is still perceivable because its outer edge touches the dark border, as the screenshot `shots\ring-640x400-pressed-segment.png` shows, but WCAG's guidance is that an indicator inside a component "must contrast with the adjacent color(s) within the component". Fix: `.choice [aria-pressed="true"]:focus-visible { outline-color: #111; }`. Not tested. [measured: `ring.mjs`; rule: [Understanding 1.4.11](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html)]

### Inferences
- The grey tags and clock depend on the gradient: placed directly on texture, `#dddcd7` would be 3.43:1 and fail for 162 of 252 hues. Any redesign that shortens or lightens the bottom gradient needs this re-checked.
- "Counted as a long view" (yellow, 12 px) was not swept separately. It sits beside the clock on the same background and yellow `#ffd23f` is slightly darker than the clock's grey, so it should be about 11:1.
- Because the texture's luminance peaks around hues 185 to 200 (teal and cyan), any future hue-related contrast problem will show there first.

### Gaps
- Measured for an sRGB screen. On a wide-gamut display Chrome may paint the out-of-gamut OKLCH colours more saturated, which could shift ratios slightly; not measured.
- Hover states (12 percent white wash on top-bar buttons over the poster) were not swept.

## Keyboard and focus: can everything be done by keyboard, is the ring always visible, does focus move sensibly, and do the letter shortcuts conflict?

### Takeaway
Every action can be done from the keyboard and dialogs open, trap and return focus correctly. Four things go wrong: the feed's focus ring is invisible in the narrow layout, focus can sit fully behind the sticky dialog button, focus is dropped to the page body after three kinds of button press, and the J, K and L shortcuts are global with no off switch.

### Cited Findings
Problems:
- High in the narrow layout. `#feed:focus-visible` draws its ring inside the scroller, where the full-bleed poster paints over it: 0 ring pixels appeared at 640×400 (about 6,240 expected) and 0 at 390×844 (about 7,404), against 12,444 at 1280×800 where the poster is narrower than the scroller. After the start screen closes, focus is on `#feed`, so a keyboard user at 200 percent zoom has no visible focus until they press Tab. This fails WCAG 2.4.7 Focus Visible (AA). Verified fix: `#feed:focus-visible { outline: none; } #feed:focus-visible::after { content: ""; position: fixed; inset: 0; z-index: 4; border: 3px solid var(--signal); pointer-events: none; }` produced 3,954 ring pixels at 640×400 and 5,868 at 390×844 with at least 4.2:1 against what it replaced, and left desktop unchanged at 12,444. [measured: `ring.mjs`, `out\ring-640x400.log`, `out\ring-640x400-fixed.log`]
- Medium. Focus hidden behind the sticky button. Tabbing through the Interests dialog with six topics at 1366×768, 2 of 33 stops ("Film & TV" and "Anime & Comics" chips, box 643 to 683 px, button starting at 646 px) were 0 percent visible and 3 more were partly covered; at 1280×800, 7 stops were partly covered; at 390×844, 5. A wider scan with programmatic focus found at least one fully hidden control at 13 of 18 viewport sizes across the start screen and the Interests dialog. WCAG 2.4.11 Focus Not Obscured (AA, new in 2.2) fails when a focused component is "entirely hidden due to author-created content" and names sticky footers as the typical cause and `scroll-padding` as a sufficient technique. Verified fix: `dialog { scroll-padding-bottom: 96px; }` gave 0 fully and 0 partly hidden stops at all three sizes, and none at 12 re-tested sizes. [measured: `obscured.mjs`, `layout.mjs`, `out\obscured.log`, `out\obscured-fixed.log`; rule: [Understanding 2.4.11](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html)]
- Medium. Global single-letter shortcuts. With focus on the Interests button, L changed the active card's Like from false to true and J moved the feed from card 0 to card 1; Shift+L also toggles. There is no setting to turn them off or remap them. WCAG 2.1.4 Character Key Shortcuts (level A) requires one of: turn off, remap to include a modifier, or "only active when that component has focus"; it covers letters, digits, punctuation and symbols, and its Understanding page does not address Space or arrow keys. The people affected are speech-input users, whose dictated words arrive as keystrokes, and keyboard users who hit keys by accident. Fix, not tested: in the `keydown` handler, ignore the letter keys unless focus is inside the feed (`if (/^[jkl]$/i.test(event.key) && !event.target.closest("#feed")) return;`), keeping arrows and Space as they are. [measured: `focus.mjs`, `out\focus.log`; rule: [Understanding 2.1.4](https://www.w3.org/WAI/WCAG22/Understanding/character-key-shortcuts.html)]
- Medium. Focus dropped to `<body>` in three places: after Enter on More or Less (the list is rebuilt with `replaceChildren`, destroying the focused button), after Remove, and after Enter on "Not for me" (the button disables itself). Chrome's next Tab resumes nearby (it went to the same row's "More", or to the new card's Like), but a screen reader is left at the top of the document with nothing announced. Fix: after `renderInterests`, re-focus the matching control, for example `$('[aria-label="How much ' + label + '"] [aria-pressed="true"]').focus()`, or after Remove focus `#phrase`; for "Not for me" use `aria-disabled="true"` plus an early return instead of `disabled`, or call `feed.focus()` once the feed has moved. Not tested. [measured: `focus.mjs`]
- Low. When a dialog opens, focus goes to its heading (`tabindex="-1"`), not to the text box, on desktop as well as on touch devices: `(pointer: coarse)` was false in the test browser and focus was still on `h1#welcome-title`. Typing does nothing until one Tab. This matches the ARIA guide's advice for long dialogs ("add `tabindex="-1"` to a static element at the top of the dialog… and initially focus that element"), so it is acceptable; the comment in `openEditor` suggests it was meant for phones only. If typing straight away is wanted on desktop, call `$("#phrase").focus()` when the pointer is fine. [measured: `focus.mjs`, `dbg1.mjs`; guidance: [ARIA APG modal dialog](https://www.w3.org/WAI/ARIA/apg/patterns/dialog-modal/)]
- Low. Tab order grows with the feed. With 10 cards there were 35 Tab stops: 2 in the top bar, the feed, 3 per card, and the Previous and Next arrows last, after every card. Tabbing into a later card does scroll to it and make it the active card. Fix: move the `.step` block before `<main>` in `index.html`, and set `inert` on cards that are not active inside `activate()` so that only the visible card is in the Tab order and the accessibility tree. Not tested. [measured: `focus.mjs`]
- Low. The mouse wheel does nothing while the pointer is over the fixed 232 px sidebar on desktop (0 scroll frames, against a normal scroll over the poster). Fix: `.bar { pointer-events: none; } .bar nav, .bar button, #active-interests { pointer-events: auto; }`. Not tested. [measured: `motion.mjs`]
- Low. Twenty quick ArrowDown presses in about one second moved 4 cards, and holding the key for 1.5 seconds moved 1 (key repeat is ignored by design). Fast skimming by keyboard is therefore slow, though Page Down and End work natively. [measured: `robust.mjs misc`]

Already passes [measured: `focus.mjs`, `ring.mjs`]:
- All actions work without a mouse: Like (L or Enter), Not for me, Why, open Interests, add by typing and Enter, More, Less, Remove, Clear all, New viewer, move (arrows, J, K, Page Down, Home, End), pause (Space on the feed or page).
- Escape closes all three dialogs. Closing the start screen puts focus on the feed with the ring showing (on desktop); closing Why returns focus to that card's Why button; closing Interests returns it to the Interests button; adding a topic keeps focus in the text box.
- Focus is trapped inside open dialogs and Tab can still leave the page to the browser's own controls, so there is no keyboard trap.
- Shortcuts are ignored while a dialog is open (typing "jkl " in the text box typed those characters and moved nothing) and when Ctrl, Alt or Meta is held; Space on a focused button activates the button rather than pausing.
- The 3 px yellow ring is present on every other control at all three sizes, with at least 4.3:1 against the pixels it replaced (11.9:1 or more on dark panels).

### Inferences
- Screen readers in browse mode keep J, K and L for themselves (NVDA and JAWS use single letters for quick navigation), so the shortcuts will usually not reach the page for those users; they lose nothing because arrows and buttons remain. This was not tested with a screen reader.
- Tab stops follow 3 per card plus 5, so about 650 at the 215 cards measured in the performance run.

### Gaps
- Not tested with a real screen reader, switch device or speech-input software.
- Touch gestures (swipe, tap to pause) were not exercised beyond emulated taps.

## Semantics for screen readers: names, roles, states, live regions, the progress bar, the cards, the endless feed, and language

### Takeaway
Controls are well named and the three dialogs are proper modal dialogs, but the feed is exposed as a flat run of unnamed articles with no headings, so a screen-reader user cannot tell cards apart or jump between them, and cannot find out that playback is paused. It follows none of the ARIA feed pattern beyond using `<article>`. Chinese titles and captions are correctly marked `lang="zh"`, with two small leaks.

### Cited Findings
Comparison with the ARIA feed pattern [measured: `semantics.mjs`, `out\semantics.log`; pattern: [ARIA APG feed](https://www.w3.org/WAI/ARIA/apg/patterns/feed/)]:

| The pattern asks for | The page has |
| --- | --- |
| Container with `role="feed"` and a label | `<main aria-label="Video feed">`, no feed role |
| Each unit an `article` with `aria-labelledby` pointing at a distinguishing label | 8 of 8 cards are `<article>`; 0 have any accessible name |
| `aria-posinset` and `aria-setsize` (`-1` when the total is unknown) on each article | none |
| `aria-busy="true"` on the feed while articles are added or removed | never set |
| Page Down and Page Up move focus between articles; Ctrl+End and Ctrl+Home leave the feed | Page Down and Up scroll one card but focus stays on the scroller; articles are not focusable |

Problems:
- Medium. Unnamed cards and no headings: 0 headings are visible in the feed state, so heading navigation finds nothing; "Not for me" and "Why" have the same name on every card (only Like includes the title). Fix: in `renderCard`, give the title an id and make it a heading (`<h2 class="title">`), set `card.setAttribute("aria-labelledby", id)`, and name the other two buttons with the title as well (`aria-describedby` pointing at the same id is enough). Optionally add `role="feed"` on the container, `aria-setsize="-1"`, `aria-posinset`, and toggle `aria-busy` inside `load()`. Not tested with a screen reader.
- Medium. Pause is invisible to assistive technology: the accessibility tree of the active card was identical before and after pausing (the pause icon is `aria-hidden`, and the poster is a `<div>` with a click handler). Fix: add a real pause button with `aria-pressed` (it can sit in the rail), and have the poster click and Space call the same function. This also answers the motion finding below.
- Low. Chip names run together: the buttons read "Film & TV1202 videos", "Gaming739 videos". Fix: `button.append(topic.label, " ", small)` in `chip()`.
- Low. "Counted as a long view" appears with no announcement (it is not inside a live region). Since it explains what the demo is measuring, consider sending it through the existing toast, which has `role="status"`. WCAG 4.1.3 Status Messages (AA) applies to messages like this.
- Low. The toast keeps its old text after fading: 4.8 seconds after "You'll see less Basketball" it was at opacity 0 but still `display: block` with the text in place, so a screen-reader user browsing the page can find a stale message. Fix: clear `textContent` in the same timeout that removes `.show`.
- Low. Language marking leaks. Titles and captions carry `lang="zh"` (16 of 16 loaded cards), which is correct for Simplified Chinese; `zh-Hans` would be more exact. But 1 of 16 loaded titles was the English fallback "Comedy" marked as Chinese (in the bundle, 68 of 7,583 videos fall back to the English topic name and 41 more titles contain no Chinese characters), and the Like button's `aria-label` embeds the Chinese title in an attribute that cannot carry its own language (15 of 16 cards). WCAG 3.1.2 Language of Parts is level AA. Fix: set `lang` only when the text matches `/[\u3400-\u9fff]/`, and name Like with `aria-labelledby` (its own text plus the title element) instead of `aria-label`.
- Low. The poster title repeats inside the caption on 15 of 16 cards, so it is read twice. If the title becomes the card's heading, that is tolerable; otherwise hide one copy from assistive technology.
- Low. The invalid list child reported by axe (see the first question).

Already passes [measured: `semantics.mjs`]:
- Dialogs: all three are `<dialog>` opened with `showModal()` (role dialog, modal, rest of page inert) and named by their visible headings: "What do you want to watch?", "Your interests", "Why this video".
- Toggle state: Like exposes `aria-pressed` false then true; More and Less are a labelled group ("How much Basketball") of two buttons with `aria-pressed`; Remove buttons are named "Remove Basketball".
- The text box is labelled "Type an interest"; the suggestions container is `aria-live="polite"` and its content changed to "Basketball194 videos" on typing; the toast has `role="status"`.
- Landmarks: banner, navigation "Feed controls", main "Video feed", and an "Active interests" list in the sidebar.
- The progress bar has no role, but the same information is present as text next to it ("0:05 / 0:44, simulated at 4×"), and that text is deliberately not live, which avoids four announcements a second. The Why dialog uses a definition list.
- Decorative texture and the pause icon are `aria-hidden`.

### Inferences
- A screen reader's English voice will likely mispronounce or skip the Chinese inside the Like button's label; behaviour varies by screen reader and was not tested.
- With `inert` on non-active cards (suggested under keyboard), a full feed role becomes less important, because only one article would be exposed at a time; naming that one article is the part that matters.

### Gaps
- No screen reader (NVDA, Narrator, VoiceOver, TalkBack) was run; everything here is from Chrome's accessibility tree.

## Motion: does everything stop with reduced motion, and can the moving texture be paused?

### Takeaway
Reduced motion is honoured fully for CSS: zero animations, zero-length transitions and instant keyboard scrolling. The texture can be paused with Space or a click on the poster, but the pause has no visible control, is not hinted at below 900 px, and is cancelled every time the viewer moves to the next card, which sits badly with WCAG 2.2.2.

### Cited Findings
With `prefers-reduced-motion: reduce` emulated [measured: `motion.mjs`, `out\motion-reduce.log`, `out\motion-normal.log`]:
- `document.getAnimations()` returned 0 (against 56 for 8 cards normally: 7 running on the active card, 49 paused on the others); the texture's transform did not change over 400 ms.
- Transition durations on the toast, rail icons and pause icon were all `0s` (normally 0.2 s, 0.12 s, 0.15 s).
- ArrowDown jumped from 0 to 800 px with 0 intermediate frames (normally 48 frames over 437 ms).
- Still moving, by design: the JavaScript-driven progress bar (its scale went 0.66 to 0.92 in 400 ms) and the clock text. The bar is 3 px tall and is the playback indicator, so this is reasonable.
- Not controllable by the page: Chrome's own snap animation after a mouse-wheel or touch scroll (20 frames over about 130 ms in both modes).

Without reduced motion:
- The texture moves at about 47 to 72 CSS pixels per second (one 38-second loop; rows were 3,561 to 5,486 px wide), starts by itself and runs for as long as the card is active.
- Space (or clicking the poster) pauses both the texture and the progress bar: all animations reported `paused`, and neither transform changed over 400 ms.
- Medium. Moving to the next card drops the pause: afterwards no card was paused and the new card was playing. WCAG 2.2.2 Pause, Stop, Hide (level A) applies to movement that "starts automatically, lasts more than five seconds, and is presented in parallel with other content", has no exemption for decoration, and defines paused as "stopped by user request and not resumed until requested by user". A viewer who needs the motion stopped has to pause every card. There is also no visible pause control; the only hint ("space to pause") is hidden below 900 px. Fix: one visible pause button (see semantics) whose state is remembered across cards, for example a `motion-off` class on `<body>` saved in `localStorage`, with `.motion-off .drift span { animation-play-state: paused; }`. Playback of the simulated clock can keep its own per-card pause. Not tested. [measured: `motion.mjs`; rule: [Understanding 2.2.2](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)]

### Inferences
- Whether the present Space shortcut already satisfies 2.2.2 is arguable: a mechanism exists and works from the keyboard. The per-card reset and the missing visible control are what make it weak.

### Gaps
- Nothing was checked for flashing; from the code there is none.

## Resizing: 320 px wide, 200 percent zoom, a very short window, and touch target sizes

### Takeaway
The page reflows without horizontal scrolling at every one of 18 sizes tested, and every touch target is at least 40×40 px. The layout breaks in three situations: short and wide narrow-layout windows (which is what 200 percent zoom on a laptop produces), short desktop windows, and tall desktop windows such as a portrait monitor, where the Like, Not for me and Why buttons end up off screen.

### Cited Findings
Method: for each size the script loaded the feed, put three worst-case titles (34, 18 and 8 Chinese characters, sized with the page's own rule) plus a long caption on the first three cards, left the other five cards real, and compared bounding boxes. "Real" below means the untouched cards. [measured: `layout.mjs`, `out\layout-a.log`, `out\layout-b.log`, `out\layout-c.log`; screenshots `shots\layout-<size>-*.png`]

| Viewport | What it represents | Result |
| --- | --- | --- |
| 390×844, 360×640 | phones | no overlap or cut-off |
| 320×568 | smallest phone, the WCAG reflow width | title runs under the rail icons on 4 of 8 cards (2 of 5 real) |
| 320×480 | very small | title under rail on 8 of 8 (5 of 5 real) |
| 640×400 | 1280×800 window at 200% zoom | title (54 px) covers top-bar buttons, reason label and caption on 7 of 8 cards (4 of 5 real), overlapping the text block by up to 85 px |
| 683×384, 667×375, 844×390 | 1366×768 at 200%; phones in landscape | same pattern on 7 of 8 cards; overlap up to 104, 106 and 146 px; at 844×390 the title (72 px) is also cut off 8 px above the poster |
| 960×540 | 1920×1080 at 200% | clean (desktop layout) |
| 1280×800, 1366×768, 1920×1080, 900×500 | desktop | clean |
| 1280×400, 1280×300 | short desktop window | poster shrinks to 207×368 and 151×268 while the text block stays 15 px type: title overlaps reason label and caption on 7 of 8 cards (4 of 5 real) by up to 32 and 64 px; the keyboard hint in the sidebar is cut off |
| 900×1100, 1024×1366 | tall window, tablet portrait | sidebar covers the left 82 and 95 px of the poster |
| 1080×1920 | portrait monitor | sidebar covers 223 px of the poster and the whole rail is off screen (it starts at x = 1087 in a 1080 px viewport); Like, Not for me and Why cannot be clicked |

- No size produced horizontal page overflow (`scrollWidth − innerWidth` was 0 at all 18), the dialogs always fit and scroll internally, and their primary button stayed in view. WCAG 1.4.10 Reflow is met at 320 px. [measured: `layout.mjs`]
- High at 200 percent zoom. The title's size is set in container-width units (`8.5cqw` to `15cqw`), so a wide, short poster gets a huge title. This is loss of content under WCAG 1.4.4 Resize Text (AA). Verified fix: `.title { font-size: min(var(--size), 8.5cqh); }` left the desktop and phone sizes unchanged (title still 36.72 px at 1280×800), and at 640×400 reduced the problem from 7 cards (4 real) to 1 synthetic worst-case card overlapping by 13 px; 844×390 became clean; 683×384 and 667×375 had no real card touching the bar or caption, with 2 real cards still clipping the rail edge. [measured: `layout.mjs` with injected CSS, `out\layout-fixed-a.log`]
- Medium. Tall desktop windows. The frame's height is `100dvh − 32px` with a fixed 9:16 shape, so its width is never checked against the sidebar and rail. Verified fix: `@media (min-width: 900px) { .frame { height: min(calc(100dvh - 32px), calc((100vw - 496px) * 16 / 9)); } }` gave clean results at 900×1100, 1024×1366 and 1080×1920 (poster 404×718, 528×939 and 584×1038, rail fully on screen) and no change at 1280×800. [measured: `out\layout-fixed-b.log`]
- Medium. Short desktop windows (1280×400 and below) are not helped by either fix. Simplest remedy: only use the desktop layout when there is height for it, by changing the media query to `(min-width: 900px) and (min-height: 560px)`; shorter windows then get the full-bleed layout, which the title cap above keeps readable. Not tested.
- Low. At 320 px wide the title (82 percent of the width) reaches under the rail (the right 76 px). Fix: `.title { width: min(82cqw, 100cqw - 168px); }` in the narrow layout. Not tested.

Touch targets, identical at every size [measured: `layout.mjs`]: rail buttons 68×68; top-bar buttons 105×44 and 103×44 (200×44 on desktop); Previous and Next 48×48; primary buttons and the text box 48 high; topic chips 166×40; More and Less 64×40 and 54×40; Remove 40×40; Clear all 69×40. All pass WCAG 2.5.8 Target Size (Minimum), which asks for 24 by 24 CSS pixels at level AA. The four 40 px-high controls miss the 44 by 44 that 2.5.5 (AAA) and common platform guidance use; raising `min-height` to 44 px on `.chip`, `.choice button`, `.remove` and `.clear` would close that. [rule: [Understanding 2.5.8](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html)]

### Inferences
- The usual setup (Chrome on a laptop at normal zoom) lands in the clean rows, which is probably why these were not noticed.
- Root font size is fixed at 15 px, so the page ignores a larger default font size set in the browser; zoom still works, which is what WCAG 1.4.4 requires.

### Gaps
- WCAG 1.4.12 Text Spacing (extra letter and line spacing) was not tested; the three-line caption clamp is the likely weak point.
- Real browser zoom was emulated by halving the viewport, which is equivalent for layout but was not cross-checked in a visible window.

## Performance: DOM size, memory and frame rate after 50, 100 and 200 cards; long tasks; file and response sizes; request time

### Takeaway
The page stays usable at 200 cards on this laptop, with no JavaScript memory growth and smooth compositor scrolling, but cost rises in a straight line with every card kept: about 45 elements, 7 animations, 4 listeners and 0.45 MB of renderer memory each, and the main thread's frame rate during scrolling halves by 215 cards. The dominant cost is layer bookkeeping ("Layerize", the step where Chrome decides which parts of the page get their own GPU layer), triggered on every frame because the progress bar's style is rewritten every frame and every texture row on every card is an animated layer candidate. Network cost is negligible: 30.7 kB of static files and a 3 kB feed response in about 55 ms.

### Cited Findings
Baseline, one run, cards reached by instant jumps and then a traced scroll of 10 ArrowDown steps (smooth scrolling, 6.7 to 6.8 seconds) [measured: `perf.mjs`, `out\perf-base1.log`, `out\perf-base1.json`]:

| Cards scrolled past | 8 | 50 | 100 | 200 |
| --- | --- | --- | --- | --- |
| Cards in the page | 32 | 67 | 117 | 215 |
| Elements (`querySelectorAll("*")`) | 1,491 | 3,034 | 5,272 | 9,646 |
| DOM nodes including text (DevTools counter) | 2,922 | 5,850 | 10,096 | 18,386 |
| Event listeners | 178 | 318 | 518 | 910 |
| CSS animations (7 running, rest paused) | 224 | 469 | 819 | 1,505 |
| JavaScript heap after forced garbage collection, MB | 2.45 | 2.52 | 2.58 | 2.67 |
| Renderer processes, private memory, MB | 109 | 139 | 163 | 192 |
| GPU process, private memory, MB | 256 | 249 | 259 | 263 |
| Compositor layers (of which painted) | 96 (92) | 96 (92) | 96 (92) | 96 (92) |
| Area of painted layers, megapixels | 87.8 | 100.7 | 92.8 | 94.5 |
| While idle and playing, 2 s: main-thread frames | 326 | 275 | 233 | 151 |
| While idle: Layerize time per frame, ms | 3.67 | 4.31 | 5.03 | 7.12 |
| During scroll: `requestAnimationFrame` rate, per second | 154.5 | 133.5 | 104.4 | 72.6 |
| During scroll: time per main-thread frame, ms | 6.5 | 7.3 | 9.6 | 13.7 |
| During scroll: frames with no fresh main-thread update ("DroppedFrame" trace events of frame starts) | 77 of 1,105 (7%) | 199 of 1,116 (18%) | 411 of 1,111 (37%) | 629 of 1,128 (56%) |
| During scroll: frames the compositor drew | 1,092 | 1,112 | 1,110 | 1,106 |
| During scroll: Layerize total, ms | 4,073 | 4,106 | 3,898 | 3,805 |
| During scroll: style recalculation / pre-paint / paint / script, ms | 224 / 163 / 49 / 221 | 184 / 181 / 64 / 255 | 149 / 191 / 110 / 290 | 110 / 194 / 188 / 235 |
| Long tasks over 50 ms during scroll | none | none | none | none |
| Longest gap between animation frames, ms | 78.9 | 30.4 | 30.4 | 60.6 |

- Medium. Main-thread frame rate falls with feed length, as the table shows, while the compositor keeps drawing about 1,100 frames in every run. In practice the scroll animation and texture stay smooth, and what degrades is anything driven by JavaScript (the progress bar, the clock, response to key presses). No single task exceeded 50 ms at any size; one "long animation frame" of 58 to 77 ms appeared at the 8-card and 200-card checkpoints.
- Medium. The page is busy even when nothing is happening. With a card simply playing, Layerize alone took 1,195 ms of a 2,000 ms window at 32 cards (and 1,075 to 1,185 ms at the larger sizes, spread over fewer frames). The trigger is `tick()`, which writes `.fill.style.transform` on every animation frame; each write makes Chrome re-run layer bookkeeping over 96 layers and every animated row. During the scroll test Layerize was 3.8 to 4.1 seconds of 6.7. This is fan and battery cost on a laptop.
- Each texture row is its own GPU layer of roughly 8,347×153 px (measured with 10 cards: 42 layers had the reason "ActiveTransformAnimation"). Chrome limits layers to cards near the viewport, which is why the count stays at 96, but 88 to 101 megapixels of layer area is large for a page of text. [measured: `dbg3.mjs`, `perf.mjs`]
- JavaScript memory does not leak: the heap grew 0.22 MB across 183 extra cards. Renderer private memory grew 83 MB over the same span, about 0.45 MB per card. GPU memory was flat.

Fix candidates, each injected into the test browser and measured at about 200 cards (single runs) [measured: `perf.mjs`, `out\perf-cv.log`, `out\perf-inactive.log`, `out\perf-near.log`, `out\perf-tick4.log`]:

| Variant | Cards | Layers | Idle Layerize per frame, ms | Scroll frame rate, per second | Frames with no fresh update |
| --- | --- | --- | --- | --- | --- |
| Page as it is | 215 | 96 | 7.12 | 72.6 | 56% |
| `.card { content-visibility: auto; contain-intrinsic-size: auto 100dvh; }` | 219 | 48 | 1.08 | 140.1 | 16% |
| `.card:not(.playing):not(.is-paused) .drift span { animation: none; }` | 219 | 16 | 1.17 | 157.7 | 4% |
| Same, but keeping the texture on the two neighbouring cards (uses `:has()`) | 211 | 32 | 4.19 | 121.7 | 29% (machine at 48 to 73% CPU) |
| In `tick()`, write the bar's transform only when the clock text changes (about 4 times a second), plus `.fill { transition: transform .25s linear; }` | 264 | 125 | 0.02 | 135.5 | 24% |

- The `content-visibility` variant painted exactly the same pixels as the unmodified page: 0 of 3,072,000 pixels differed across three cards at 1280×800 and 0 of 987,480 at 390×844 (motion off, clock hidden). It is the lowest-risk single change. [measured: `final.mjs`, `out\final.log`; background: [web.dev, content-visibility](https://web.dev/articles/content-visibility), which explains that off-screen content skips rendering work, stays in the DOM and accessibility tree, and needs `contain-intrinsic-size` as a placeholder size]
- The `animation: none` variant is the fastest, but a row would visibly jump to its offset at the moment a card becomes active, because rows currently start part-way through the loop.
- The `tick()` change removes the idle cost almost completely (1,195 ms to 3 ms of Layerize per 2 seconds at 32 cards; 1,075 ms to 6 ms at the largest size) and is three lines of JavaScript plus one of CSS. The variant changed two things at once, fewer style writes and a CSS transition that lets the compositor move the bar, and the two were not measured separately.

Sizes and timings [measured: `net.py`, `out\net.log`, machine at 22 to 24 percent CPU; and `perf.mjs` resource timings]:

| Item | Size | Time |
| --- | --- | --- |
| `index.html` | 3,663 B (1,339 if gzipped) | median 18 ms of 20 requests |
| `style.css` | 9,883 B (3,011) | 18 ms |
| `app.js` | 16,969 B (5,792) | 20 ms |
| `icon.svg` | 157 B | 15 ms |
| Three static files plus icon | 30,672 B (10,290 if gzipped) | |
| `POST /api/sessions` | 74 B | 21 ms |
| `GET /api/topics` | 587 B | median 14, max 17 ms |
| `GET /api/profile` | 74 B | median 18, max 20 ms |
| `POST /api/topics/resolve` | 18 to 114 B | 16 to 36 ms |
| `GET /api/feed?limit=8` | 2,617 to 3,164 B, median 2,944 (largest seen in a browser run 4,421) | 30 direct requests: median 59, 95th percentile 68, max 71 ms; 37 in-browser: median 53, 95th percentile 71, max 78 ms |
| `GET /api/feed` with 60 `exclude` ids | 786-character query string | 65 ms |
| `POST /api/events` | small | median 30, max 38 ms (in-browser: median 26, max 58 over 208) |

- Feed time does not grow with history: the first five pages took 60, 54, 67, 59 and 51 ms and the last five (with 240 videos already shown) 63, 58, 56, 71 and 49 ms.
- The server sends no `Content-Encoding` and no `Cache-Control`; it does send `ETag` and `Last-Modified`, and a conditional request returned 304. On loopback none of this matters. Low.
- Start screen in a freshly launched browser: DOM ready at 165 to 199 ms, load event at 187 to 227 ms, first paint at 684 to 892 ms (the dialog opens only after the session and topics calls return), layout shift 0. Until first paint the page shows only the header on black. Low. [measured: `perf.mjs`, two runs]
- One event request is sent per card shown, in a strict chain, and each feed load waits for that chain; 208 event posts in the 200-card run.

### Inferences
- From the last two baseline points (9.6 ms per frame at 117 cards, 13.7 ms at 215, about 0.042 ms per extra card), the main thread would drop below 60 frames per second at roughly 290 cards and below 30 at roughly 680. This is a straight-line extrapolation and was not measured.
- On a 60 Hz screen none of the measured sizes would show a visible problem; the 165 Hz frame clock makes the percentages look worse than a typical viewer would experience.
- The test laptop probably runs Windows display scaling above 100 percent, which multiplies layer pixel area; the measurements used a device pixel ratio of 1.
- Combining the `content-visibility` rule with the `tick()` change should remove both costs; the combination was not measured. Removing cards far behind the viewer would cap growth outright but needs scroll-position correction, so it is not a small change.

### Gaps
- Single runs on a shared, loaded machine; no repeat runs for variance.
- Headless only. A visible Chrome window, the laptop's display scaling and battery mode were not measured.
- The effect of real long views (which trim and refetch upcoming cards) on these numbers was not isolated; the scroll test moved faster than a long view takes.

## Robustness: the server stops mid-session, a request is slow, the tab is in the background

### Takeaway
The page fails quietly. A slow feed shows an empty black screen, a request that never answers freezes loading for good, and a stopped server produces a 3.2-second toast per failed call while lost events are never re-sent and the Like button keeps saying "Liked". Recovery after the server returns needs the viewer to scroll up and back down, or reload. Background behaviour is fine: there is no polling and the simulated clock stops.

### Cited Findings
Slow feed, every feed request delayed 3 seconds [measured: `robust.mjs slow`, `out\robust-slow.log`, `shots\robust-slow-first-load.png`]:
- Medium. After "Continue", the feed was empty for 3.7 seconds with no text, spinner, `aria-busy` or cursor change. At the last loaded card, ArrowDown did nothing and nothing indicated that more was coming. Fix: set `feed.setAttribute("aria-busy", "true")` at the start of `load()` and remove it in a `finally`; style it with `#feed[aria-busy="true"]::after { content: "Loading more…"; … }`.
- Medium. "Not for me" keeps the rejected card on screen until the feed answers: 4.1 seconds here, with the button disabled and the toast showing. Fix: call `move(1)` first and let the reload happen behind it.
- Like is immediate (the pressed state flipped without waiting).

Feed request that never answers [measured: `robust.mjs hang`, `out\robust-hang.log`]:
- Medium. 15 seconds later there were still 8 cards, no toast and 0 console errors. After that, scrolling up and down and pressing Like sent 0 further feed requests, and adding an interest and pressing Done produced no "Feed updated" and no change. All loads run through one promise chain and `fetch` has no time limit, so one stuck request blocks everything behind it. Fix: `fetch(url, { …, signal: AbortSignal.timeout(8000) })` in `api()`; the existing `failed()` handler then shows the toast and frees the chain. Not tested.

Server stopped, by refusing connections and then by really killing my server process mid-session [measured: `robust.mjs down`, `final.mjs`, `out\robust-down.log`, `out\final.log`]:
- The toast "The demo server didn't respond. Check that it's still running, then reload." appeared for every failed call (9 of 9 scroll steps) and hid itself after 3.2 seconds, leaving no lasting sign that the page is offline. 16 to 24 console errors.
- Medium. Lost feedback: pressing L showed "Liked" with `aria-pressed="true"` although nothing was saved; 9 events (1 like, 7 shown, 1 long view) were dropped and 0 were retried after the server came back. Fix: on failure in `send()`, push the event body onto an array and flush that array at the start of the next successful `send()` or `load()` (event ids already make re-sends safe), and revert the Like button if its request fails.
- Medium. No self-recovery: at the last card ArrowDown did nothing; with the server back and 4 seconds of waiting, still 8 cards; ArrowDown again, still 8; only ArrowUp then ArrowDown triggered a load (8 to 16 cards). Fix: when a load fails, append a small end card with a "Try again" button that calls `load()`, or retry once on the next key press.
- The Interests dialog still opens with the server down; typing "cats" gave no matches and the same toast. "New viewer" reloads the page and lands on Chrome's "This site can't be reached" page.
- Works: reloading when the server no longer knows the session (profile returns 404) creates a new session and shows the start screen.

Background tab [measured: `robust.mjs hidden`, `out\robust-hidden.log`]:
- Headless Chrome kept reporting `document.visibilityState` as "visible" with another tab in front and with the window minimised, so a truly hidden tab could not be produced. What was observed: behind another tab for 5 seconds, the simulated clock advanced only 2.0 simulated seconds (frames stopped about half a second in), 0 API requests were made, no long view was counted, and playback resumed normally in front.
- Page logic alone: with `document.hidden` forced to true for 3 seconds while frames kept coming, elapsed time stayed at 2,866 ms; half a second after release it was 4,906 ms, which is exactly 4× speed with no catch-up jump.
- The page never polls; requests happen only on viewer actions and card changes.

Other [measured: `robust.mjs misc`, `out\robust-misc.log`]:
- Low. With `localStorage` blocked (it throws a security error when site data is blocked), the first line of `app.js` that reads it throws: no start screen, no feed, no message, only the header. Fix: wrap the read and write in `try { … } catch { }` and keep the session in memory.
- Ten rapid Like clicks produced 11 sequential feed requests and ended in the correct state (not pressed). Harmless; could be debounced.
- Resizing from 1280×800 to 900×600 to 390×844 on card 5 kept card 5 active and exactly snapped. Reload keeps the session without showing the start screen.

One unplanned observation [measured, not reproduced]: about 15 minutes into testing, my first server process began answering very slowly while the laptop was at 58 to 98 percent CPU with under 1 GB of memory free and the server's in-memory footprint had shrunk to 28 MB: `POST /api/sessions` took 12.4 seconds once and several `/api/feed` calls took 20 to 39 seconds. During that period the page showed an empty feed with no message (0 cards several seconds after the start screen closed, and a topic added in the Interests dialog had still not appeared 30 seconds later), which is the slow-feed finding above occurring for real. A restarted server answered about 140 later feed requests in 41 to 97 ms. The cause was not established.

### Inferences
- From code, not measured: in a real hidden tab Chrome stops `requestAnimationFrame`, and `frame()` also checks `document.hidden` and caps each step at 100 ms, so the clock cannot jump on return and a long view cannot be counted while hidden. The CSS texture animation stays "running" but is not painted.
- From code: all text reaches the page through `textContent`, so captions cannot inject markup.
- The stall above was most likely the operating system paging the idle server out under memory pressure, but that is a guess.
- `Object.groupBy` and `AbortSignal.timeout` need recent browsers (Chrome 117 and 103 or later); fine for the Chrome version tested, untested elsewhere.

### Gaps
- The end-of-catalog card was not reached (7,583 videos).
- Two tabs sharing one session, Firefox and Safari were not tested.
- A real background tab in a visible browser window was not tested.
