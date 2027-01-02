# KuaiRand-Pure exploratory data analysis

**20 December 2026 · Phase 1 · Prepared data `kuairand-pure-v1`**

The [executed notebook](../../notebooks/kuairand_pure_eda.ipynb) analyzes all **1,266,021 standard training and validation impressions**. It includes the code, five charts, and tables behind this report. Test counts below come from the split manifest. Both test CSVs remained unopened.

## What we found

- **Global popularity is a reference for the empty-profile feed.** It recovered **8,081 of 39,132** observed long-view targets, or **20.65% Recall@100**. Every hit was on a video with more than 100 training impressions. This gives us a concrete gap to measure when we add retrieval candidates.
- **The clearest cold-start test is the user side.** There are 422 validation users absent from training, and 271 of them contributed 718 positive queries. Only seven positive queries target a video with zero training impressions.
- **Long view gives us enough positive examples and depends on duration and surface.** It occurred on 33.66% of training impressions. Likes occurred on 1.87% and capture some behavior outside long views. Duration and tab slices belong in the ranking evaluation.
- **Catalog metadata joins cleanly, and local topic tags are numeric IDs.** We can use the IDs to group videos and simulate onboarding. The local data contains no typed interests or semantic label lookup for those tags.
- **The event-date and epoch fields disagree on some records.** The split follows the released event date. Forty-seven validation impressions have an epoch timestamp at or before the latest training epoch. We need a documented timestamp rule before building recency and sequential features.

## 1. What the dataset measures

An impression is one opportunity for a user to see or interact with a video that the logging system selected. A zero label records no observed long view on that impression. An arbitrary unshown video has unknown feedback. The Pure variant restricts the standard logs to the experiment’s video pool, so a sparse or empty history here can reflect what the release retained. The separate randomized log records intervention exposures. [KuaiRand documentation and field definitions](https://kuairand.com/) · [Official release](https://zenodo.org/records/10439422)

| Split | Configured dates in 2022 | Impressions | Users | Videos | Long views | Used here |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Standard train | Apr 8–21 | 1,141,112 | 26,210 | 7,538 | 384,121 | Fit-time profile and data checks |
| Standard validation | Apr 22–28 | 124,909 | 22,377 | 5,951 | 39,132 | Development diagnostics and baseline slices |
| Standard test | Apr 29–May 8 | 170,588 | 23,875 | 5,982 | 53,471 | Manifest only |
| Randomized test | Apr 29–May 8 | 897,721 | 26,907 | 7,405 | 77,541 | Manifest only |

The configured training window starts April 8 and the first observed rows are April 9. The notebook checked actual row, user, video, and positive counts against the manifest. Both development logs contain standard exposures only. The event dates are disjoint, and impression IDs are unique within each split and across the boundary. Both splits have zero missing log cells and zero non-binary cells across the eight audited binary signals. The split builder excluded 288,338 randomized impressions dated before the test window.

## 2. Data quality and time

| Audit check | Train | Validation |
| --- | ---: | ---: |
| Released event date differs from epoch date in UTC+8 | 9,210 | 1,170 |
| Extra rows with all raw fields equal | 15,609 | 2,518 |
| Extra rows with the same user, video, and millisecond | 16,580 | 2,716 |
| Extra impressions on repeated user–video pairs | 48,362 | 3,572 |
| Nonpositive logged duration | 24,076 | 2,107 |
| Zero play time | 158,458 | 14,609 |
| Play time exceeds positive duration | 173,807 | 17,227 |

**Time.** The training epoch range ends on April 21 at 23:52:08.855 UTC+8. The earliest validation epoch is April 21 at 22:52:47.170 UTC+8, although the released validation dates start April 22. In total, 188 validation rows fall before local midnight and 47 are at or before the latest training epoch. The baseline uses the released date and the exact replay rules it was built with. Before training sequence models, verify the dating convention and check in a fixture that each feature precedes its prediction under the chosen clock.

**Repeats.** Same-pair impressions can represent repeated recommendations. Even identical raw records remain in the official replay until their source semantics are understood. An evaluation-only sensitivity check kept the first record per exact raw-field match and reused the saved candidates. This removed 235 positive queries and yielded 8,063 hits out of 38,897 queries (**20.73%**), compared with 20.65% in the official run.

**Watch time.** The median comparable training impression had a 72.27-second video and 5.12 seconds of play time. Play time exceeded duration on 173,807 of 1,117,036 positive-duration training impressions. A capped watch fraction should be explicit about how it handles these records, and missing or invalid durations need their own bucket.

## 3. Engagement and feed drift

| Signal | Train positives | Train rate | Validation positives | Validation rate |
| --- | ---: | ---: | ---: | ---: |
| Long view | 384,121 | 33.66% | 39,132 | 31.33% |
| Click or valid play | 528,845 | 46.34% | 55,438 | 44.38% |
| Like | 21,312 | 1.87% | 2,245 | 1.80% |
| Profile entry | 28,974 | 2.54% | 2,430 | 1.95% |
| Comment | 2,930 | 0.26% | 291 | 0.23% |
| Follow | 1,149 | 0.10% | 163 | 0.13% |
| Forward | 1,136 | 0.10% | 97 | 0.08% |
| Hate | 480 | 0.04% | 78 | 0.06% |

Long view is a dense first target. **67.63%** of liked training impressions were also long views, and **3.75%** of training long views received a like. A separate like prediction head would give the model a chance to learn from that overlap and the liked impressions with shorter watch times. Its value needs a comparison against a long-view-only model. Click is a click or valid play depending on the interface, so a pooled click target would combine different behaviors. [KuaiRand feedback definitions](https://kuairand.com/)

Long view approximates completion on shorter videos. For videos longer than 18 seconds, the documented threshold is 18 seconds watched. In validation, videos over two minutes had a **29.44% long-view rate** and a **4.84% completion rate** across 39,692 impressions. Videos up to seven seconds had a **43.76% long-view rate** and **39.28% completion** across 1,026 impressions. The released label disagrees with a direct threshold reconstruction on **2,688 of 1,117,036** comparable training rows and **317 of 122,802** comparable validation rows. All of those disagreements are released positives below the documented threshold. The duration checks also found 166 validation long-view targets with zero logged duration. Keep the released label for benchmark continuity and track duration-bucket metrics. [KuaiRand long-view definition](https://kuairand.com/)

Validation also has lower daily volume and engagement. Median observed daily impressions fell from **58,892** to **14,911**. Tab 1 represented **74.19%** of validation impressions and its long-view rate fell from **38.61%** to **35.62%**. Tab 4's validation rate was **45.88%**, while tab 0's was **3.48%**. Both the mix of surfaces and the rates within them varied. The reason for the shift cannot be identified from these counts. A pooled ranking score should come with results on the largest surfaces and positive counts on small ones.

## 4. Why the popularity baseline misses

The official score uses one query per validation long view. Each query asks whether the logged video appears in the first 100 candidates. The notebook verified hashes for training, validation and catalog inputs, matched all validation targets to the prediction file, and reproduced **20.65% Recall@100**. Each target was eligible and every query received 100 candidates. A fixed-seed, 2,000-replicate user bootstrap gives an overall **95% interval of 20.24%–21.08%**. This interval reflects validation user sampling and holds the time window and catalog fixed.

| Training impressions for target video | Validation long-view queries | Hits | Recall@100 |
| --- | ---: | ---: | ---: |
| 0 | 7 | 0 | 0.00% |
| 1–5 | 52 | 0 | 0.00% |
| 6–20 | 700 | 0 | 0.00% |
| 21–100 | 4,579 | 0 | 0.00% |
| 101+ | 33,794 | 8,081 | 23.91% |

The 5,338 targets on videos with 100 or fewer training impressions accounted for **17.19% of misses**. The remaining **82.81% of misses** came from videos with more than 100 training impressions. Retrieval can therefore improve by surfacing underexposed videos and by choosing more relevant candidates within the relatively well-exposed catalog. A novelty-only strategy would address a minority of the observed misses.

The top 100 videos by training long-view count received **20.68% of training impressions** and **27.57% of training long views**. Exposure and long-view counts had a **0.890 Spearman rank correlation** across videos with training exposure. There was also turnover. Only 52 of the top 100 appeared in both halves of the configured training window, with six observed dates in the first half and seven in the second. Counts combine exposure volume and the chance of a positive outcome given exposure. This supports testing a recent-count baseline and a smoothed rate baseline on the same validation queries. Their performance remains to be measured.

| Training impressions for user | Validation long-view queries | Hits | Recall@100 |
| --- | ---: | ---: | ---: |
| 0 | 718 | 228 | 31.75% |
| 1–5 | 1,686 | 392 | 23.25% |
| 6–20 | 6,558 | 1,585 | 24.17% |
| 21–100 | 24,512 | 5,066 | 20.67% |
| 101+ | 5,658 | 810 | 14.32% |

The no-training-history group had **31.75% recall** with a **27.82%–35.64%** user-bootstrap interval. Users with some training history had **20.44% recall** with a **20.03%–20.88%** interval. The same global popularity rule applied across cohorts. These differences describe which videos the logging system showed and which ones became positive targets in each cohort. They motivate measuring the benefit of personalization separately for sparse and rich histories. Only **623** validation positive queries were on user–video pairs already seen in training.

## 5. What the data supports for optional interests

Every training and validation impression joined to the basic video catalog and user feature table. The catalog has **7,583 videos**. The bundled tag field provides at least one numeric category on **7,487 (98.73%)**, with **46 distinct numeric IDs** and **1,791 videos** carrying multiple IDs. Numeric categories cover **38,851 of 39,132 (99.28%)** validation positive targets. The largest tag covers 1,446 videos, so future topic-level comparisons should give both query-weighted results and support by topic.

The local archive has no supplemental captions or named category files in the raw tree. The publishers document a separate release with captions and category names. Before building text vectors, check the ID mapping and semantic coverage against the Pure catalog, including the language match with the intended viewer inputs. The current tag IDs can be used to simulate a viewer selecting a category, but support for free-text matching needs those additional checks. [Supplemental metadata documentation](https://kuairand.com/#additional-video-level-metadata-supplementary-files) · [Supplemental release](https://zenodo.org/records/18159199)

The video-statistics table covers the catalog IDs. Its published engagement aggregates span a month, so they may incorporate outcomes after a development impression. Use training-only or point-in-time aggregates for model features. Use uploaded-at and historical visibility evidence when checking availability and treat the “visible now” field as a snapshot. [KuaiRand video-feature descriptions](https://kuairand.com/)

## 6. Proposed follow-up experiments

| Question | Comparison | What would make the result informative |
| --- | --- | --- |
| Can the no-interest feed beat global counts? | Train-only global count, recent count, and a smoothed long-view rate on the same eligible catalog | Query-weighted Recall@100, user-bootstrap differences, and the 0–100 exposure slice |
| Do optional interests add value with little logged history? | Global popularity vs category-conditioned candidates with the same empty or short histories | Infer simulated topics from observations before the evaluation target. Keep test files sealed. Report topic support and show coverage separately for actual text inputs when available |
| Does ranking benefit from likes? | Long-view-only vs long-view-plus-like with matched splits, shared impressions, and features available at scoring time | GAUC and nDCG@5 with the project protocol, plus engagement slices by duration and major tab |
| Are time-dependent features safe to use? | Audit same-day clock disagreements and cross-boundary cases before building recency features | Document the as-of rule, rerun feature-time assertions, and report the impact of any changed split on benchmark comparability |

The standard log reflects the exposure policy that collected it. Recall@100 describes recovery of a logged positive, and the report cannot measure viewer satisfaction or online lift. The seven zero-training-exposure targets provide too little support for a stable item cold-start claim.

## Reproduce the analysis

Open [the notebook](../../notebooks/kuairand_pure_eda.ipynb) in VS Code and choose a Python kernel with pandas, NumPy, Matplotlib and IPython. Use the [repository commands](../../README.md#explore-kuairand-pure) to prepare the inputs and recreate the existing baseline if needed. Choose **Run All**. The reference execution used Python 3.13.9. All outputs come from the full development files. The report uses the existing popularity predictions and changes neither the model nor the split.
