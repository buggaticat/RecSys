# Text-only poster cards: typography, background, color and icons (CSS and system resources only)

Researched 24 December 2026. Browser-support figures are from the web-features explorer, MDN and caniuse as fetched on that date. "Local check" means something read or computed on the demo laptop this session (installed font files, the page's own source, or a small contrast script), not a web source. Nothing under the repo was changed except this file.

How sources were handled. Opened and read this session: Microsoft Learn (Windows 11 font list, Bahnschrift), W3C pages (clreq, of which roughly the first three quarters were read, and the clreq system-font table), the Chrome i18n post, MDN (font-weight, line-break), every web-features explorer page cited, Evil Martians' OKLCH article, NN/g, CSS-Tricks, the TikTok Newsroom and Instagram Creators posts, the Lucide, Tabler, Heroicons and Phosphor repositories, the Lucide design guide, Google's Material Symbols docs, the Remix Icon licence, Creative Bloq (only the first trend was returned) and Wikipedia on Dieter Rams. Everything else is cited from search-result summaries without opening the page, and should be treated as secondary: this covers most of the product how-to guides in section 1, the trend and "AI slop" posts in section 5, the categorical-color papers and guides in section 6, the video-app commentary in section 7 and the fallback-image sources in section 8.

Grounding from the page source (`src/recsys/demo/static/style.css`, `app.js`): the poster is `oklch(0.43 0.15 var(--hue))`; seven rows of the repeated English topic drift behind the caption at `oklch(0.51 0.17 hue)`; the caption is centered, `font-weight: 900`, `line-height: 1.22`, with `-webkit-text-stroke: .16em` in a dark tint plus `paint-order: stroke fill`; the font stack is `system-ui, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif`; 20 topics have hand-picked hues and the rest are hashed into 130°–380°; hues 55°–125° are skipped; the title is cut to 34 characters.

## 1. Which real products show text as the main content of a full-screen vertical card, and what makes those look designed?

### Takeaway
The products that do this well share four habits: one flat or lightly textured color field, one strong typeface at a large size with short lines, an optional solid highlight box behind each line, and almost no other decoration. None of them outline the text. Sourced detail on exact sizes and weights is thin; most public material is how-to guides, not design specs.

### Cited Findings
- Instagram launched text-only stories ("Type mode") in February 2018, so that a story no longer needed a photo or video — [Fortune, 1 Feb 2018](https://fortune.com/2018/02/01/instagram-stories-type-mode/)
- Type mode offered a small set of named styles (Classic, Modern, Neon, Typewriter, Strong). The "A" button adds a solid colored box behind the text and a second tap makes the box translucent; the box is not available in the Neon or Modern styles — [Social Media Examiner](https://www.socialmediaexaminer.com/how-to-use-instagram-type-mode-in-instagram-stories/)
- Text-only stories now live in Create mode: pick a background color, type, then edit like any story — [Gadget Hacks](https://smartphones.gadgethacks.com/how-to/use-create-mode-make-colorful-text-only-stories-instagram-0182560)
- On 27 August 2024 Instagram added "new and unique fonts, animations and effects in a simplified text tool to reels and stories", and allowed text on photos and carousels — [Instagram Creators blog, 27 Aug 2024](https://creators.instagram.com/blog/new-text-tools-to-help-you-personalize-your-content)
- A Fast Company article is reported (search snippet only; the page returned HTTP 403 to me) to say the 2024 update had six custom typefaces made with the foundry Colophon — [Fast Company](https://www.fastcompany.com/91179761/instagram-new-text-based-tools)
- A content-marketing guide recommends a solid background behind story text so it stays readable — [Content Marketing Institute, Nov 2018](https://contentmarketinginstitute.com/2018/11/instagram-font-hacks/)
- TikTok launched text posts on 24 July 2023 as "a new format for creating text-based content". Listed options: stickers, tags, hashtags, "a variety of background colors to make your text pop", sound, drafts — [TikTok Newsroom, 24 Jul 2023](https://newsroom.tiktok.com/en-us/text-posts); [TechCrunch, 24 Jul 2023](https://techcrunch.com/2023/07/24/tiktok-is-adding-support-for-text-posts/)
- Spotify's lyric share card (search summaries of how-to guides and forum threads, pages not opened): users choose a few lines, a text style and a background color; users have complained after redesigns that the card became narrow, that lyrics "barely fit", and that lyric and title sizes were inconsistent — [Spotify Community thread](https://community.spotify.com/t5/iOS-iPhone-iPad/Lyrics-sharing-looks-different-on-iOS/td-p/7023675); [Spotify Community idea](https://community.spotify.com/t5/App-Features/Bring-back-previous-share-lyrics-design-options/td-p/5443173); [MakeUseOf how-to](https://www.makeuseof.com/how-to-share-spotify-song-lyrics/)
- YouTube Music's lyric card puts song name and artist at the top next to the album art, then the chosen lyrics, then the logo — [Android Authority](https://www.androidauthority.com/youtube-music-lyrics-sharing-rollout-3568658)
- Spotify Wrapped 2025 was described by Spotify as a "visual mixtape", layered with texture and mixing analog and digital looks; its creative director said "every gradient and texture" reflects a mix of emotion and rhythm — [Spotify Newsroom, 3 Dec 2025](https://newsroom.spotify.com/2025-12-03/2025-wrapped-user-experience/)
- Coverage of Wrapped 2025 describes a magazine-like feel with a black-and-white scheme and bold colors used only to highlight artists and covers — [Tom's Guide, Dec 2025](https://www.tomsguide.com/entertainment/music-streaming/spotify-wrapped-2025-has-landed-now-with-more-stats-more-fun-and-additional-social-features)
- Spotify commissioned its own variable typeface, Spotify Mix, in 2024, which shows how much of its identity rests on type — [Spotify Newsroom, 22 May 2024](https://newsroom.spotify.com/2024-05-22/introducing-spotify-mix-our-new-and-exclusive-font/)
- Xiaohongshu cover templates are dominated by the "大字报" (big-character poster) style: very large headline type, high-contrast pairs such as yellow/white/blue, labelled "吸睛大字" (eye-catching big text). Handwritten-style and "新中式" type styles also appear, and long text is split over multi-page sets — [Canva China Xiaohongshu cover templates](https://www.canva.cn/rednote/templates/covers/); [Canva China Xiaohongshu guide](https://www.canva.cn/xiaohongshu-post/)
- Xiaohongshu has a built-in "文字配图" (text-as-image) entry on the publish screen; one writer finds its output text too small — [sspai](https://sspai.com/post/93307)
- Apple Music lyrics are time-synced, karaoke-style, with a full-lyrics fallback when timing is missing — [Apple Support](https://support.apple.com/HT204459)

### Inferences
- The common recipe is: field of one color, one typeface, large size, short lines, optional highlight box. The demo's current card adds two things none of these products use: a thick outline on the text, and seven rows of moving background words competing with the caption.
- The highlight box is the signature device of story-style text (Instagram's "A" button). It is also the most robust contrast device, because the text contrast no longer depends on the background.
- Xiaohongshu's "大字报" style is the closest native precedent for Chinese text as the whole image: fewer characters, bigger, two or three colors.
- Left alignment appears in lyric and editorial cards; centered text appears in story-style posts. Both are legitimate; the choice should be consistent across the feed.

### Gaps
- No design write-up with real type sizes, weights or line lengths for Instagram, TikTok, Spotify or Apple Music was found. Describe these by observation, not by spec.
- No source found on Apple Music's lyric typography or background treatment, and nothing on Kuaishou or Douyin text covers.
- The Fast Company piece on Instagram's 2024 typefaces could not be opened (HTTP 403), so the "six typefaces by Colophon" detail is from a search snippet only.
- Unverified from general knowledge: Chinese short-video covers and subtitles commonly use white or yellow text with a thick dark stroke ("花字"). If true, the current outline reads as "video subtitle", which is on-genre but not "designed poster".

## 2. Chinese typography on the web without shipping fonts

### Takeaway
On Windows the safe Simplified Chinese sans is Microsoft YaHei, which has only Light, Regular and Bold, so the page's `font-weight: 900` silently renders Chinese at Bold while Latin letters get a true Black. This laptop also has variable Noto Sans SC (100–900) and Noto Serif SC (200–900) installed by Windows updates, so naming "Noto Sans SC" first for the title gives real heavy Chinese with no download. Line-breaking controls are uneven: `text-wrap: balance` and `line-break` are safe everywhere, `text-wrap: pretty` and `text-spacing-trim` work in Chrome, phrase-aware breaking does not exist for Chinese.

### Cited Findings
System fonts and weights
- Windows 11 default install: Microsoft YaHei Light, Regular, Bold (plus YaHei UI in the same files), SimSun, NSimSun. DengXian (Light/Regular/Bold), SimHei, KaiTi and FangSong are in the optional "Chinese (Simplified) Supplemental Fonts" feature, not the base install. Segoe UI has Light, Semilight, Regular, Semibold, Bold and Black; Segoe UI Variable, Bahnschrift, Impact, Arial Black, Georgia, Sitka, Cascadia Mono and Segoe UI Emoji are in the base list — [Microsoft Learn, Windows 11 font list (page dated 16 Jun 2022)](https://learn.microsoft.com/typography/fonts/windows_11_font_list)
- Microsoft's font page says YaHei has three weights and no italics; Wikipedia claims Semilight, Semibold and Heavy were added in Windows 10 1803 — [Microsoft Learn, Microsoft YaHei](https://learn.microsoft.com/typography/font-list/microsoft-yahei); contradicted by [Wikipedia](https://en.wikipedia.org/wiki/Microsoft_YaHei). Local check: this laptop has only `msyhl.ttc`, `msyh.ttc`, `msyhbd.ttc`, i.e. three weights.
- In March 2025 Windows 11 began shipping Noto CJK fonts: the Release Preview notes for build 22631.5116 say the update "enhances text quality and customer experience in web browsing for Chinese, Japanese, and Korean languages by introducing the Noto font family" — [Windows Insider Blog, 13 Mar 2025](https://blogs.windows.com/windows-insider/2025/03/13/releasing-windows-11-build-22631-5116-to-the-release-preview-channel)
- Microsoft says the Noto fonts were introduced "in collaboration with Google" as fallbacks for when sites do not specify suitable fonts — [Microsoft Support KB5053657, 25 Mar 2025](https://support.microsoft.com/zh-cn/servicing/os/windows-11/2025/03/march-25-2025-kb5053657-os-builds-22621-5126-and-22631-5126-preview)
- Known issue: blurry CJK text at 96 DPI (100% scaling) in Chromium browsers after the Noto change, attributed to low pixel density — [Microsoft Support KB5058502, 27 May 2025](https://support.microsoft.com/zh-cn/servicing/os/windows-11/2025/05/may-27-2025-kb5058502-os-builds-22621-5413-and-22631-5413-preview)
- A forum report says Chrome picked up Noto Sans SC only when the page's font list had no Chinese-capable font (anecdotal) — [V2EX, Mar 2025](https://v2ex.com/t/1119686)
- Local check (installed Windows 11 font files, `fvar` tables read directly): `NotoSansSC-VF.ttf` family "Noto Sans SC", weight axis 100–900; `NotoSerifSC-VF.ttf` family "Noto Serif SC", weight 200–900; `bahnschrift.ttf` weight 300–700 and width 75–100; `SegUIVar.ttf` weight 300–700 with optical size; DengXian, SimHei, KaiTi and FangSong are also present on this machine.
- W3C's Chinese layout group keeps a per-OS font table (the page gives a last-verified date of 3 Sep 2026): Windows 11 built-in Hei is Microsoft YaHei, built-in Song is SimSun/NSimSun, with DengXian, SimHei, KaiTi, FangSong optional; macOS system Hei is Heiti SC and Song is Songti SC; AOSP falls back to Noto Sans CJK SC and Noto Serif CJK SC; HarmonyOS uses HarmonyOS Sans SC; Linux depends on packages (Noto Sans CJK SC, WenQuanYi) — [W3C clreq system font mappings](https://w3c.github.io/clreq/others/system-font-mappings.html)
- That W3C table lists PingFang SC as "downloadable" on macOS and iOS and asks for Apple/WebKit confirmation — [W3C clreq system font mappings](https://w3c.github.io/clreq/others/system-font-mappings.html); this sits oddly with common practice, where design systems map macOS/iOS to PingFang SC — [Porsche Design System](https://designsystem.porsche.com/v4/must-know/typography/) — and WebKit's own notes that the Chinese fallback for the San Francisco system font is PingFang — [WebKit changeset 223589](https://trac.webkit.org/r223589)
- PingFang SC has six weights, Ultralight to Semibold, with nothing heavier (secondary source) — [besthub.dev](https://besthub.dev/articles/understanding-font-weight-behavior-and-fallback-mechanisms-for-pingfang-sc-on-ios-and-android-2063fe8e9658)

What happens when a weight is missing
- CSS picks the nearest available weight: above 500 it looks heavier first, then lighter; "The fallback weight algorithm is only used for rendering. The computed value of the property is still the specified value." — [MDN font-weight](https://developer.mozilla.org/en-US/docs/Web/CSS/font-weight)
- When a family has no bold face at all the browser may synthesize one; `font-synthesis-weight` controls this — [MDN font-synthesis-weight](https://developer.mozilla.org/docs/Web/CSS/font-synthesis-weight)
- WebKit decided not to synthesize bold when a bold system-font request falls back to a lighter Chinese face ("the Chinese fallback of San Francisco weight 600 is Ping Fang weight 500") — [WebKit changeset 223589, 2017](https://trac.webkit.org/r223589)

Font-stack practice
- Common production stacks put a Latin font first and then `'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei'` — [Element Plus typography](https://element-plus.org/en-US/component/typography)
- A careful stack scoped by `lang` lists "PingFang SC", "Noto Sans SC", "Noto Sans CJK SC", "Heiti SC", "DengXian", "Microsoft YaHei" for Simplified text — [Chen Hui Jing](https://chenhuijing.com/blog/font-face-fun-times/)
- Use `font-weight` values, never weight-specific family names such as PingFang-SC-Medium, or the fallback chain breaks — [besthub.dev](https://besthub.dev/articles/understanding-font-weight-behavior-and-fallback-mechanisms-for-pingfang-sc-on-ios-and-android-2063fe8e9658)
- Microsoft YaHei UI has altered glyph design and reduced line height and is meant for interface chrome, not running text — [Microsoft Support font info](https://support.microsoft.com/ja-jp/office/fonts/hlp-font-info-%E5%BE%AE%E8%BD%AF%E9%9B%85%E9%BB%91)

Line height, spacing, alignment (W3C Requirements for Chinese Text Layout, Group Note Draft of 4 Nov 2026)
- Characters are set solid by default (6.3.1); extra spacing is traditional for headings with few characters, captions and short poems (6.3.1.1); tightened spacing is a magazine-heading and advertising habit (6.3.1.3) — [clreq](https://www.w3.org/TR/clreq/)
- Titles and short items may be centered, start-aligned, end-aligned or evenly spaced (6.2.1.3); body text in books is normally justified (6.2.2.1) — [clreq](https://www.w3.org/TR/clreq/)
- Line-start prohibition: closing quotes and brackets, pause and stop marks, interpuncts and similar may not start a line; opening quotes and brackets may not end a line (6.1.1) — [clreq](https://www.w3.org/TR/clreq/)
- Two adjacent full-width punctuation marks should shrink from 2 em to 1.5 em (6.3.2.2); an opening bracket at line start and full-width punctuation at line end may be trimmed to half width (6.3.2.3) — [clreq](https://www.w3.org/TR/clreq/)
- Spacing between a Han character and a Western letter or digit is at most 1/4 em and is not added at line start or end (6.3.3); Western words must not be split across lines unless hyphenated (6.1.4); digits stay in one piece with their percent or currency sign (6.1.2.2) — [clreq](https://www.w3.org/TR/clreq/)
- Hei (sans) is the class "commonly used in headlines, signs"; Song is used for text and headings; Kai for textbooks, quotations and to set passages apart; FangSong for subtitles and isolated passages (3.1.1) — [clreq](https://www.w3.org/TR/clreq/)
- A Chinese-origin design system's line-height scale is 1.3 compact, 1.5 regular, 1.7 loose — [Element Plus typography](https://element-plus.org/en-US/component/typography)

Line-breaking controls, support as of late December 2026
- `text-wrap: balance`: Baseline Widely available since 13 Nov 2026 (Chrome 114, Firefox 121, Safari 17.5) — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/text-wrap-balance/)
- `text-wrap: pretty`: Limited availability. Chrome/Edge 117 (Sep 2023), Safari 26 (Sep 2025), Firefox not supported — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/text-wrap-pretty/)
- A third-party guide (March 2026) says both values were designed around alphabetic languages and can behave unexpectedly with CJK text — [zudo-css](https://zudo-css.pages.dev/pj/zcss/docs/typography/text-control/text-wrap-balance-pretty)
- `word-break: auto-phrase`: Limited availability. Chrome/Edge 119 only (Oct 2023); Firefox and Safari not supported — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/word-break-auto-phrase/). It needs `lang="ja"` and "Chrome supports this feature only for Japanese"; Chinese and Korean were "planned" — [Chrome for Developers](https://developer.chrome.com/blog/css-i18n-features)
- `line-break` (`auto`, `loose`, `normal`, `strict`, `anywhere`): Baseline Widely available since July 2020; `strict` is "the most stringent line break rule" — [MDN line-break, modified 11 Aug 2026](https://developer.mozilla.org/en-US/docs/Web/CSS/line-break)
- `text-spacing-trim` (CJK punctuation kerning at line edges and between adjacent marks): Chrome/Edge 123 (Mar 2024); Firefox and Safari not supported — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/text-spacing-trim/). MDN notes `trim-both`, `trim-all` and `auto` are not implemented anywhere — [MDN text-spacing-trim](https://developer.mozilla.org/en-US/docs/Web/CSS/text-spacing-trim)
- `text-autospace` (automatic gap between Han and Latin or digits): sources conflict. The web-features explorer lists Firefox 145 (Nov 2025) and Safari 27 (Sep 2026) with Chrome not supported — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/text-autospace/); MDN's page was reported in search as "Baseline 2025 Newly available" — [MDN text-autospace](https://developer.mozilla.org/en-US/docs/Web/CSS/text-autospace); Chrome's own post says it was behind a flag from Chrome 120 with a plan to enable it by default — [Chrome for Developers](https://developer.chrome.com/blog/css-i18n-features)
- `hanging-punctuation`: Safari only (explorer lists Safari 26.5, May 2026, as first full support); not in Chrome or Firefox — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/hanging-punctuation/)

### Inferences
- With the current stack, Han characters in the title resolve to Microsoft YaHei, whose heaviest face is Bold (700). Asking for 900 gives 700 for Chinese but Segoe UI Black for any Latin letters or digits in the same caption, so mixed captions look uneven. Either ask for 700 everywhere, or put `"Noto Sans SC"` first for the title so both scripts get one design at a real 800–900.
- Suggested title stack: `"Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif`, with `font-synthesis-weight: none` so nothing is fake-bolded. Keep the existing stack for small text: the 96-DPI blur report concerns Noto at small sizes, and YaHei is the screen-tuned face.
- Do not rely on SimHei, KaiTi, FangSong or DengXian. They happen to be installed on this laptop but are optional Windows features.
- For large Chinese display text: line-height about 1.25–1.35 (the page uses 1.22, which is tight for full-height Han glyphs), no negative tracking on Han, optional +0.02 to +0.06em tracking for titles of eight characters or fewer. Latin display words can keep negative tracking.
- Safe additions for the title in Chrome: `line-break: strict` (keeps punctuation off line starts) and `text-spacing-trim: trim-start` (ignored where unsupported). Keep `text-wrap: balance`; it evens line lengths but is not phrase-aware for Chinese, so a line can still split a word.
- Mixed script: leave spacing between Chinese and Latin to the browser (`text-autospace` where it exists) and do not insert literal spaces; keep hashtags and numbers unbroken where they fit (`white-space: nowrap` on a hashtag span); use `font-variant-numeric: tabular-nums` only for the clock, as now.

### Gaps
- Which weights the stock Android Noto Sans CJK SC exposes (static Regular only versus variable) could not be confirmed; an AOSP flag for the variable font exists but its shipped state is unclear — [AOSP flag declaration](https://android.googlesource.com/platform/build/release/+/56fc39a0c7dbeea6cd8796261aa2fc088080df76/flag_declarations/RELEASE_PACKAGE_VARIABLE_NOTO_SANS_CJK.textproto)
- No evidence that `word-break: auto-phrase` ever shipped for Chinese. Unverified idea worth a ten-minute test: segment the title with the built-in `Intl.Segmenter("zh", {granularity: "word"})`, join the words with `<wbr>`, and set `word-break: keep-all`, which should give phrase-aware wrapping with no dependency.
- clreq gives no recommended characters-per-line or heading line-height number. The 1.25–1.35 figure above is a judgment based on the Element Plus scale.
- Not verified this session: whether `lang="zh-Hans"` instead of `lang="zh"` changes Chrome's fallback choice on this machine; whether Chrome limits `text-wrap: balance` to a maximum number of lines; whether the 96-DPI Noto blur issue is still open.
- Whether Noto Sans SC is present on every updated Windows 11 machine, and in which weights, is not documented by Microsoft; the font list page predates the change.

## 3. If a distinctive display face were wanted, what are the realistic options and costs?

### Takeaway
Nothing needs downloading for this demo. Windows 11 already carries a distinctive condensed variable Latin face (Bahnschrift) and, on this laptop, heavy variable Chinese in both sans and serif. A shipped Chinese web font is megabytes or hundreds of slice files and needs a slicing tool, which is out of proportion for a local page.

### Cited Findings
- Bahnschrift is Microsoft's digitization of DIN 1451, released "as a variable font for Windows in 2017", with weight and width axes (five weight instances, three widths), Latin, Greek and Cyrillic only, shipped in Windows 10 and 11, copyright Microsoft — [Microsoft Learn, Bahnschrift (page dated 30 Mar 2022)](https://learn.microsoft.com/typography/font-list/bahnschrift)
- Its weight axis is duplexed: letter widths are identical from Light to Bold, useful where line lengths must not shift — [Microsoft Learn, Bahnschrift](https://learn.microsoft.com/typography/font-list/bahnschrift)
- Other base-install Windows 11 faces with character: Segoe UI Black, Impact, Arial Black, Georgia, Sitka (variable, optical sizes), Cascadia Mono — [Microsoft Learn, Windows 11 font list](https://learn.microsoft.com/typography/fonts/windows_11_font_list)
- "A complete Chinese font can easily be several megabytes, or even tens of megabytes"; the usual answer is to split it into many small files selected by `unicode-range`, the approach Google Fonts uses — [Chinese Web Font Project, design notes](https://chinese-font.netlify.app/en/post/cn_font_split_design); [Chinese Web Font Project, performance](https://chinese-font.netlify.app/en/post/performance_chars)
- cn-font-split is the project's open-source splitter (otf, ttf, woff2 in; many chunks out). font-slice is a separate tool that follows the Google Fonts slicing scheme — [cn-font-split on docs.rs](https://docs.rs/cn-font-split/7.4.0/cn_font_split); [font-slice](https://github.com/voderl/font-slice)
- Scale of a self-hosted Noto Sans SC: the npm `noto-sans-sc` package is about 14.8 MB; the Fontsource package lists roughly 1,956 files across weights and subsets — [npm noto-sans-sc](https://www.npmjs.com/package/noto-sans-sc); [cdnjs listing](https://cdnjs.com/libraries/fontsource-noto-sans-sc); [Fontsource](https://fontsource.org/fonts/noto-sans-sc/about)
- Noto Sans CJK SC holds 65,535 glyphs covering 44,806 characters, which is why a single file is large — [Fontsource](https://fontsource.org/fonts/noto-sans-sc/about)
- A variable font holds all weights in one file that is smaller than the set of static files — [Google Fonts, Use Noto](https://fonts.google.com/noto/use). A community build of variable Noto CJK is 38.9 MB for all weights and regions — [Noto-CJK-VF-Magisk](https://www.github.com/WordlessEcho/Noto-CJK-VF-Magisk)

### Inferences
- Option A, no download (recommended): English labels in `Bahnschrift` with `font-stretch: 75%` and weight 600–700; Chinese title in `"Noto Sans SC"` at 800–900, or `"Noto Serif SC"` for an editorial look. Works offline by definition. Cost: it is Windows-specific, so the stack needs fallbacks, and on a machine without them the card degrades to today's look.
- Option B, one Latin-only variable web font for labels: one extra static file served by the existing FastAPI static mount, works offline, needs a licence file alongside. It is a new asset and a new decision for little gain over Bahnschrift.
- Option C, subset Chinese web font: either subset to exactly the characters in the catalog (breaks when the catalog changes, needs a build step) or ship hundreds of slices (megabytes, needs a slicing tool). Both violate the no-build-step constraint. Not recommended.

### Gaps
- Not measured or verified this session: the size of a Latin-only variable woff2 (for example Inter or a condensed grotesque), per-slice sizes for sliced Noto Sans SC, and the exact licences. Noto CJK and most open display fonts are commonly described as SIL OFL 1.1; confirm from the font's own repository before shipping any file.
- Not tested: that Chrome applies `font-stretch: 75%` to the system-installed Bahnschrift, and which family `system-ui` resolves to in Chrome on this machine (Segoe UI, which has Black, or Segoe UI Variable, which stops at 700).
- No per-platform list of condensed fallbacks for macOS, iOS and Android was verified.

## 4. Outlined text: is a stroke with paint-order a good way to keep text readable over color, and what do designers prefer?

### Takeaway
The technique is sound and well supported, but it solves a problem this card does not have: white text on a flat `oklch(0.43 …)` field already has about 6.8:1 contrast with no outline. Usability guidance and product practice favor controlling the background (scrim, solid or translucent box) over decorating the letters.

### Cited Findings
- `paint-order` sets the z-order of stroke and fill; Baseline Widely available since 22 Sep 2026 (Chrome 123 from March 2024, Firefox and Safari much earlier) — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/paint-order/)
- `-webkit-text-stroke` and `-webkit-text-fill-color` have been in every engine since 2016–2017 — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/text-stroke-fill/)
- By default the stroke is painted over the fill and eats into the letterforms; `paint-order: stroke fill` puts it behind and avoids "ruining letterform readability". For HTML text only the order of stroke and fill can be set — [LogRocket](https://blog.logrocket.com/create-beautiful-stroked-text-css); [MDN paint-order](https://developer.mozilla.org/docs/Web/CSS/paint-order)
- Use `@supports` so an outline-only style never leaves invisible text — [O'Reilly](https://oreilly.com/content/elegant-outlines-with-svg-paint-order)
- Text with a clipped background (gradient text) cannot be stroked this way, because the clipped background is not a fill for `paint-order` — [TRMNL framework docs](https://trmnl.com/framework/docs/2.3/text_stroke.md)
- NN/g's guidance for text over imagery: meet 4.5:1 (3:1 for large text, meaning 18 pt or 14 pt bold); darken the background or add "a semi-transparent black gradient"; a 30% black box was too weak in their example and 50% passed; a "floor fade" or a semi-transparent colored panel behind text at the lower edge works; shadows and outlines are listed as options, alone or combined; always test the worst-case background — [Nielsen Norman Group, 18 Oct 2015, reviewed 13 Jan 2026](https://www.nngroup.com/articles/text-over-images/)
- Instagram's own readability device is a solid or translucent box behind the text — [Social Media Examiner](https://www.socialmediaexaminer.com/how-to-use-instagram-type-mode-in-instagram-stories/)

### Inferences
- Local check: white on `oklch(0.43 0.15 h)` has a worst-case WCAG contrast of about 6.8:1 across all hues, so the outline is decoration, not a legibility fix.
- `-webkit-text-stroke` is centered on the glyph edge, so `.16em` adds about `.08em` outside each stroke of each character. On dense Han characters at heavy weight this fattens the shapes and closes the small gaps between strokes, which is likely a large part of the "placeholder" feel. If an outline is kept for style, something near `.04–.06em` is safer.
- Preference order for this card: (1) no effect, rely on a background within the contrast budget in section 6; (2) a solid highlight box per line (`box-decoration-break: clone`) when the background is bright or busy; (3) the existing bottom scrim for the small white meta text; (4) a soft, low-opacity shadow; (5) outline last.

### Gaps
- No designer survey or study ranks outline against box, scrim and shadow; the ordering above is inferred from NN/g and product practice.
- Not verified this session: current support for unprefixed `box-decoration-break: clone` in Chrome. Include the `-webkit-` prefixed form alongside it.

## 5. Backgrounds made only with CSS: what stays rich, and what reads as current or as cliché in 2026?

### Takeaway
OKLCH is the right tool, but a fixed chroma of 0.15 is outside sRGB for roughly a third of the hue wheel at this lightness, so greens, teals and blues get clipped and look duller than the purples. A two-stop same-hue-family gradient interpolated in OKLCH plus very light grain reads as current; purple-to-blue gradients, glass panels, glowing blobs and emoji used as icons are the patterns most often called out as machine-made.

### Cited Findings
- OKLCH lightness is perceptual ("consistent lightness for our eyes, unlike L in hsl()"); chroma stays "always below 0.37" and "each hue has a different maximum chroma"; out-of-gamut values are shown as the nearest supported color, and Chrome and Safari clip instead of reducing chroma, which can shift the result — [Evil Martians, "OKLCH in CSS" (page dated 17 Sep 2025)](https://evilmartians.com/chronicles/oklch-in-css-why-quit-rgb-hsl)
- A palette can be made by holding L and C and rotating hue; `oklch()` works in all current browsers — [Evil Martians](https://evilmartians.com/chronicles/oklch-in-css-why-quit-rgb-hsl)
- Gradient interpolation in a chosen color space (`linear-gradient(in oklch, …)`) has been Baseline Newly available since 11 Jun 2024 (Chrome 111 from March 2023) — [web-features explorer](https://web-platform-dx.github.io/web-features-explorer/features/gradient-interpolation); [MDN color-interpolation-method](https://developer.mozilla.org/docs/Web/CSS/color-interpolation-method)
- sRGB channel blending is what produces a grayish middle in gradients; OKLCH interpolation travels round the hue wheel instead — [DEV, "CSS gradients: why your color transitions look muddy"](https://dev.to/alphashark/css-gradients-why-your-color-transitions-look-muddy-and-how-to-fix-them-2k7j)
- Grain recipe: an SVG `<feTurbulence type='fractalNoise' baseFrequency='0.65' numOctaves='3' stitchTiles='stitch'/>` filter on a rect, used as a CSS background layer under a gradient, optionally with `mix-blend-mode`; subtle noise also hides banding in long gradients; readers warn that the heavy `filter: contrast() brightness()` version is costly — [CSS-Tricks, Jimmy Chion, 13 Sep 2021](https://css-tricks.com/grainy-gradients/)
- Several grain tutorials surfaced by search (not opened individually, so attribution between them is loose) say the SVG can be inlined as a data URI so there is no extra file or request, that `#` must be escaped as `%23`, and that more octaves cost more to compute — [freeCodeCamp](https://www.freecodecamp.org/news/grainy-css-backgrounds-using-svg-filters/); [Frontend Masters blog](https://frontendmasters.com/blog/grainy-gradients/)
- Informal consensus across 2026 practitioner posts on "AI slop" tells: purple-to-blue gradients first, then glassmorphism, emoji as icons, 3D or glowing blobs, and centered hero-plus-three-cards layouts; the advice is to change the typeface first and make any gradient carry meaning — [supercharge.design](https://supercharge.design/blog/60-signs-of-ai-slop-in-ui-design); [Kosta Canatselis](https://world.hey.com/kostac/spot-the-slop-a-ui-designer-s-guide-to-fixing-ai-defaults-4c448c9c); [noqta.tn](https://noqta.tn/en/blog/ai-design-slop-overused-ui-patterns-fix-2026); [DEV, "AI purple problem"](https://dev.to/jaainil/ai-purple-problem-make-your-ui-unmistakable-3ono)
- 2026 graphic-design trend reporting: "human-driven craft is coming sharply back into focus as the antidote to AI's hyper-slick visual language"; "sameness is out, personality is in" — [Creative Bloq, Tom May, 23 Dec 2025](https://www.creativebloq.com/design/graphic-design/texture-warmth-and-tactile-rebellion-the-big-graphic-design-trends-for-2026)
- Grain, blur and haze are listed as returning ("grainy gradients, speckled edges"); oversized heavy type leading the layout is listed as a trend — [Screaming Frog](https://www.screamingfrog.co.uk/blog/design-trends-shaping-2026/); [DesignRush](https://www.designrush.com/trends/state-of-design)
- On mesh gradients the sources disagree: one lists "gradient mesh v2" as live for SaaS heroes while calling floating gradient orbs "a 2023 fad. They're done." — [Lovart](https://www.lovart.ai/blog/design-trends-2026)

### Inferences
- Local calculation (OKLab to sRGB, this session). Maximum chroma that stays inside sRGB, at L 0.45 / 0.55 / 0.65:

  | Hue | 0° | 30° | 60° | 90° | 120° | 150° | 180° | 210° | 240° | 270° | 300° | 330° |
  | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
  | L 0.45 | .18 | .18 | .11 | .09 | .11 | .12 | .08 | .08 | .10 | .30 | .24 | .21 |
  | L 0.55 | .22 | .22 | .13 | .11 | .13 | .15 | .10 | .10 | .13 | .25 | .29 | .25 |
  | L 0.65 | .26 | .24 | .15 | .13 | .15 | .18 | .12 | .11 | .15 | .19 | .22 | .30 |

- Consequence: today's `oklch(0.43 0.15 h)` and the drift color `oklch(0.51 0.17 h)` are out of sRGB for hues from about 40° to 250°. Sports (148°), arts (170°), travel (200°), daily-life (220°) and local-news (240°) are being clipped, while the purple and pink topics display at full strength. That uneven saturation is one reason the set does not look like a designed palette.
- Fix with little code: store a chroma per topic next to its hue (about 85–90% of the table value), for example teal and cyan near .08–.09, green .11, blue .10–.12, red, magenta and purple .15–.18.
- Yellow, orange and lime (55°–125°) only look clean at high lightness (roughly L 0.75–0.88), which needs dark text. The code skips them for a good reason at L 0.43; a "bright card with dark ink" recipe would bring that third of the wheel back.
- What to use: a two-stop gradient within one hue family (shift hue by 15°–25° and lightness by about 0.12) interpolated `in oklch`; one large soft radial highlight at most; grain as a small tiled data-URI background at very low alpha, with no live `filter` and no blend mode on a full-screen layer. A single oversized cropped word is a stronger texture than seven rows of repeated words.
- What to avoid: purple-to-blue or multi-hue rainbow gradients, glass blur panels, glowing orbs, gradient-filled text, neon glow on black, and emoji as the motif. Emoji also render differently on every platform.
- Grain is the current answer to flatness and for that reason is itself at risk of overuse; keep it barely visible.

### Gaps
- No measured cost for a tiled SVG-noise background in a scroll-snap feed; the CSS-Tricks performance warning is a reader comment. Test on the laptop.
- Whether the laptop panel is sRGB or wide-gamut is unknown; on a P3 panel the clipping is milder.
- The "AI slop" lists are informal blog consensus, not measured data. Two candidate primary sources could not be opened (one returned HTTP 410).
- No source addressed geometric CSS patterns (stripes, dots, conic shapes) or large-type texture specifically.

## 6. How should about 36 topics get distinguishable, harmonious colors, and how is white text kept accessible over all of them?

### Takeaway
Thirty-six categories cannot be told apart by hue alone; research and practitioner guidance put the reliable limit at roughly six to twelve. Treat color as a family signal with a second channel (lightness tier or motif) and always show the topic name. For white text, keep the background at OKLCH L of about 0.53 or lower for 4.5:1, or put the text on its own box.

### Cited Findings
- Existing heuristics for categorical color range from 5 to 12 categories; a 2025 study finds performance drops past about six, tied to subitizing, and that reasoning over more than eight color-coded categories is hard — [arXiv 2508.17460, Aug 2025](https://arxiv.org/abs/2508.17460)
- Both the number of categories and the discriminability of the colors affect how well people compare categories, tested up to ten — [Tseng et al., arXiv 2303.15583, Mar 2023](https://arxiv.org/abs/2303.15583)
- Practitioner limits: seven as "a good maximum"; ten or fewer — [European Commission data visualisation guide](https://data.europa.eu/apps/data-visualisation-guide/colour-for-categories); [Atlassian](https://www.atlassian.com/it/data/charts/how-to-choose-colors-data-visualization)
- Uniform lightness with varied hue is what categorical palettes want, and OKLCH makes that direct — [DEV, "Why your generated color palettes look muddy"](https://dev.to/irrationalapps/why-your-generated-color-palettes-look-muddy-and-what-oklch-does-about-it-410c)
- OKLCH lightness alone does not guarantee contrast: "Developers should use APCA to detect contrast. Just OKLCH is not enough"; as a rule of thumb "All backgrounds with L≥87% have good contrast with black text" — [Evil Martians](https://evilmartians.com/chronicles/oklch-in-css-why-quit-rgb-hsl)
- Evil Martians' Harmony palette is built so each lightness step has a known contrast with text — [Harmony](https://github.com/evilmartians/harmony)
- WCAG thresholds as summarized by NN/g: 4.5:1 for text, 3:1 for large text (18 pt, or 14 pt bold) — [Nielsen Norman Group](https://www.nngroup.com/articles/text-over-images/)

### Inferences
- Local calculation (WCAG 2 contrast of pure white text against `oklch(L C h)`, worst hue, sRGB-clipped):

  | Background L | 0.40 | 0.43 (today) | 0.45 | 0.50 | 0.55 | 0.60 | 0.65 |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | C = 0.10 | 8.4 | 7.4 | 6.8 | 5.6 | 4.6 | 3.8 | 3.1 |
  | C = 0.15 | 7.7 | 6.8 | 6.2 | 5.1 | 4.2 | 3.5 | 2.9 |

  At C 0.15 white text holds 4.5:1 up to about L 0.53 and 3:1 (large bold text only) up to about L 0.64. Black text needs L of about 0.58 or more for 4.5:1 and 0.69 or more for 7:1.
- So the poster can be brighter than today (L 0.48–0.52) and still pass 4.5:1 for the white title. The small meta text keeps its bottom scrim regardless.
- Of the 20 hand-assigned hues, 12 sit between 262° and 5° (film-tv 262, celebrity 275, gaming 290, fashion 298, music 305, portraits 315, anime 325, beauty 335, short-drama 340, dance 350, relationships 355, comedy 5). Several neighbors differ by only 5°–10° at identical lightness and chroma, which is not a visible difference. The feed therefore reads as "mostly purple and pink".
- Suggested system: 9–12 anchor hues spread round the whole wheel (including the warm range), each topic assigned to an anchor by meaning; then two or three tonal recipes so that same-anchor topics differ in lightness, not only in hue. For example "deep" (L 0.40), "mid" (L 0.50) and "bright with dark ink" (L 0.78–0.86, for yellow, orange, lime). Chroma per anchor from the gamut table in section 5.
- Color then says "this family"; the topic word on the card says which topic. That is the redundant encoding the research asks for, and it is already how the card works.
- Hashed fallback hues for unmapped topics should use the same anchors (hash to an anchor index and a recipe index) instead of an arbitrary angle.

### Gaps
- No source prescribes a palette for 30-plus categories; the anchor-and-recipe scheme is a design judgment.
- APCA values were not computed; the figures above are WCAG 2 ratios only.

## 7. Icons: which sets, how to inline them, and what video apps do

### Takeaway
Lucide, Tabler, Phosphor, Heroicons and Material Symbols are all safe to copy as individual inline SVGs; Remix Icon moved to a custom licence in January 2026 and is best avoided. The page's hand-written icons already follow the Lucide/Tabler grammar (24-unit grid, 2-unit round strokes), so the gain is consistency and a proper filled state, not a new dependency.

### Cited Findings
- Lucide: ISC licence ("Copyright (c) 2026 Lucide Icons and Contributors"); icons derived from Feather stay MIT (Cole Bemis); both require keeping the copyright and permission notice — [Lucide LICENSE](https://raw.githubusercontent.com/lucide-icons/lucide/main/LICENSE)
- Lucide drawing rules: 24×24 canvas, at least 1 px padding, 2 px strokes, round joins and caps, 2 px gaps between elements, optical centering — [Lucide icon design guide](https://lucide.dev/guide/design/icon-design-guide)
- Tabler: MIT; 7,027 icons (5,654 outline, 1,373 filled); "designed on a 24x24 grid with a 2px stroke"; "Paste the content of the icon file directly into your HTML to render it inline"; inline icons inherit `currentColor` — [Tabler Icons repository](https://github.com/tabler/tabler-icons)
- Heroicons: MIT; 24 px outline, 24 px solid, 20 px solid, 16 px solid; "copy the source for the icon you need from heroicons.com and inline it directly into your HTML" — [Heroicons repository](https://github.com/tailwindlabs/heroicons)
- Phosphor: MIT; raw SVGs grouped by weight; six weights (thin, light, regular, bold, fill, duotone), each drawn separately — [Phosphor core repository](https://github.com/phosphor-icons/core); [allsvgicons comparison](https://allsvgicons.com/compare/phosphor-vs-lucide/)
- Material Symbols: Apache 2.0; variable axes include FILL 0–1, weight 100–700 and optical size 20–48; "To convey a state transition, use the fill axis"; available as a font (a download or network dependency) or as individual SVGs — [Google Fonts developer docs](https://developers.google.com/fonts/docs/material_symbols)
- Remix Icon: "Remix Icon License v1.0", January 2026, replaces Apache 2.0. It allows use and modification in products but forbids redistribution as an icon pack and use in competing icon sets or as a logo; Fedora declined to treat it as a free licence — [Remix Icon License](https://raw.githubusercontent.com/Remix-Design/RemixIcon/master/License); [Red Hat Bugzilla 2390280](https://bugzilla.redhat.com/show_bug.cgi?id=2390280)
- Video-app conventions: actions are stacked on the right edge inside the thumb zone so they can be used between swipes — [CareerFoundry](https://careerfoundry.com/en/blog/ui-design/tiktok-ui/); the right-side stack disadvantages left-handed use — [Pratt IXD critique, Jan 2022](https://ixd.prattsi.org/2022/01/design-critique-tiktok-ios-app-2/)
- YouTube Shorts moved from thumbs to a heart to match Reels and TikTok, and YouTube says it is "reducing right-hand icons, and eliminating redundant actions" so the video takes center stage — [Social Media Today](https://www.socialmediatoday.com/news/youtube-updated-like-and-dislike-buttons-in-shorts/823836/); [YouTube Official Blog](https://blog.youtube/inside-youtube/design-principles-use-put-creators-center-stage/)
- A community TikTok-clone stylesheet uses 24 px icons with 12 px labels beneath (a sample, not an official spec) — [MacroBench dataset](https://huggingface.co/datasets/hyunjun1121/MacroBench/blob/main/TikTok/styles.css)

### Inferences
- Keep three actions and keep the text labels: "Not for me" and "Why" are not universal video-app glyphs, so the label carries the meaning.
- Pick one set and take all icons from it (heart, a dismiss glyph, info, play, chevrons) so stroke weight and optical size match. Lucide or Tabler match the existing CSS (`stroke-width: 2`, round caps) with no style change. Tabler and Phosphor also offer true filled variants if a solid, TikTok-like rail is wanted.
- Zero-dependency inlining: paste each `<svg viewBox="0 0 24 24">` into the `<template>` as now, or define the icons once as `<symbol>` elements in a hidden `<svg>` and reference them with `<use href="#id">`. Both work offline with no request. Keep `aria-hidden="true"` on the SVG and let the button text or `aria-label` name the action.
- Licence housekeeping: add a short comment or a notices file with the set's copyright and permission text (ISC or MIT for Lucide/Tabler/Heroicons/Phosphor, Apache 2.0 notice for Material Symbols).
- State: fill the heart on like (already done). Outline for idle and fill for active matches Material's stated use of the fill axis.

### Gaps
- No official TikTok, Instagram or YouTube specification for icon fill, size, shadow or count placement was found. From general knowledge (unverified this session): TikTok and Reels use solid white glyphs with a soft drop shadow and a count beneath, without a dark circular chip.
- Icon counts for Phosphor and Heroicons were not confirmed from primary sources.

## 8. Is it more honest and attractive to lean into a typographic poster than to imitate video?

### Takeaway
Yes. The dataset has captions and no footage, platforms themselves treat text as a first-class post format, and the current design mood rewards type-led work with texture over slick generated imagery. The risk runs the other way: a default-looking typographic card reads as a template, so the poster has to be visibly deliberate.

### Cited Findings
- Dieter Rams: good design "is honest: It does not make a product appear more innovative, powerful or valuable than it really is"; it "makes a product understandable"; it "is as little design as possible" — [Wikipedia, Dieter Rams](https://en.wikipedia.org/wiki/Dieter_Rams)
- A styled stand-in can be mistaken for real content; plain placeholders are better when the space really is empty, and styled fallbacks suit user-facing places such as indexes and share cards — [fallback.pics blog](https://fallback-pics.pages.dev/blog/freeplaceholder-alternative/)
- A fallback-image pattern exists mainly to keep spacing and alignment consistent when some items lack images, and is marked decorative so screen readers skip it — [Penn Libraries design system](https://designsystem.library.upenn.edu/patterns/fallback-image/)
- "Default typography creates distrust because it signals template use, low budget, or unedited AI output" (a self-publishing blog, marketing-grade source) — [KDPBuilder](https://kdpbuilder.com/blog/book-cover-typography-genre-fonts-that-sell)
- Platforms present text as content in its own right: TikTok's text posts are "a new format for creating text-based content"; Instagram's Type mode removed the need for a photo or video — [TikTok Newsroom](https://newsroom.tiktok.com/en-us/text-posts); [Fortune](https://fortune.com/2018/02/01/instagram-stories-type-mode/)
- 2026 trend reporting favors work that "feels made rather than generated" and heavy type that leads the layout — [Creative Bloq, 23 Dec 2025](https://www.creativebloq.com/design/graphic-design/texture-warmth-and-tactile-rebellion-the-big-graphic-design-trends-for-2026); [DesignRush](https://www.designrush.com/trends/state-of-design)

### Inferences
- Faked thumbnails (stock photos, generated frames, blurred color blobs posing as video) would misrepresent the data and invite the question "where is the video?". A poster built from the real caption, topic, duration and creator ID shows exactly what the recommender ranks, which is the point of the demo.
- The page still borrows video furniture: a play glyph, a progress bar and a clock. These are honest only as a simulated watch; one line in the "Why this video" sheet saying the dataset has captions but no footage would make that explicit.
- "Deliberate" in practice means: a chosen typeface and weight for each script, a real palette system, one background idea executed consistently, and no outline, emoji or stacked effects.

### Gaps
- No authoritative design writing addresses "feed of media items whose media is missing" directly; the argument above is assembled from general principles and adjacent patterns.
- The Vitsoe page with Rams's original wording returned HTTP 503; the quotes are from Wikipedia's copy.

## 9. Objective: two or three concrete visual directions (each well under 150 lines of CSS, no assets, no font download)

### Takeaway
Three workable directions: (1) "Ink poster", an editorial, start-aligned heavy-sans card on a same-hue gradient with faint grain, the smallest change and the recommended one; (2) "Highlight strips", story-style boxed lines on a brighter flat field, which frees the palette; (3) "Split cover", a color block over a solid footer panel with a Song-serif caption, the most distinctive. All share one foundation: fix the font stack and weight, drop the outline, give each topic a hue and a chroma, and take icons from one set.

### Cited Findings
- Real heavy Chinese is available locally through Noto Sans SC and Noto Serif SC, which Windows has shipped since March 2025; YaHei stops at Bold — [Windows Insider Blog, 13 Mar 2025](https://blogs.windows.com/windows-insider/2025/03/13/releasing-windows-11-build-22631-5116-to-the-release-preview-channel); [Microsoft Learn font list](https://learn.microsoft.com/typography/fonts/windows_11_font_list)
- Bahnschrift is a built-in variable DIN face with a width axis, suitable for condensed English labels — [Microsoft Learn, Bahnschrift](https://learn.microsoft.com/typography/font-list/bahnschrift)
- Solid highlight boxes are the story-format convention and the most robust contrast device — [Social Media Examiner](https://www.socialmediaexaminer.com/how-to-use-instagram-type-mode-in-instagram-stories/); [Nielsen Norman Group](https://www.nngroup.com/articles/text-over-images/)
- `linear-gradient(in oklch …)`, `text-wrap: balance`, `line-break`, `paint-order` and `oklch()` are all Baseline; `text-spacing-trim` is Chrome-only and degrades silently — [gradient interpolation](https://web-platform-dx.github.io/web-features-explorer/features/gradient-interpolation); [text-wrap balance](https://web-platform-dx.github.io/web-features-explorer/features/text-wrap-balance/); [text-spacing-trim](https://web-platform-dx.github.io/web-features-explorer/features/text-spacing-trim/)
- Grain from an inline SVG `feTurbulence` data URI needs no file — [CSS-Tricks](https://css-tricks.com/grainy-gradients/)
- Chinese titles may be centered or start-aligned, are set solid, and Hei is the headline class while Song also serves headings — [clreq](https://www.w3.org/TR/clreq/)

### Inferences
All CSS below is an untested sketch written against the current class names. Values need tuning by eye in Chrome on the laptop.

Shared foundation (about 20 lines; applies to every direction)

```css
:root {
  --zh-sans: "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
  --zh-serif: "Noto Serif SC", "Songti SC", "Noto Sans SC", "Microsoft YaHei", serif;
  --label: Bahnschrift, "Segoe UI", system-ui, sans-serif;
  --grain: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='200'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.8' numOctaves='2' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .16 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
.title {
  font-family: var(--zh-sans);       /* one design for Han, Latin and digits */
  font-weight: 900;                  /* real Black in Noto Sans SC; falls to YaHei Bold elsewhere */
  font-synthesis-weight: none;       /* never fake-bold */
  line-height: 1.3;
  -webkit-text-stroke: 0;            /* drop the outline */
  text-wrap: balance;
  line-break: strict;
  text-spacing-trim: trim-start;     /* Chrome 123+; ignored elsewhere */
}
```

- JS touch points (small): make the `HUES` map hold a hue and a chroma per topic and set `--c` beside `--hue`; optionally wrap the title text in one `<span>` (needed only for direction 2).
- Palette rule for all directions: per-topic chroma from the gamut table in section 5; white title on backgrounds of L 0.53 or lower; dark ink on backgrounds of L 0.70 or higher.
- Icons for all directions: take heart, dismiss, info, play and chevrons from one set (Lucide or Tabler), inline, with the licence notice; keep labels.

Direction 1: Ink poster (recommended; closest to today, about 35 more lines)
- Idea: an editorial poster. Start-aligned heavy caption sitting low on the card, one oversized cropped English topic word as texture, a same-family gradient and faint grain. No outline, no boxes.
- Type: caption in Noto Sans SC 900, start-aligned, line-height 1.3; topic word in condensed Bahnschrift uppercase.
- Background and color: two stops in one hue family, interpolated in OKLCH, with one soft highlight in the top corner; grain as a background layer.
- Why: nearest to Spotify-style lyric and Wrapped cards and to Xiaohongshu "大字报" covers; fixes the three things that read as placeholder (outline, weight mismatch, busy texture) without new elements.

```css
.poster {
  background:
    var(--grain),
    radial-gradient(120% 70% at 0% 0%, oklch(0.56 var(--c) calc(var(--hue) + 18)), transparent 60%),
    linear-gradient(165deg in oklch, oklch(0.48 var(--c) var(--hue)), oklch(0.34 calc(var(--c) * .8) calc(var(--hue) - 14)));
}
.drift { inset: 5cqh 0 auto; display: block; font: 700 24cqh/.9 var(--label); font-stretch: 75%;
         text-transform: uppercase; letter-spacing: -.01em; color: oklch(1 0 0 / .10); }
.drift span:nth-child(n+2) { display: none; }         /* one cropped word, not seven rows */
.title { justify-self: start; align-self: end; width: auto; text-align: start;
         margin: 0 88px 36cqh var(--gutter); }
```

- Risks: the title now shares the lower half with the meta block, so the bottom margin needs checking on short viewports; long captions need the existing three size steps re-tuned for start alignment.

Direction 2: Highlight strips (story idiom, about 30 more lines)
- Idea: a flat, brighter color field with the caption set on solid strips, one per line, as in Instagram and TikTok text posts.
- Type: caption 800–900, start-aligned or centered, line-height about 1.6 so strips do not touch; ink color is a very dark tint of the topic hue on a near-white strip (or the reverse).
- Background and color: flat `oklch(0.62–0.80 c hue)`. Because contrast comes from the strip, yellow, orange and lime topics become usable and neighboring topics can differ in lightness.
- Why: the most recognizable "text is the content" look, and the most robust for accessibility.

```css
.poster { background: var(--grain), oklch(var(--l, 0.64) var(--c) var(--hue)); }
.drift { display: none; }
.title { width: 84cqw; text-align: start; line-height: 1.62; font-weight: 800; }
.title span {                                   /* title text wrapped in one inline span */
  background: oklch(0.985 0.01 var(--hue)); color: oklch(0.22 0.06 var(--hue));
  padding: .1em .32em; border-radius: .1em;
  -webkit-box-decoration-break: clone; box-decoration-break: clone;
}
```

- Risks: needs the one-line span wrap in `app.js`; the existing bottom scrim must stay so the white meta text passes over bright fields; boxed text can look heavy on captions near the 34-character limit, so drop one size step.

Direction 3: Split cover (magazine look, about 40 more lines)
- Idea: a magazine cover. The top two thirds are a color block with one large geometric shape; the bottom third is a solid near-black panel that carries the meta text, replacing the gradient scrim with an honest edge. The caption is set in Song serif.
- Type: caption in Noto Serif SC 800, start-aligned near the top; English labels in condensed Bahnschrift.
- Background and color: block at L of about 0.50; one disc or band in a lighter neighbor hue; footer panel `oklch(0.19 0.03 hue)`.
- Why: the most distinctive of the three and the furthest from "generated gradient card"; Song type for headings is a long-standing Chinese print convention.

```css
.poster {
  background:
    linear-gradient(oklch(0.19 0.03 var(--hue)) 0 0) bottom / 100% 36% no-repeat,
    var(--grain), oklch(0.50 var(--c) var(--hue));
}
.poster::after { display: none; }                /* the panel replaces the scrim */
.poster::before { content: ""; position: absolute; right: -22cqw; top: -20cqw; width: 78cqw;
                  aspect-ratio: 1; border-radius: 50%; background: oklch(0.55 var(--c) calc(var(--hue) + 24)); }
.drift { display: none; }
.title { font-family: var(--zh-serif); font-weight: 800; line-height: 1.34; text-align: start;
         justify-self: start; align-self: start; width: 80cqw; margin: 14cqh var(--gutter) 0; }
```

- Risks: depends most on Noto Serif SC being present; the stack falls back to heavy sans, not to SimSun, which has one weight. White text over the L 0.55 disc is about 4.2–4.6:1, fine for large bold text only, so keep small text off the disc. The 36% panel height must match the meta block on short viewports.

Recommendation: do the shared foundation first, since it fixes the weight mismatch, the outline and the clipped palette on its own. Then adopt direction 1. Keep direction 2's strip as the treatment for bright (yellow, orange, lime) topics if the palette is widened.

### Gaps
- None of the three sketches was rendered. In particular the grain alpha, the `font-stretch` on system Bahnschrift, `box-decoration-break` and the title margins need a visual check.
- Motion (the drift animation) and layout conventions belong to other researchers; the sketches only reduce the drift to one static-capable row and do not decide whether it should move.
- The fallbacks on a machine without Noto Sans SC or Bahnschrift were reasoned from the font-matching rules, not tested.
