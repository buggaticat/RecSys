# RecSys project journal

Entries are in chronological order and use Singapore time (SGT, UTC+08:00). For backfilled entries, a Git timestamp is the time the milestone was recorded. An entry with a date alone has day-level precision.

Append an entry for a meaningful decision, implementation milestone, experiment, failed attempt, or change of course. Note what we tried, why, the outcome or open question, and the next action when there is one. Link the evidence and include the code revision or run ID when available. The [project plan](project_plan.md) describes the current roadmap.

## 2026-12-11 — Scope the project

We chose a local short-video recommender and a separate production architecture exercise. The local work would test models against real viewing logs. The architecture writeup would cover how the system could scale, including data ingestion, serving, feedback, and rollout. [Project plan](project_plan.md) · [Production design](design/system_design.md)

## 2026-12-12 21:18 SGT — Choose KuaiRand-Pure and the scale target

We chose KuaiRand-Pure for a first CPU benchmark and KuaiRand-27K for a later scale experiment. Pure gives us a manageable catalog and both standard and randomized exposures. The larger release gives us longer histories and a wider standard catalog to study when storage, training, and search become bottlenecks. [Dataset scope](project_plan.md#dataset-scope)

## 2026-12-13 13:52 SGT — Finish the production architecture exercise

We documented offline and request-time processing, including event ingestion, feature generation, artifact updates, recommendation stages, rollout, and failure handling. The capacity scenario is an exercise with stated assumptions. We can compare it with local measurements once the pipeline is running. [Production system design](design/system_design.md)

## 2026-12-13 13:58–14:06 SGT — Plan the local benchmark

We organized the project into phases and wrote a training playbook for chronological data splits, baseline checks, exact retrieval evaluation, and exposure-shift experiments. The first checkpoint became a small run that takes real logs through the popularity scorer and evaluator. [Training playbook](training_playbook.md)

## 2026-12-13 14:15–14:35 SGT — Scaffold the repo and settle the workflow

We scaffolded an installable Python package and CLI and verified the editable install on Windows. We chose `main` with short-lived review branches. Code is reviewed through PRs, and model bundle promotion has its own evaluation and replay checks. [Project instructions](../AGENTS.md#code-review-and-model-promotion)

## 2026-12-19 14:53 SGT — Prepare the real data

We verified the official archive, implemented `prepare-splits`, and ran it over the 2.62 million source impressions. The date split produced 1,141,112 standard training rows, 124,909 standard validation rows, 170,588 standard test rows, and 897,721 randomized test rows. We reserved the two test sets for final evaluation and checked exposure isolation and date boundaries with fixtures. Code `862845a`. [Split command](../README.md#prepare-the-phase-1-dataset) · [Local manifest](../data/processed/kuairand-pure-v1/manifest.json)

## 2026-12-19 15:40 SGT — Make typed interests optional

We decided to support both **Add interests** and **Continue without interests** in the same feed. An empty profile starts with eligible popularity. Confirmed topics can guide the first feed, and later interactions can personalize either path. A viewer can edit or clear topics after onboarding. We planned to test topic-based retrieval using earlier interactions as simulated onboarding preferences and to exercise the real text entry in a browser walkthrough. Code `b62a7ee` and `f1f260f`. [Optional interests design](design/optional_interests.md)

## 2026-12-20 10:56 SGT — Choose the four-stage pipeline

We set the serving order to **retrieval → pre-ranking → ranking → re-ranking**. We chose HNSW over video content vectors for retrieval, a separate two-tower pre-ranker for merged candidates, a long-view fine ranker, and final list rules for diversity and topic controls. The planned starting budget is 100 retrieved videos, 30 passed to the fine ranker, and 10 displayed. We’ll compare exact and HNSW search on the same catalog and test what the pre-ranking cut saves and costs. Code `9597a9c`. [Pipeline plan](project_plan.md#end-to-end-pipeline)

## 2026-12-20 11:05 SGT — Run an initial data audit

We scanned the standard training and validation files. The top 100 videos accounted for 27.57% of training long views. Validation contained 422 users absent from training and only seven long-view targets on videos with zero training impressions. This gives us more observations for studying users with no training history. The zero-exposure video group will need careful interpretation.

## 2026-12-20 11:24 SGT — Score the popularity baseline

We ranked eligible videos by training long-view count and replayed all 39,132 standard-validation long-view impressions. The baseline found 8,081 targets in the first 100, for **20.65% Recall@100**. All targets were eligible. Six fixture tests passed, and a separate exact-count calculation reproduced the score. Code `2e665ee`. [Run command](../README.md#run-the-popularity-benchmark) · [Local metrics](../runs/popularity-pure-v1/metrics.json) · [Local per-query results](../runs/popularity-pure-v1/validation_predictions.csv)

## 2026-12-20 12:39 SGT — Review the engagement signals

We compared training outcomes before picking a second signal. Long views occurred on 33.66% of impressions, likes on 1.87%, comments on 0.26%, and forwards on 0.10%. We kept long view as the primary benchmark target and recorded likes as an auxiliary signal to test later. We discussed recent popularity and smoothed long-view rate as comparisons. [Benchmark plan](project_plan.md#experiment-rules)

## 2026-12-20 12:44 SGT — Start the journal and frame the next EDA

We set up this journal to record decisions and experiments alongside their evidence. The next EDA discussion is open. The proposed checks are where popularity misses by user history and video exposure, how engagement varies by duration and feed surface, and how well catalog categories cover videos for typed interests. The [popularity results](../runs/popularity-pure-v1/metrics.json) provide the reference for that discussion.

## 2026-12-20 12:57 SGT — Complete the KuaiRand-Pure EDA

We executed the [EDA notebook](../notebooks/kuairand_pure_eda.ipynb) across all 1,266,021 standard development impressions and wrote the [findings report](reports/kuairand_pure_eda.md). The saved popularity run reproduced 20.65% Recall@100. All hits were on videos with more than 100 training impressions. The notebook also quantified the event-date and epoch overlap, checked exact-row repeat sensitivity, and showed that numeric tags cover 98.73% of the catalog. The official split and replay remain the reference. The test files stayed sealed. We recorded candidates for future work on timestamp semantics, optional-interest metadata, and stronger popularity comparisons.

## 2026-12-20 13:30 SGT — Train and score the ranking baseline

We added the CPU TechJam-style factorization machine and its smoothed popularity comparison in `c91ecf4`. We kept the five reference inputs and fit duration buckets and vocabularies on standard train alone. Both methods ranked the same standard validation impressions, with test files kept sealed. The FM achieved **0.6671 GAUC** and **0.5358 nDCG@5**, versus **0.6387** and **0.5227** for smoothed popularity. The mean improved by **0.0207** (95% paired user-bootstrap interval **+0.0184 to +0.0232**). Epoch 7 was selected, and checkpoint replay reproduced all 124,909 validation predictions. **Superseded on 2027-01-02:** most of this gain is credit for knowing the feed tab, and the gain within one tab is 0.0088. Nine tests passed. Tab 4 was slightly lower on both scores, so the overall gain is a validation reference with surface variation. [Benchmark and results](../README.md#run-the-ranking-benchmark) · [Local run metrics](../runs/ranking-pure-v1/metrics.json)

## 2026-12-20 14:43 SGT — Serve the first empty-profile feed

Added `recsys feed` to reuse the existing training-only popularity run. The first request is a replay at the start of April 22, 2022. It returned 10 distinct videos with no shortfall, beginning with video IDs 3310, 2303, and 6921. All returned upload dates precede the request in this replay. The command validates the saved run inputs, applies catalog eligibility using training exposures and upload dates, and excludes explicitly future uploads. Eleven tests passed, including tie ordering, short feeds, and stale or malformed inputs. [Run the empty-profile feed](../README.md#request-an-empty-profile-feed)

## 2026-12-24 — Build the browser demo

We built the first local browser feed on `codex/browser-demo`, in a TikTok-style layout, using popularity and topic matching without any learned stage.

**Metadata.** The supplement supplies captions and category names. Its files are sorted by ID and Pure uses the lowest IDs, so `fetch-metadata` stops after video 7582 instead of downloading 6.9 GB. All 7,583 videos joined, and durations matched on all 7,263 videos that could be compared. There are 85 videos without a caption and 12 without a category. Category predictions below 0.5 probability are ignored, which leaves 49 videos with no topic.

**Topics.** A reviewed list of 68 topics with English and Chinese aliases maps typed phrases to category names. Unsupported phrases return no match. We have not yet measured match accuracy on a labeled phrase set.

**Feed.** Slots are split between declared topics, session history, and popularity. The empty-profile top 10 matches `recsys feed`. The bundle is precomputed, because the CLI feed rescans training on every request and takes about 20 seconds.

**Checks.** 25 tests passed. Chrome runs covered skip, typed interests, feedback, edit, clear, reload, and the end of the feed at desktop and phone sizes. They exposed a race where closing the interests panel right after an edit skipped the refresh, which is fixed.

**Open.** The slot mix and the "less" weight are hand-set and unevaluated. Renaming an interest, creator diversity, and the simulated cold-start comparison remain from the design. [Run the demo](../README.md#run-the-browser-demo) · [Design](design/optional_interests.md)

## 2026-12-24 12:50 SGT — Research how to improve the demo

We ran ten research passes on the browser demo before changing it further: three on design skills for the coding assistants, two hands-on audits in Chrome, and five on design references. We wanted to know what to fix first and whether any open-source skill is worth installing. The local report recommends finishing the page over redesigning it. [Local report](reports/demo_ui_and_agent_skills.md) · [Local notes](research/demo_ui/)

**Data bug found.** About 24 posters show a number such as "95333.0" as their title. The captions file leaves captions that contain a comma unquoted, so the caption splits in two, the duration lands in the cover-text column, and the caption is cut at the comma. `fetch-metadata` missed it because it compared durations only on rows where the caption file's duration parsed as a number. It is not fixed yet.

**Skills.** The recommendation is one text-only skill, Anthropic's `frontend-design`, copied into the repository at a fixed commit for both assistants. The independent evidence that design skills help is thin, and none of it covers refining an existing page. Nothing was installed.

**Open.** No recommended change has been applied to the page. The proposed order is the data fix, seven small visible defects, loading and error states, then optional polish, a wider color palette, and English captions.

## 2026-12-24 16:25 SGT — Apply the demo research

We carried out the research report's plan on `codex/browser-demo` in three commits.

**Skill installed (`01a4124`).** Anthropic's `frontend-design` skill is copied into `.claude/skills/` and `.agents/skills/` at upstream commit `41bbe19`, so Claude Code and Codex read the same text. It is two files, the instructions and the Apache-2.0 licence, with no scripts, hooks, or installer. We chose a reviewed copy over a marketplace install so that an upstream change cannot reach the assistants unread. `AGENTS.md` records how to use and update it.

**Caption bug fixed (`f7f7dbd`).** The earlier entry estimated 24 damaged captions. Reading the raw rows showed 35, in three shapes: 21 with the real duration in the cover-text column, 3 with that column empty, and 11 where a second comma pushed a third piece of caption into it. `fetch-metadata` now rejoins the pieces and reports both counts in its manifest. The 11 three-part captions may still miss words after a third comma, because the source file drops them. Three numeric cover texts ("32", "1", "57") are real and stay. The re-fetched metadata compares 7,284 durations with the catalog and finds 0 mismatches. The rebuilt bundle is `runs/demo-v2` (`d81ae66cba87`), and `runs/demo-v1` stays as the rollback.

**Page polished (`26e12de`).** The design is unchanged: text posters, dark page, one yellow accent. The card is now a grid, so the title can no longer run under the caption or buttons. The page reports a lost connection, retries, and resends held likes and long views. The feed ends on a card instead of a bare line. Each card shows its caption once, and the reason label opens a shorter Why panel. Poster colors come from 12 hues at 3 lightness steps, so topics in the same family no longer look alike.

**Checks.** The four test modules pass (26 tests) and `pyflakes` is clean. In headless Chrome: no overlap or clipping on 10 real cards plus a worst-case card at 16 window sizes from 320×480 to 2560×1440, 43 behaviour checks, an axe scan of six page states at two sizes with 0 violations, and at least 4.5:1 measured contrast for every label on all 36 poster colors. These are scripted checks on one machine. Nobody has used the page on a real phone or with a screen reader.

**Open decisions.** Undo for "Not for me" needs a new server event type. English captions need a translation step, which either sends captions to a hosted model or takes hours locally.

## 2026-12-27 — Add a way back to the demo's start screen

A viewer who entered the feed had no way back to the start screen without starting over as a new viewer. The name in the corner is now a home button, and the browser's Back and Forward buttons move between the start screen and the feed. Going back keeps the viewer's place, and an edit to interests refreshes the videos still waiting. The change was made on 2026-12-24. On 2026-12-27, 11 scripted checks in headless Chrome passed at each of a phone and a desktop size.

## 2026-12-27 20:49 SGT — Write the first formal report and research retrieval channels

**Report.** We wrote an 11-page LaTeX progress report covering the data, both baselines, the browser feed, the proposed retrieval design, and the limitations. Its charts and slice counts are regenerated from the saved runs by `make_figures.py`, which checks the input hashes and does not open the test files. The popularity recall, its interval, and all slices match the earlier results. Plotting daily volume showed that most of the fall in impressions happens inside the training window: from 278,800 on April 11 to about 20,000 by April 19. The first week holds 78% of training impressions, which gives another reason to test a recent-popularity baseline. [Report](reports/progress_report/report.pdf) · [Source](reports/progress_report/report.tex)

**Agreed for retrieval.** Item-to-item collaborative filtering (ItemCF) joins popularity and topic/content as a channel. User-to-user filtering is skipped, and exploration waits until after the main pipeline.

**Evidence on creator channels.** Followed creators would reach 1 of 39,132 validation long views. Same-creator videos the user had not already been shown would reach at most 356 (0.9%), because 5,661 of 6,510 creators have a single video. We recommend leaving both out for Pure and rechecking them on 27K.

**Two-tower research.** Published systems use two-tower models at both retrieval and pre-ranking, including Instagram Explore and Taobao Search. We found no published case of one identical trained model serving both, though several sources do not say.

**Open decision.** The proposal is one shared two-tower implementation with separate training per stage, and channels added one at a time within a fixed 100 candidates. `PROJECT_PLAN.md` is unchanged until that is approved.

## 2026-12-27 21:45 SGT — Set the candidate flow and build the filter stage

**Flow agreed.** Each retrieval channel returns about 100 videos. We merge and deduplicate them, filter, pre-rank everything left (expected to be 200–300), fine-rank 30, and show 10. This replaces the earlier limit of 100 retrieved videos, which was a starting guess. We dropped a separate cut before pre-ranking because channel scores are not comparable, and choosing from a mixed pool is the pre-ranker's job. Channel comparisons still use the same total pool for every setup. [Plan](project_plan.md#online-stages)

**Filter built.** `recsys.filtering` applies named hard rules in order and counts what each one hides. The rules so far are unavailable videos and videos already shown to the same user strictly before the request. `is_hate` has no rule of its own, because a video must be shown before it can be marked. KuaiRand has no report or block field. `benchmark-popularity --hide-seen` applies the filter, and the default run still reproduces the original predictions exactly.

**Result on standard validation (39,132 long views).**

| Pool size | No filter | Seen videos hidden | Difference (95% paired user bootstrap) |
| --- | ---: | ---: | ---: |
| 100 | 20.65% | 21.65% | +1.00 points (0.87 to 1.14) |
| 200 | 29.26% | 30.16% | +0.90 points (0.76 to 1.04) |
| 300 | 35.99% | 37.22% | +1.22 points (1.07 to 1.40) |

The filter skipped 24 videos per query on average while filling a pool of 300. It also hid 790 targets (2.0%) that users long-viewed on a repeat showing. The gain comes from the videos that moved into the freed slots. Later channels must use the same filter, so the baseline to beat is now 21.65% at 100.

**Checks.** All 30 tests pass, including hand-worked cases for rule order, refilling, short lists, and strictly earlier history. Runs: `runs/popularity-pool300-v1` and `runs/popularity-pool300-hide-seen-v1`, run on `codex/candidate-filter` just before this change was committed.

**Open.** Repeats of videos that were shown but not long-viewed still became long views 27.6% of the time, so a cooldown of about a day is worth testing against hiding them permanently.

## 2026-12-27 21:54 SGT — Compare retrieval channels at a fixed 100 videos

We added popularity, ItemCF, topic content, and a two-tower model one at a time on `codex/retrieval-channels`, always returning 100 videos. Settings and quotas were chosen on April 19–21 and scored once per run on validation. The full set reached **40.11% Recall@100**, against 21.65% for popularity.

**Fairness.** Leaving out videos the user was already shown lifts popularity from 20.65% to 21.65% with no personalization. Every run now does this, so no channel gets credit for it. The 8,473 hits equal the filter stage's own result at 100.

**What each step added.** ItemCF added 15.00 points (95% interval 14.51 to 15.47). Content added nothing after ItemCF. The two-tower added 3.46 (3.03 to 3.88), and 3.13 (2.69 to 3.55) with a second training seed. Removing ItemCF from the full set costs 0.99 points, so it mostly overlaps with the two-tower but still helps.

**Leak checks.** The ItemCF gain looked too large, so we tried to break it on the tuning days. It fell from 35.8% to 34.6% with history frozen before those days, and to 12.4% with another user's history. ItemCF also retrieves more videos that people were shown and did not long-view (20.9%, against 13.3% for popularity), so part of the gain is predicting what Kuaishou shows.

**Failed attempt.** The first full run used a learned default vector for people with no history and scored 25.60% on them, below popularity's 28.00%. Requests without history now go to popularity, as `AGENTS.md` requires. We found this on validation, but the rule existed before the run.

**Open.** This run started before the 200–300 pool was agreed, so it needs repeating at 200 and 300, where the quotas may differ. Also open: whether to drop content from this pool, and whether the lower recall on the most-exposed videos (82.03% to 72.84%) matters for the feed. [Results and command](../README.md#run-the-retrieval-benchmark) · [Run](../runs/retrieval-pure-v2/metrics.json) · [Second seed](../runs/retrieval-pure-v2-seed1/metrics.json) · [Run with the flaw](../runs/retrieval-pure-v1/metrics.json)

## 2026-12-27 21:54 SGT — Reorganize the repository by stage

We moved to one folder per stage, reusable modules, and documents in one place. The package now has `retrieval`, `filtering`, `ranking`, `serving`, and `demo` on top of shared `data`, `models`, and `evaluation` folders. The tests mirror it. Pre-ranking and re-ranking get folders when they have code.

**Two-tower reuse.** The model no longer knows which stage uses it. A stage passes in the training objective: retrieval picks a video from the whole catalog, and pre-ranking can learn from `long_view` labels and score only its candidates. Each stage trains its own copy. A fixture test trains it both ways and checks the gradients of both objectives.

**Documents.** Everything except `README.md`, `AGENTS.md`, and `CLAUDE.md` moved to `docs/`. We deleted three research notes about choosing and installing agent skills, because the skill is installed and the demo report keeps the conclusions.

**Checks.** Popularity, ranking, and all eleven retrieval setups were rerun on real data from the new layout. Every metric, prediction file, pool, and saved model weight equals the earlier run. The empty-profile feed is also unchanged.

## 2026-12-28 11:40 SGT — Count popularity over the last two days

Popularity should mean recent popularity. The earlier baseline added up all 14 training days equally and then stopped. It now counts long views from the last two days, moves forward with time, and shows each request only strictly earlier long views.

**Choosing the window.** On April 19–21, Recall@100 with seen videos hidden was 26.65% for one day, 26.81% for two, 26.35% for three, 24.80% for seven, and 22.47% for every earlier day. One and two days are nearly tied. We chose two.

**Result on validation.** **28.40%** (11,114 of 39,132), against 21.65% for the earlier version. A separately written script gave the same recall with and without seen videos.

**Why it matters.** Training long views fall from 92,839 on April 11 to 6,298 on April 21, so an equal count mostly describes the first days. Video 3310 led the old list with 4,646 long views, but had 2,078 of them on April 9 and 19 on April 21.

**What changes with it.** The feed uses the new list. Settings moved to `configs/popularity.yaml`, and `--k` and `--hide-seen` are gone. The retrieval comparison still uses the old popularity, so its gains are measured against a baseline that is too weak.

**Open.** Popularity now learns during the test week while ItemCF and the two-tower stop at the end of training. Decide whether to refresh them daily or freeze everything before comparing. [Command and results](../README.md#run-the-popularity-benchmark) · [Run](../runs/popularity-recent-v1/metrics.json)

## 2026-12-28 — Publish the planning documents without personal details

The plan, this journal, the playbook, the designs, and the research notes are in the repository again, because review and planning agents that run on GitHub need them. We first removed personal details about the author and other people, local paths, and session IDs. Commit IDs in this journal refer to the current history.

## 2026-12-28 21:15 SGT — Test and tune the pull request reviewer

An agent now reviews each pull request on GitHub. Its first two reviews of project code gave false alarms. For pull request 1 it was told to use a test command that branch does not support. For pull request 2 it blamed an old branch for removing a rule that had only been added to `main` later.

We built 13 cases with known answers from pull requests 1, 2, 3, 5, and 6: six good changes and seven with a planted mistake that the existing tests miss, such as validation labels leaking into a baseline. We ran the reviewer on a laptop with the model it uses on GitHub, three times per case. The first seven cases guided the changes, and the other six were new.

| Reviewer | Passed good changes | Caught planted mistakes |
|---|---|---|
| Before, first seven cases | 7 of 9 | 11 of 12, one run gave no report |
| After, all 13 cases | 18 of 18 | 20 of 21, one run timed out |

The reviewer now judges only what merging would change, confirms a problem before blocking, and keeps its verdict consistent with its findings. Removing a project rule without saying so blocks a merge. The timed-out case passed when rerun.

**Limits.** One of the two earlier false alarms came from the laptop setup, which refused commands that GitHub allows. An intermediate version also got every new case right, so these cases do not show that the last wording changes helped. The planted mistakes were small and written by the same assistant, so real ones may be harder to spot. [Reviewer](../.github/workflows/agent-review.yml)

## 2026-12-29 23:10 SGT — Rebuild the retrieval stage

ItemCF is now a SciPy sparse product. The two-tower is in PyTorch, with a four-layer transformer over the last 256 long views and exact FAISS search. All hiding happens in the filter stage: a skipped video returns after 24 hours, while long-viewed and "not interested" videos stay hidden. Each channel hands over 150 videos.

**Result on validation** (39,132 long views). All channels reach 40.00% Recall@100, and the pool for pre-ranking holds 60.53%. The popularity channel in this comparison still counts all of training, so ItemCF's gain is measured against a weak baseline. [Results](../README.md)

## 2026-12-31 17:45 SGT — Build MMR, DPP and SSD and compare them offline

The three re-rankers share one interface and pick 10 from the same 30 scored videos. The fine ranker is not built, so the two-tower supplies the scores.

**Result on validation** (39,132 requests, one seed, run `re-ranking-v2`). At equal variety they are nearly tied. DPP leads MMR by 0.01 to 0.07 points of Recall@10, and every 95% interval includes zero. MMR is the simplest and fastest, so it is the recommended start, but the choice is open.

**Limits.** Similarity weights and the SSD window were set by hand. Recall only credits videos that were shown, so it measures what variety costs and not whether viewers like it. Rerun this once the real ranker exists.

## 2027-01-02 13:33 SGT — Judge rankers within one user and one tab

**Why.** Part of the factorization machine's lead over popularity was credit for knowing the feed tab, which popularity never saw. About 40% of validation users saw several tabs, and the long-view rate on the five largest runs from 3.5% to 46%.

**Decision.** Keep the popularity formula. Compute GAUC and nDCG@5 for each user and tab, and let that mean pick the epoch and the winning model. Keep per-user numbers to compare with TechJam, and use tab-aware popularity as the comparator there.

**Result on validation** (seed 0, epoch 7 under either grouping, run `ranking-pure-v3`).

| Lists | Comparator | Gain in the mean | 95% interval |
| --- | --- | ---: | ---: |
| User and tab | Popularity, either version | **+0.0088** | 0.0063 to 0.0112 |
| User | Tab-aware popularity | +0.0080 | 0.0057 to 0.0103 |
| User | Smoothed popularity (earlier claim) | +0.0207 | 0.0184 to 0.0232 |

The model still beats popularity, by less than half of what we first reported. Popularity has the higher GAUC on tab 4, on videos of 18 to 30 seconds, and on videos up to 7 seconds. No intervals were computed for those slices.

**Open.** The promotion check in pull request 16 still uses the per-user mean and needs the same change.

## 2027-01-02 18:31 SGT — Train LightGBM rankers, which do not beat the factorization machine

**Built.** Gradient-boosted trees on 28 inputs: the tab and hour, video details, and counts of earlier long views for the video, its creator, and the person. Two objectives share the inputs and the same 20 tuning tries on April 19-21: `binary` predicts a long view, and `lambdarank` learns an order. Code `f2fe921`, run `lightgbm-pure-v1`.

**A leak, found before any result was reported.** When history updated after every showing, a person's long-view rate fell with each skip and jumped after a long view, so the lowest rate in a list marked the answer. Ranking by lowest rate first had a GAUC of 0.83. Every list now shares one snapshot, and a test guards it. Any later ranker that reads watch history needs the same rule.

**Result on validation** (user-and-tab lists, mean of three seeds).

| Model | GAUC | nDCG@5 | Mean |
| --- | ---: | ---: | ---: |
| Popularity | 0.5998 | 0.4186 | 0.5092 |
| LightGBM `lambdarank` | 0.6042 | 0.4203 | 0.5123 |
| LightGBM `binary` | 0.6063 | 0.4206 | 0.5135 |
| Factorization machine | **0.6140** | **0.4221** | **0.5180** |

All six intervals against the factorization machine are below zero. Removing personal history costs `binary` 0.0041 (0.0021 to 0.0061). The factorization machine chose its epoch on validation, which favours it a little.

**Decision.** Keep LightGBM as one of the rankers. The factorization machine stays the score to beat.

## 2027-01-02 18:43 SGT — Rename vague files and add an architecture guide

Files such as `benchmark.py` and `features.py` are now named after what they hold, like `light_gbm.py` and `merge_channels.py`. Folders and commands are unchanged. [architecture.md](architecture.md) describes every file, and a test fails when it misses one. Older entries keep the old names.
