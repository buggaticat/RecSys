# Interest onboarding, in-feed preference controls and "why am I seeing this" explanations: what a small demo page should adopt

Notes written 24 December 2026. Each finding is marked **[opened]** when I read the page itself, or **[snippet]** when the fact comes from a search-result summary of that page and I did not open it. Treat [snippet] items as less certain. Products are described as of 2026 unless a finding says the source is older.

## 1. How do TikTok, Instagram and Threads, YouTube, Pinterest, Spotify, Netflix, Reddit, Xiaohongshu, Kuaishou and Bluesky ask new users for interests?

### Takeaway
There are two families: apps that require a few picks before the first feed (Pinterest 5 topics, Spotify 3 artists, Netflix 3 titles, all from older sources) and short-video apps that offer optional chips with a visible Skip (TikTok, Xiaohongshu). Since 2025 the main investment has moved from the sign-up screen to an always-available topic screen: TikTok "Manage Topics" (about a dozen sliders) and Instagram "Your Algorithm" (a summary of inferred interests, see more or less per topic, and typing your own topic).

### Cited Findings

**Sign-up pickers**
- Pinterest requires a minimum: "Select 5 or more topics, then tap Next"; following creators afterwards is skippable. [snippet] — [Pinterest Help](https://help.pinterest.com/en-gb/node/3216)
- Pinterest frames the ask with its benefit: "Follow 5 topics", then directly under it "Then we'll build a custom home feed for you." Older teardown, undated. [snippet] — [Appcues](https://goodux.appcues.com/blog/pinterests-value-driven-onboarding-flow)
- A design critique says Pinterest's three-column tile grid is cramped on small screens. Low-authority design critique. [snippet] — [Portfolio critique](https://evapres.github.io/portfolio/pinterest.html)
- TikTok's sign-up interests step is optional: a printed guide describes it as "Choose your interests — or not. Then tap Next", with a Skip link. Book excerpt from about 2021, so layout may have changed. [snippet] — [Wiley excerpt](https://catalogimages.wiley.com/images/db/pdf/9781119803416.excerpt.pdf)
- Xiaohongshu (RedNote) shows an interests screen with "Skip" in the top right; set-up also asks for gender. January 2025 walkthrough; guides warn that screens vary by version and region. [snippet] — [Ask Dave Taylor](https://www.askdavetaylor.com/how-to-get-started-with-tiktok-replacemnt-rednote-xiaohongshu/), [Metricool](https://metricool.com/how-to-use-rednote-app/)
- Spotify: a 2020 teardown shows "Choose 3 or more artists you like"; community posts ask for a way to skip it, and some users report never seeing the step. Older sources. [snippet] — [Medium teardown](https://medium.com/@smarthvasdev/deep-dive-into-spotifys-user-onboarding-experience-f2eefb8619d6), [Spotify Community](https://community.spotify.com/t5/Your-Library/Redo-the-onboarding/m-p/4997715/highlight/true)
- Netflix asks new members to select 3 shows or films they like; the reviewer notes the large grid can cause decision paralysis. Older review; no skip confirmed. [snippet] — [UX Planet](https://uxplanet.org/netflix-review-of-the-first-time-user-experience-84271bacba9e)
- Bluesky's open-source app has an interests step in onboarding: the onboarding folder contains StepInterests next to StepProfile, StepSuggestedAccounts, StepSuggestedStarterpacks and StepFinished. [opened, December 2026] — [bluesky-social/social-app](https://github.com/bluesky-social/social-app/tree/main/src/screens/Onboarding)
- Reddit: a third-party flow library shows an onboarding screen where users pick interest categories. On 28 October 2026 Reddit split Home into an algorithmic "For You" tab and a "Following" tab. [snippet] — [Lazyweb](https://lazyweb.com/canvas/flows/reddit/onboarding), [TechCrunch](https://techcrunch.com/2026/10/28/reddit-is-the-latest-platform-to-embrace-the-for-you-feed/)
- YouTube has no interest picker in the sources found. With watch history off and no significant prior history, the Home feed is disabled (August 2023). Its experimental "Your custom feed" lets a signed-in user "enter a prompt" or pick a suggested prompt button; English, United States only. [snippet] — [9to5Google](https://9to5google.com/2023/08/08/youtube-watch-history-changes/), [YouTube Help](https://support.google.com/youtube/answer/17081258)
- Kuaishou: I found no description of its sign-up flow. China's internet regulator reported on 22 May 2025 that Kuaishou offers interest-preference management where users slide interest tags to set how strongly each is pushed. [opened] — [CAC](https://www.cac.gov.cn/2025-05/22/c_1749536203490537.htm)

**TikTok "Manage Topics"**
- Piloted in the United States in August 2024. [snippet] — [TechCrunch](https://techcrunch.com/2024/08/30/tiktoks-new-manage-topics-tool-gives-you-more-control-over-your-for-you-feed-heres-how-to-use-it)
- Announced globally on 3 June 2025: users "dial up, or down" how much of a topic they see, and the settings "won't eliminate topics entirely". The same post covers Smart Keyword Filters ("up to 200 keywords"), long-press "not interested", and "Refresh your feed" to reset. [opened] — [TikTok Newsroom](https://newsroom.tiktok.com/tiktoks-new-features-to-help-you-control-your-scroll)
- A regional post dated 4 June 2025 says there are over ten topics, such as Creative Arts, Travel, Nature and Sports. [snippet] — [TikTok Newsroom ZA](https://newsroom.tiktok.com/ssa-for-your-feed-announcement?lang=en-ZA)
- Path: Settings and privacy, Content preferences, Manage topics; move each slider and tap Save; it only affects the For You feed. [snippet] — [TikTok Support](https://support.tiktok.com/en/account-and-privacy/account-privacy-settings/manage-topics)

**Instagram "Your Algorithm" and Threads**
- Launched 10 December 2025 on Reels in the United States; extended to Explore on 15 April 2026 and to Feed, Reels and Explore globally in English on 10 June 2026. It opens from an icon at the top right ("two lines with hearts"), shows a summary of your top interests, and lets you type topics you want more or less of, or add new ones. Posts can carry labels such as "From Running". Topic pills sit at the top of Explore. [opened] — [Instagram blog](https://about.instagram.com/blog/announcements/reels-algorithm-control)
- The screen opens with an AI-written summary, for example "Lately you've been into creativity, sports hype, fitness motivation, and skateboarding", then a topic list where you choose more or less. TikTok shows about a dozen generic categories; Instagram's list is personal and accepts typed topics. [opened] — [TechCrunch, 10 Dec 2025](https://techcrunch.com/2025/12/10/instagrams-new-your-algorithm-tool-gives-you-more-control-over-the-reels-you-see)
- Threads "Dear Algo" (February 2026): write a public post starting "Dear Algo" plus what you want more or less of; the feed is adjusted for three days. Available in the US, New Zealand, Australia and the UK. [snippet] — [Meta Newsroom](https://about.fb.com/news/2026/02/threads-dear-algo/)

**X, for comparison**
- X added For You topic filters on 28 February 2026 (iOS, US and Canada), then in April 2026 custom timelines with 75 topics, up to 10 pinned, mainly for Premium users, plus "Snooze Topics" for 24 hours. [snippet] — [The News](https://www.thenews.com.pk/latest/1394191-x-debuts-topic-filtering-to-help-users-shape-their-for-you-recommendations), [TechCrunch](https://techcrunch.com/2026/04/22/hands-on-with-xs-new-ai-powered-custom-feeds/), [Engadget](https://www.engadget.com/social-media/x-finally-adds-custom-timelines-103130966.html)

### Inferences
- Option counts range from about a dozen (TikTok) to 75 (X). Minimums, where they exist, are 3 to 5. The short-video apps closest to this demo keep the step optional with a visible Skip.
- The demo's start screen (one screen, 12 chips, type-to-match, a skip built into the main button) already sits inside the mainstream. It needs polish, not a redesign.
- Image tiles appear where the app has artwork (Pinterest, Spotify, Netflix). Topic pickers in feed apps use text chips. The demo has no thumbnails, so chips are the right choice.
- Progress indicators only appear in multi-step flows. A one-screen picker does not need one.
- Typing an interest was rare at sign-up but is now part of the newest topic screens (Instagram, YouTube custom feed, Threads). Those accept free text. The demo's box maps onto 68 fixed topics, so its label must say so.

### Gaps
- Exact 2026 layouts (columns, chip counts, minimums) for TikTok, Xiaohongshu, Kuaishou and Reddit sign-up could not be confirmed from public documents. Mobbin and Page Flows need a login and were not consulted.
- Spotify and Netflix descriptions are from 2019 to 2020 sources and may be out of date.
- The exact button and section labels inside Instagram's "Your Algorithm" were not in any source I read.
- No Instagram or Threads sign-up interest picker was found.

## 2. What published evidence or expert guidance exists on onboarding interest pickers?

### Takeaway
Public numbers are scarce: I found no reliable completion or skip rates for interest pickers. The usable guidance is qualitative: keep onboarding short and optional, ask only for content preferences that improve the first session, say why you ask, and show a short list.

### Cited Findings
- Nielsen Norman Group (21 June 2020): "Content customization can create a relevant experience and is more likely to be appropriate for initial app onboarding", while "visual-design customization, such as selecting a color scheme, doesn't belong in onboarding." Ask "whether you truly need this information for a user to get started and be successful", explain why you need it, and keep onboarding "brief, optional". Its Fitplan example had a Skip option and a progress indicator. [opened] — [NN/g](https://www.nngroup.com/articles/mobile-app-onboarding/)
- NN/g's video summary says onboarding instructions "require attention and effort and thus reduce usability" and should be avoided where possible. [snippet] — [NN/g video](https://www.nngroup.com/videos/onboarding-skip-it-when-possible/)
- Pinterest Engineering replaced one global topic list with country-specific lists and reported new users were 5 to 10% more likely to return. Older post; date not checked. [snippet] — [Pinterest Engineering](https://medium.com/pinterest-engineering/personalizing-pinterests-new-user-experience-abroad-60f8f55177ac)
- A second Pinterest post reports that an added sign-up step still raised onboarding completion by 11% and concludes that the timing of signal collection matters. Details not verified. [snippet] — [Pinterest Engineering](https://medium.com/@Pinterest_Engineering/exploring-effective-user-signals-585507d8e926)
- Cremonesi, Garzotto and Turrin (RecSys 2012) studied the best "profile length", the number of ratings a new user gives before recommendations start, from both perceived and measured accuracy. I could not retrieve the numbers. [snippet] — [ACM DOI](https://www.doi.org/10.1145/2365952.2365963)
- Baymard: users tend to ignore autocomplete lists beyond about 10 items on desktop and about 8 on mobile. [snippet] — [Baymard](https://baymard.com/research-articles/autocomplete-design)
- A September 2025 preprint on feed controls (7 participants, a Bluesky prototype) recommends a small set of understandable categories, controls within one or two clicks, and immediate feedback; it cites earlier work that when "the options are confusing or the outcomes are unclear, then people tend not to change them." [opened] — [arXiv 2509.19615](https://arxiv.org/html/2509.19615v1)
- TechCrunch contrasts TikTok's fixed dozen categories with Instagram's personal list plus typed topics. [opened] — [TechCrunch](https://techcrunch.com/2025/12/10/instagrams-new-your-algorithm-tool-gives-you-more-control-over-the-reels-you-see)

### Inferences
- A required minimum is a choice made by apps whose first feed is empty without it. This demo has a popularity fallback, so a minimum would add cost without need.
- Show 8 to 12 starting options and cap typed matches at about 8.
- A text box helps only if the viewer can tell what it matches against. Free text that silently fails is worse than chips alone.
- The lead sentence should state the benefit and that the choice is reversible. The current lead already does both.

### Gaps
- No company has published skip or completion rates for an interest picker that I could find. Blog figures such as "30 to 40% retention drop when personalization is skipped" were unsourced and I did not use them.
- No controlled study on required versus optional picks was found.
- Baymard's detailed autocomplete guidelines are behind a paywall.
- The Cremonesi paper's PDF returned an error, so its recommended number of ratings is not confirmed here.

## 3. How do these apps handle in-feed negative and positive feedback?

### Takeaway
The shared pattern is a plain label ("Not interested", "Show less", "See fewer like this"), an immediate visible result (the item disappears), and a promise about the future in ordinary words. What the apps rarely give is proof that the control worked: two YouTube audits disagree sharply on effectiveness, and 44% of surveyed users did not know the button existed.

### Cited Findings
- TikTok: long-press a video and choose "not interested" for a video, topic or trend; similar content is then not shown. [opened, 3 June 2025] — [TikTok Newsroom](https://newsroom.tiktok.com/tiktoks-new-features-to-help-you-control-your-scroll)
- TikTok has no public undo for a single "Not interested". Marketing blog, December 2026; low authority. [snippet] — [ContentStudio](https://contentstudio.io/blog/how-to-undo-not-interested-on-tiktok)
- Instagram (August 2022): tapping Not Interested removes the post from the feed immediately, "and we'll suggest fewer posts like it in the future." [snippet] — [Meta Newsroom](https://about.fb.com/news/2022/08/testing-ways-to-control-what-you-see-on-instagram/)
- Facebook (October 2022): "Show more" and "Show less" on posts; choosing Show more temporarily raises the ranking score for that post and similar posts. The buttons were later renamed Interested and Not interested. They appear on posts from time to time and are always in the three-dot menu. [snippet] — [Meta Newsroom](https://about.fb.com/news/2022/10/new-ways-to-customize-your-facebook-feed/), [Meta Transparency Center](https://transparency.meta.com/features/ranking-and-content/)
- A Facebook spokesperson said those selections influence the feed for 60 days. [snippet] — [TechCrunch, 5 Oct 2022](https://techcrunch.com/2022/10/05/facebook-new-ways-customize-what-you-see-feed)
- YouTube: users can clear all "Not interested" and "Don't recommend channel" feedback at once. Third-party guides say a short-lived Undo appears right after the tap; undoing one older choice is not confirmed. [snippet] — [YouTube Help](https://support.google.com/youtube/answer/6342839), [TechPP, 29 Dec 2025](https://techpp.com/2025/12/29/how-to-undo-not-interested-videos-on-youtube/)
- Mozilla (September 2022; 22,722 volunteers; 567,880,195 recommended videos): "Don't recommend channel" prevented 43% of unwanted recommendations, removing from watch history 29%, Dislike 12% and "Not interested" 11%. YouTube disputed the method. Figures taken from press coverage because the report page refused automated access. [snippet] — [Mozilla Foundation](https://www.mozillafoundation.org/en/research/library/user-controls/report/), [MIT Technology Review](https://technologyreview.com/2022/09/20/1059709/youtube-algorithm-recommendations/)
- Liu, Wu and Resnick (ICWSM 2024) found the opposite with scripted accounts: "Not interested" worked best, removing 88% of unwanted Home recommendations on average. In their survey of 300 US adults, 44% did not know the button existed; of those who did, 82.8% had used it, rating it 3.42 out of 5. [opened, abstract] — [arXiv 2307.14551](https://arxiv.org/abs/2307.14551); contradicted by [Mozilla](https://www.mozillafoundation.org/en/research/library/user-controls/report/)
- Pinterest: the per-Pin menu offers "See more like this" and "See fewer like this". [snippet] — [Pinterest Help](https://help.pinterest.com/en/article/hide-a-pin-on-your-home-feed)
- Bluesky (May 2024): the post menu offers "Show more like this" and "Show less like this" for the Discover feed. [snippet] — [TechCrunch](https://techcrunch.com/2024/05/10/bluesky-now-lets-you-personalize-its-main-discover-feed-using-new-controls/)
- Netflix uses three levels: thumbs down, thumbs up and, since April 2022, two thumbs up. A hands-on report gives the labels as "Not for me", "I like this" and "Love this!". Thumbs down stops Netflix suggesting that title. [snippet] — [Netflix](https://about.netflix.com/en/news/two-thumbs-up-even-better-recommendations), [TechRadar](https://techradar.com/streaming/netflix/netflix-just-made-it-easier-to-rate-movies-and-shows-while-watching-on-your-phone), [Netflix Help](https://help.netflix.com/en/node/9898)
- Spotify states delays openly: "Hide" can snooze a track for 30 days; "Exclude from your taste profile" takes effect within 48 hours, and Discover Weekly may not change until the following week. It is reversible with "Include in your taste profile". [snippet] — [Spotify Support](https://support.spotify.com/cm-en/article/exclude-playlists-or-tracks-from-your-taste-profile/)
- X: "Not interested in this post" should have a gradual effect; users report mixed results. [snippet] — [Axios, 31 Mar 2026](https://www.axios.com/2026/03/31/twitter-feed-algorithim-lists-for-you-following)
- Douyin: a media test set one content tag to maximum and eight to minimum. A heavily used account saw almost no change that morning; a dormant account changed almost completely. The regulator also said such features' effects were not yet significant enough. [snippet] — [Woshipm](https://www.woshipm.com/it/5574738.html), [The Paper](https://m.thepaper.cn/newsDetail_forward_30859114)
- Weibo offers several negative options: not interested, don't show this blogger, low-quality content. [opened] — [CAC, 22 May 2025](https://www.cac.gov.cn/2025-05/22/c_1749536203490537.htm)
- In the 2025 Bluesky prototype study, refreshing the feed after each change built confidence; the authors recommend clear, immediate feedback for every control and letting users act inline on the content in front of them. [opened] — [arXiv 2509.19615](https://arxiv.org/html/2509.19615v1)
- Material Design recommends an "Undo" action in a snackbar when users may need to revise a choice, with one action only. Angular's Material documentation advises against auto-dismissing a snackbar that has an action, so screen-reader users can reach it. [snippet] — [Material Design](https://material.io/components/snackbars), [Angular Material](https://material.angular.io/components/snack-bar)

### Inferences
- Good confirmation copy has two parts: what just happened, and what changes next. Instagram's "we'll suggest fewer posts like it" is the model. The demo's "You'll see less Comedy" already follows it.
- Real apps hedge about timing (60 days at Facebook, 3 days at Threads, 48 hours at Spotify, "gradual" at X). The demo's effect is immediate and rule-based, so it can make a firm promise and keep it. That is an advantage worth showing.
- A visible button on the card beats a long-press menu: nearly half of surveyed YouTube users never found the control.
- Undo is the missing piece in most apps and the cheapest way for the demo to feel more considerate than they do.

### Gaps
- I could not find citable text of the exact toast strings in the TikTok, Instagram or YouTube apps.
- No source described Kuaishou's or Xiaohongshu's long-press feedback menus.
- The two YouTube studies use different methods (real users' browsing versus scripted accounts), which may explain the conflict, but neither source settles it.

## 4. How do topic management screens work, and how should declared and inferred interests be shown together?

### Takeaway
Topic screens share four parts: what the system thinks you like, a more or less control per topic, a way to add your own, and a reset. Apps show inferred interests either merged into one list (Instagram) or separated by source (Pinterest).

### Cited Findings
- TikTok: about a dozen topics, one slider each, a Save button; topics are reduced, never removed ("won't eliminate topics entirely"); "Refresh your feed" resets everything. [opened and snippet] — [TikTok Newsroom](https://newsroom.tiktok.com/tiktoks-new-features-to-help-you-control-your-scroll), [TikTok Support](https://support.tiktok.com/en/account-and-privacy/account-privacy-settings/manage-topics)
- Instagram puts the inferred summary first, then topics to see more or less of, then typed additions; changes apply across Feed, Reels and Explore. [opened] — [Instagram blog](https://about.instagram.com/blog/announcements/reels-algorithm-control)
- Pinterest's "Tune your home feed" lists the boards, topics, followed accounts and recent history that feed recommendations, each with an on/off switch. Older newsroom post. [snippet] — [Pinterest Newsroom archive](https://newsroom-archive.pinterest.com/new-ways-to-control-the-ideas-you-see-in-your-home-feed), [Pinterest Help](https://help.pinterest.com/en/article/tune-your-home-feed)
- Kuaishou uses sliders on interest tags; Xiaohongshu offers "content preference assessment and adjustment" and "explore more"; Douyin's usage assistant shows recent viewing as a visual summary. [opened] — [CAC, 22 May 2025](https://www.cac.gov.cn/2025-05/22/c_1749536203490537.htm)
- Time-limited controls are common: X snoozes a topic for 24 hours, Threads adjusts for three days, Spotify snoozes a track for 30 days. [snippet] — [Engadget](https://www.engadget.com/social-media/x-finally-adds-custom-timelines-103130966.html), [Meta Newsroom](https://about.fb.com/news/2026/02/threads-dear-algo/), [Spotify Support](https://support.spotify.com/cm-en/article/exclude-playlists-or-tracks-from-your-taste-profile/)
- In the Bluesky prototype study some users could not choose sensible numeric weights and typed extreme values such as 10000 to see any effect; on/off filters were the easiest control to understand. [opened] — [arXiv 2509.19615](https://arxiv.org/html/2509.19615v1)
- The Douyin slider test showed little visible change for an account with a long history. [snippet] — [Woshipm](https://www.woshipm.com/it/5574738.html)

### Inferences
- A two-state More/Less switch is easier to understand than a slider and fits the demo's rule (a "Less" topic is weighted at one tenth). Keep the switch; do not add sliders.
- "Less" should be described as "rarely", not "never", as TikTok does. That is also true of the demo's ranking.
- For declared and inferred interests, the simplest honest layout is two short groups: "Your interests" (what you chose) and "From your activity" (what the feed picked up), with a one-tap way to promote or dismiss an inferred topic.

### Gaps
- I found no study that compares sliders with a More/Less switch directly.
- The exact layout of Instagram's topic list (order, count, controls per row) is not documented in what I read.

## 5. How do "Why am I seeing this" explanations look and read, and what does DSA Article 27 require?

### Takeaway
The common shape is an entry point on the item, one to four short reasons in the second person, and shortcuts to controls. Article 27 asks platforms to state the main parameters, why they matter and how to change them, in plain language. It is a system-level duty, but it works as a checklist for a per-video panel.

### Cited Findings
- Facebook (March 2019): "Why am I seeing this post?" sits in the post's drop-down menu. It gives the reason (a friend, a Group you joined, a Page you follow) and the factors with most influence, such as how often you interact with the author, the post types you engage with and the post's popularity, plus shortcuts to See First, Unfollow and News Feed Preferences. Older source. [snippet] — [Meta Newsroom](https://about.fb.com/news/2019/03/why-am-i-seeing-this/)
- Meta (June 2023) extended it to Instagram's Reels tab and Explore and to Facebook Reels, and published 22 "system cards"; it withholds some signals. [snippet] — [Meta Newsroom](https://about.fb.com/news/2023/06/how-ai-ranks-content-on-facebook-and-instagram/)
- Instagram (2026) puts a short source label on posts, such as "From Running" or "From Street Style". [opened] — [Instagram blog](https://about.instagram.com/blog/announcements/reels-algorithm-control)
- TikTok (20 December 2022): open the share panel and tap the question-mark icon "Why this video". Reasons come from a short list: your interactions, accounts you follow or that are suggested, content posted recently in your region, and content popular in your region. Older source; no newer update found. [snippet] — [TikTok Newsroom](https://newsroom.tiktok.com/learn-why-a-video-is-recommended-for-you?lang=en)
- An audit of those TikTok explanations (Mousavi, Gummadi and Zannettou, ICWSM 2024), as summarised by a later paper, found that many explanations were incompatible with what the test account had actually done. Second-hand; I did not read the original. [snippet] — [arXiv 2504.18140](https://arxiv.org/html/2504.18140v1)
- Netflix's help page says it personalises which rows appear, which titles are in them and their order. [snippet] — [Netflix Help](https://help.netflix.com/en/node/100639)
- Spotify researchers (McInerney and colleagues, RecSys 2018) choose an explanation together with each recommendation and report higher engagement in live tests. [snippet] — [Bibsonomy record](https://bibsonomy.org/bibtex/28398b26af8d86e48cb457e0931a8c1f7/brusilovsky)
- DSA Article 27(1): platforms must set out in their terms, "in plain and intelligible language", the main parameters of their recommender systems and any options to modify or influence them. [opened] — [Article 27 text](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-27/)
- Article 27(2): the parameters must explain why information is suggested, including at least "the criteria which are most significant in determining the information suggested to the recipient of the service" and "the reasons for the relative importance of those parameters." [opened] — [Article 27 text](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-27/)
- Article 27(3): where several options exist, a function to choose between them must be "directly and easily accessible from the specific section of the online platform's online interface" where content is ranked. Recital 70 adds that parameters should be presented "in an easily comprehensible manner." [opened] — [Article 27 text](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-27/)
- Commentary: Article 27 applies to all online platforms, not only very large ones, and its key terms are undefined. One analysis of early audits found the explanation duty better observed than the user-control duty. [snippet] — [Verfassungsblog](https://verfassungsblog.de/action-recommended/), [CEUR workshop paper](https://ceur-ws.org/Vol-3898/short2.pdf)

### Inferences
- A good per-video panel answers three questions in order: why this one, what was that based on, and what can I change. The demo's panel answers the first two and offers no action.
- The reason label on the card ("Matches Basketball") is the same device as Instagram's "From Running". It can double as the entry point to the Why panel.
- The demo is a local project, not a platform under the DSA. Use Article 27 as a quality bar, not a legal requirement.

### Gaps
- I found no current source describing a per-video "why" feature on YouTube, a "Because you watched" explanation page at Netflix, Amazon's "Why recommended" link, or any equivalent on X.
- The original Mousavi paper was not retrieved, so its figures are missing.

## 6. What does research say makes a recommendation explanation useful and trusted, and what makes one confusing?

### Takeaway
Explanations work when they are specific, true to what the system did, short and in text, and when they let the user correct the system. They fail when they are generic, overloaded with detail, or contradict what the user remembers doing.

### Cited Findings
- Tintarev and Masthoff name seven aims an explanation can serve: transparency, scrutability (letting users tell the system it is wrong), trust, effectiveness, persuasiveness, efficiency and satisfaction. The aims can conflict, so a design should choose which it serves. In their 2012 studies, personalising simple feature-based explanations hurt decision quality though it may raise satisfaction. Summary from secondary pages; original not opened. [snippet] — [Tintarev and Masthoff 2012](https://abdn.elsevierpure.com/files/20864620/USER700.pdf), [arXiv 2407.02065](https://arxiv.org/html/2407.02065v1)
- Kouki and colleagues tested explanations on real last.fm users (212 collected, 198 analysed): "People prefer item-centric but not user-centric or socio-centric explanations." [opened] — [Kouki et al., ACM TiiS 2020](https://linqs.org/assets/resources/kouki-tiis20.pdf)
- Same study: popularity explanations were "still significantly less persuasive than the content-based explanations", and "content-based explanations are a good option when a system can provide only one explanation method." [opened] — [Kouki et al.](https://linqs.org/assets/resources/kouki-tiis20.pdf)
- Same study: "people lose interest after approximately three to four explanation styles"; "A default of three to four explanations would likely be sufficient for most people." [opened] — [Kouki et al.](https://linqs.org/assets/resources/kouki-tiis20.pdf)
- Same study: "text explanations were perceived as more persuasive than every visual format (p < 0.001)", the visual formats being Venn diagrams and cluster dendrograms. [opened] — [Kouki et al.](https://linqs.org/assets/resources/kouki-tiis20.pdf)
- Kizilcec (CHI 2016, 103 students in peer grading): explaining the procedure restored trust when an outcome disappointed, but "providing too much information eroded this trust." [snippet] — [Kizilcec 2016](https://www.cs.mcgill.ca/~jeromew/data/COMP766/CHI2016/p2390-kizilcec.pdf)
- Guesmi and colleagues (RecSys 2021): more detailed explanations do not automatically raise trust or satisfaction, partly because detail costs effort. [snippet] — [Guesmi et al. preprint](https://www.uni-due.de/imperia/md/content/soco/guesmi_recsys21_preprint.pdf)
- Eslami and colleagues (CHI 2018, 32 users): showing people the attributes an ad system had inferred about them led to "algorithm disillusionment", as they saw the system was far from perfect. [snippet] — [Eslami et al. 2018](https://www.doi.org/10.1145/3173574.3174006)
- Mozilla found people use trial and error to steer recommendations, with limited success. [snippet] — [Mozilla Foundation](https://www.mozillafoundation.org/en/research/library/user-controls/report/)
- Fortune noted that Meta's transparency push may improve understanding without easing discomfort about how the systems work. [snippet] — [Fortune, 30 Jun 2023](https://fortune.com/2023/06/30/meta-facebook-instagram-algorithim-transparency/)

### Inferences
- Lead with the content reason (the topic), in one sentence of text. Keep to at most three or four facts. Put numbers behind a disclosure.
- The popularity reason is the weakest kind, so it needs one more clause: what it is not based on.
- Because the demo's feed is rule-based, its explanations can be exactly true. That avoids the mismatch problem found in the TikTok audit and is a strength to make visible.
- Scrutability is the aim the current panel does not serve: there is no way to act on the explanation.
- Internal terms ("training log", "latest page", "long view") are the demo's version of over-disclosure. Translate them or tuck them away.

### Gaps
- Most studies cover music, films or adverts. I found no controlled study of explanation wording in a short-video feed.
- The Tintarev and Masthoff and Kizilcec findings are from summaries, not the papers themselves.

## 7. For a type-to-match text box, what is the accessible, simple pattern, and how should unmatched and ambiguous input be worded?

### Takeaway
The ARIA combobox is the standard when a popup list sets the value of the text field itself. This page's box does something simpler: typing filters a few buttons that add a topic to a separate list. A labelled input, a group of buttons and one short status message is a sound lighter pattern, and less code. Use the full combobox only if arrow-key selection is wanted.

### Cited Findings
- The ARIA Authoring Practices Guide defines a combobox as an input widget with an associated popup from which the user chooses a value for the input. It needs `role="combobox"` on the input, `aria-expanded`, `aria-controls` pointing to the popup, `aria-autocomplete` (`none`, `list` or `both`), a popup with role `listbox` and `option` children, focus kept on the input with `aria-activedescendant` naming the active option, and `aria-selected` on the chosen option. [opened] — [W3C APG combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)
- Its keyboard contract: Down Arrow opens the list and moves into it, Up Arrow optionally moves to the last item, Enter accepts the highlighted suggestion, Escape closes the popup and may clear the field; the popup is not a Tab stop. [opened] — [W3C APG combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)
- The guide describes four behaviours: no autocomplete, list with manual selection, list with automatic selection (the first match is highlighted and becomes the value), and list with inline completion. [opened] — [W3C APG combobox](https://www.w3.org/WAI/ARIA/apg/patterns/combobox/)
- Users tend to ignore suggestion lists longer than about 10 items on desktop and 8 on mobile; in 2024 testing, desktop users often used a suggestion as a starting point for their own query. [snippet] — [Baymard](https://baymard.com/research-articles/autocomplete-design), [Baymard](https://baymard.com/blog/copy-search-suggestion-to-search-field)
- The demo today: the input is a plain text field labelled "Type an interest" with the placeholder "basketball drills"; matches render as chip buttons inside a container marked `aria-live="polite"`; Enter clicks the first chip; there is no arrow-key handling. [opened] — [index.html](../../../src/recsys/demo/static/index.html), [app.js](../../../src/recsys/demo/static/app.js)
- The demo's matcher returns at most 5 suggestions from a reviewed list of English and Chinese aliases. [opened] — [topics.py](../../../src/recsys/data/topics.py)
- The current no-match message reads: "Nothing in this catalog matches “…”. Try a broader word, or pick a topic below." [opened] — [app.js](../../../src/recsys/demo/static/app.js)

### Inferences
**Recommended lighter pattern (no combobox roles)**
- Keep the visible `<label>`. Add a one-line hint tied to the input with `aria-describedby`.
- Move `aria-live` off the chip container. A live container holding buttons can make a screen reader read every chip and its video count on each update. Add a separate visually hidden `role="status"` element that carries one sentence, for example "3 topics match. Press Enter to add Basketball."
- Give the chip container `role="group"` and `aria-label="Matching topics"`.
- Keep "Enter adds the first match", but show it: outline the first chip and add a small "Enter" hint beside it. Today the shortcut is invisible.
- Handle Escape in the input: if the box has text, clear it and stop the event, so Escape does not close the whole dialog; if the box is empty, let the dialog close as normal.
- After a topic is added, keep focus in the input (the page already does) and set the status to "Basketball added."
- Show chips for topics already chosen in a pressed state (`aria-pressed="true"` and a check mark) so the same topic is not offered as if new.

**If a full combobox is preferred**
- Add `role="combobox"`, `aria-expanded`, `aria-controls` and `aria-autocomplete="list"` to the input; render matches as a `role="listbox"` with `role="option"` items; track the active option with `aria-activedescendant`; wire Down, Up, Enter and Escape. This is roughly 40 more lines and changes chips into list options, so it is only worth it if arrow-key selection matters.

**Wording**
- No match (states the limit and gives an example): "No topic matches “{text}”. This catalog has 68 topics. Try a broader word such as “sports”, or pick one below."
- Several matches, none exact: a quiet line above the chips, "Closest topics for “{text}”".
- Exact match: no extra line; the chip is enough.
- Already added: the chip shows a check mark and reads "Basketball, added".
- Status line for screen readers: "{n} topics match. Press Enter to add {first}." or "No topic matches."

### Gaps
- I did not retrieve guidance on error-message wording from NN/g or on status messages from WCAG, so the wording above rests on the general pattern (say what happened, why, and what to try), not on a cited rule.
- Baymard's guidance on no-results states and keyboard behaviour is paywalled.
- Screen-reader behaviour for a live region that contains buttons was not tested on this page; the verbosity risk is a reasoned concern, not a measured one.

## 8. Given all this, which few changes to this page's copy, layout and behaviour would help most?

### Takeaway
The page already has the right parts. The five changes below, in priority order, add what the best apps and the research agree on: a Why panel that names the reason and offers an action, an Undo on "Not for me", chips that show their state, a typing box that explains itself, and an Interests editor that says what More and Less do. None needs new data or a model.

### Cited Findings
**What the page does today**
- Start screen: title "What do you want to watch?"; lead "Add a few interests, or go straight to what’s popular. You can change them any time."; one input; twelve "Popular topics" chips with video counts; a button reading "Continue without interests" or "Show my feed". [opened] — [index.html](../../../src/recsys/demo/static/index.html)
- Tapping a chip adds a row above with a More/Less switch and a remove button. The chip itself does not change, and tapping it again sets the topic back to More. [opened] — [app.js](../../../src/recsys/demo/static/app.js)
- "Not for me" sends the event, shows "You’ll see less {topic}" (or "Got it") for 3.2 seconds, reloads the cards ahead and moves on. There is no undo. [opened] — [app.js](../../../src/recsys/demo/static/app.js)
- The effect is immediate and rule-based: a "Not for me" scores the video's most specific topic at minus 2, and any topic with a negative score, like a declared "Less", is weighted at one tenth. A like or a long view scores plus 1, and the top three positive topics fill the "activity" slots. Every page pattern includes popularity slots. [opened] — [recommend.py](../../../src/recsys/demo/recommend.py)
- The server can cancel a like with an "unlike" event but has no way to cancel a "Not for me". [opened] — [store.py](../../../src/recsys/demo/store.py), [app.py](../../../src/recsys/demo/app.py)
- The Why dialog shows one sentence, then four rows: "Reason", "Long views in training", "Counts as a long view", "Latest page". Its only button is Close. The activity sentence reads "You liked or watched enough of videos on this topic in this session." [opened] — [app.js](../../../src/recsys/demo/static/app.js)
- The server knows which topic chose each video and logs it, but does not send it to the page; the page only receives the label text. [opened] — [app.py](../../../src/recsys/demo/app.py)
- "Clear all" removes every interest at once with no undo. Closing the editor shows "Feed updated". [opened] — [app.js](../../../src/recsys/demo/static/app.js)

**Evidence each change rests on**
- Text beats charts; three to four reasons is the ceiling; topic-based reasons persuade more than popularity. [opened] — [Kouki et al.](https://linqs.org/assets/resources/kouki-tiis20.pdf)
- Too much detail erodes trust. [snippet] — [Kizilcec 2016](https://www.cs.mcgill.ca/~jeromew/data/COMP766/CHI2016/p2390-kizilcec.pdf)
- Meta pairs each explanation with shortcuts to controls; Article 27 asks for main criteria, why they matter, and how to change them, reachable from the feed itself. [snippet, opened] — [Meta Newsroom](https://about.fb.com/news/2019/03/why-am-i-seeing-this/), [Article 27 text](https://www.springlex.eu/en/packages/dsa/dsa-regulation/article-27/)
- Instagram labels posts with their source topic and lets people choose more or less per topic. [opened] — [Instagram blog](https://about.instagram.com/blog/announcements/reels-algorithm-control)
- 44% of surveyed users did not know YouTube's "Not interested" existed; immediate visible effects build confidence. [opened] — [arXiv 2307.14551](https://arxiv.org/abs/2307.14551), [arXiv 2509.19615](https://arxiv.org/html/2509.19615v1)
- Material guidance: offer Undo as the single snackbar action. [snippet] — [Material Design](https://material.io/components/snackbars)
- Keep onboarding brief and optional; ask only for content preferences. [opened] — [NN/g](https://www.nngroup.com/articles/mobile-app-onboarding/)
- TikTok tells users that turning a topic down will not remove it entirely. [opened] — [TikTok Newsroom](https://newsroom.tiktok.com/tiktoks-new-features-to-help-you-control-your-scroll)

### Inferences
These are my recommendations. They are reasoned from the findings above and have not been tested with viewers on this page.

**A. Why panel: one sentence, one or two actions, details folded away (highest value)**
- Line 1, bold, reuses the card label so the two always agree.
- Line 2, one plain sentence per source:
  - Interest: "You picked this topic. Of its videos you haven’t seen, this one had the most long views."
  - Activity: "You liked or kept watching videos on this topic in this session, so the feed is trying more."
  - Popular, when the viewer has interests or activity: "One of the most-watched videos you haven’t seen. It isn’t based on your interests or activity; a few popular videos are mixed into every page."
  - Popular, for a new viewer: "You haven’t picked interests yet, so the feed starts with what most viewers watched."
- Actions, two at most, beside Close:
  - Interest: "Show less {topic}" and "Edit interests".
  - Activity: "More {topic}" and "Less {topic}". Both write a normal interest through the existing save call.
  - Popular: "Pick interests".
- Fold the numbers into a native `<details>` titled "How this feed works", in plain words:
  - "Long views by past viewers: 12,345" (was "Long views in training").
  - "A long view means watching 18 seconds, or the whole video if it is shorter" (was "Counts as a long view"). This is the rule set in the demo server ([app.py](../../../src/recsys/demo/app.py)).
  - "Your last 10 videos: 6 from your interests, 2 from your activity, 2 popular" (was "Latest page"). The numbers here and above are examples.
  - Drop the "Reason" row; line 1 already says it.
- Use one vocabulary everywhere: "your interests", "your activity", "popular". The word "history" should stay in the code.
- Fix the sentence "watched enough of videos".
- Make the reason label on each card a button that opens this panel. Keep the Why button too.
- Optional label wording: "Your interest: Basketball", "Because you liked or watched Dogs", "Popular in this catalog". These strings live in the server's recommend module.
- One small server touch makes the actions exact: include the choosing topic's id and label in each card. The server already computes and logs it, so this is not new data. Without it, the page can fall back to the video's most specific topic, which is what "Not for me" uses, but that can differ from the topic that actually chose the video.

**B. "Not for me": add Undo and say exactly what changes**
- Toast: "Got it. You’ll see less Comedy." with one "Undo" button. With no topic: "Got it. You won’t see this video again."
- Keep the toast about 6 seconds when it has a button, and do not hide it while it is hovered or focused.
- Undo needs a way to cancel. Two options:
  - Preferred: add one event type that cancels a "Not for me", the same way "unlike" cancels a like. It is a few lines in the store, survives a reload, and keeps both actions in the event log for replay.
  - Page-only fallback: hold the event until the toast closes, and drop it if Undo is pressed. The reload of upcoming cards then has to wait for the same moment.
- Keep the button visible on the card. Do not move it to a long-press menu.
- Optional: a like could answer once per session with "Liked. This helps the feed find more Dogs."

**C. Start screen: chips that show their state, and a button that names the outcome**
- Make each chip a toggle: selected chips get `aria-pressed="true"`, a check mark and a filled style; a second tap removes the topic.
- On the start screen only, hide the More/Less switch (one CSS rule). The first decision is then just "pick or skip". More and Less stay in the Interests editor.
- Use "topics" for things in the catalog and "interests" for the viewer's choices, consistently.
- Copy:
  - Lead: "Pick a few topics, or skip and start with what’s popular. You can change this any time."
  - Field label: "Search topics" (was "Type an interest"), with the hint "68 topics, in English or 中文".
  - Placeholder: "Try basketball or 篮球".
  - Button with nothing chosen: "Start with popular videos" (was "Continue without interests").
  - Button with topics chosen: "Show my feed (3)".
- Keep it to one screen with no minimum and no progress bar.

**D. Typing box: explain itself to everyone**
- Apply the lighter pattern from question 7: status line instead of a live chip container, a visible Enter hint on the first match, Escape clears the box, pressed state for topics already added, and the revised no-match sentence.

**E. Interests editor: say what the switch does, and make mistakes reversible**
- One helper line under the heading: "More adds a topic to your feed. Less shows it rarely."
- After "Clear all", show "Interests cleared." with "Undo". The page can keep the previous list and save it back; no server change.
- On close, replace "Feed updated" with what changed: "Feed updated: more Basketball, less Comedy."
- Optional, if the server also returns the topics it has inferred: a second group, "From your activity", listing up to three topics the feed picked up from likes and long views and any turned down by "Not for me", each with "Add" or "Remove". This is the declared-plus-inferred pattern from Instagram and Pinterest in its smallest form.

**What not to adopt**
- A required minimum number of picks, a multi-step flow or a progress bar: the demo has a popularity fallback and one screen.
- Image tiles: there is no artwork to show.
- Sliders: harder to understand than More/Less, and the ranking rule has only two levels.
- AI-written interest summaries or free-text commands to the algorithm: they need a model.
- Long-press menus and timed snoozes: hard to discover and more state to manage.
- Charts in the Why panel: text performed better in the research.

### Gaps
- None of these changes has been tested with viewers on this page. A quick check with three to five people, watching whether they find Undo and understand the Why sentence, would confirm the order of priority.
- Changes A (topic in each card), B (cancelling event) and the optional part of E touch the small server as well as the page. Each has a page-only fallback described above; the choice is still open.
- I did not measure how a screen reader announces the current page, so the accessibility items in D are based on the pattern guidance, not an audit.
