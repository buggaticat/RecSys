# Short-video feed with optional interests

## Product behavior

A viewer can open the feed immediately with **Continue without interests** or start with **Add interests**. Both paths reach the same top-10 feed. The interest editor stays available from the feed. A viewer can add, rename, remove, or clear preferences and ask for more or less of a topic. A skipped prompt means the system has no declared interests. Clearing interests removes their contribution to the next feed request, which can still use available viewing history.

With a history, the app learns from signals such as long views and likes. Explicit topics provide a direct way to steer the feed as interests change. The app shows short reasons based on the sources that actually contributed a result, such as “Matches Basketball,” “Similar to videos you watched,” or “Popular in this catalog.”

## What existing systems show

| System | Documented behavior | Decision for RecSys |
| --- | --- | --- |
| TikTok | Describes an initial feed informed by selected interest categories, or by popularity when users skip category selection. Early interactions refine the feed. [TikTok on starting the For You feed](https://newsroom.tiktok.com/how-tiktok-recommends-videos-for-you?lang=en) | Give skip an immediate feed and let both paths build a viewing history. |
| Netflix | Makes selecting liked titles optional. Viewers who skip get a varied set of popular titles. Subsequent engagement carries more weight over time. [Netflix on starting recommendations](https://help.netflix.com/en/node/100639) | Start the general feed with popular videos across available topics. Let observed behavior gradually influence ranking. |
| Instagram | Lets viewers shape topics through Your Algorithm alongside signals from what they watch and how they interact. [Meta on Instagram recommendations](https://about.fb.com/news/2026/12/introducing-reeltalk-jimmy-rees-asks-what-shapes-your-instagram-algorithms/) | Keep explicit topic controls available after onboarding and reflect edits immediately. |
| MovieLens research | Studied preferences over groups of items as a way to reduce the work of onboarding. Researchers used offline simulation and a user study. [GroupLens onboarding study](https://www.grouplens.org/blog/onboarding-new-users-in-recommender-systems/) | Ask for as little input as the viewer wants to provide and use broad catalog topics as the first matching vocabulary. |

## One feed with four input states

| Declared interests | Usable viewing history | First source of candidates | How recommendations adapt |
| --- | --- | --- | --- |
| Empty | Empty | Eligible popular videos | Spread the feed across topics and creators where the catalog supports it. |
| Present | Empty | Videos matching confirmed more topics, plus popular videos | Apply more and less preferences and fill gaps from eligible popularity. |
| Empty | Present | Videos related to past long views, plus popular videos | Start with the topics of recent long views. Add learned history retrieval after the baseline is measured. |
| Present | Present | Declared topics, history, and popularity | Blend the sources within the same candidate budget. Apply the saved topic preferences on every new request. |

A preference such as **less basketball** can affect ranking even when the viewer has zero **more** topics. With missing history, an empty profile, unusable topic matches, or a source failure, eligible popularity supplies the candidate floor. With fewer than 10 eligible videos, return what is available and record the shortage.

## End-to-end architecture

```mermaid
flowchart LR
    A[Open local app] --> B{Add interests or continue}
    B -->|Add| C[Resolve text and confirm topics]
    B -->|Continue| D[Request feed]
    C -->|Save profile| D
    D --> E[Load optional preferences and earlier history]
    P[Versioned catalog, popularity and topic index] --> F[Retrieve and merge eligible candidates]
    E --> F
    F --> P1[Two-tower pre-ranking]
    P1 --> R1[Long-view ranking]
    R1 --> G[Re-rank and explain top 10]
    G --> H[Show feed]
    H -->|Feedback| I[Record exposures and responses]
    I -->|Past events| E
    H -->|Edit or clear| C
```

Use one CPU-first Python application on Windows. Keep dataset preparation and replay in the existing CLI. Add a small FastAPI app with an original browser interface and SQLite for local session data. The API and offline evaluator call the same recommendation function, which takes a catalog bundle, optional confirmed interests, available history, and the request time. This lets us exercise the same behavior in a terminal fixture, a replay, and the browser. [FastAPI static files](https://fastapi.tiangolo.com/tutorial/static-files/) · [Python SQLite documentation](https://docs.python.org/3/library/sqlite3.html) · [Google Rules of ML](https://developers.google.com/machine-learning/guides/rules-of-ml)

### Offline data and artifacts

- **Approved data.** Use the existing chronological KuaiRand-Pure partitions. Build global popularity from standard training long-view counts. Join the publisher's category supplement to the Pure catalog and audit the release-specific IDs, coverage, confidence, and missing labels. Use the same point-in-time eligibility rule in both onboarding paths. [KuaiRand source data](https://kuairand.com/) · [Category and caption documentation](https://github.com/chongminggao/KuaiRand#additional-video-level-metadata-supplementary-files)
- **Serving bundle.** Save the dataset manifest and code revision, popularity counts, eligible catalog fields, topic taxonomy and aliases, and versioned model and index when introduced. Each feed request records the bundle version used. Keep the previous compatible bundle available for replay and rollback.
- **Demo feedback.** Keep browser interactions in a local event store with a demo session ID. The UI uses caption and metadata cards with a distinct demo feedback action. Store when a result is shown and when feedback occurs, along with the request and video IDs. KuaiRand outcomes remain the source of labels for the offline benchmark.

### Request and preference flow

1. **Start a session.** An empty local profile can request a feed immediately. A session ID links later feedback and optional edits. Choosing continue leaves the active topic list empty.
2. **Confirm a topic when the viewer chooses to.** The viewer types a phrase such as “basketball drills.” Resolve it against versioned catalog aliases, present suggested topics, and save only the chosen mapping. Keep a viewer-friendly label and store its confirmed topic IDs and more or less direction. Ambiguous input can be clarified or skipped in one step.
3. **Retrieve and score.** Fetch globally popular candidates, add topic matches if there are confirmed more topics, and add history candidates when the viewer has an earlier usable signal. Merge and deduplicate by video ID. Apply eligibility, keep a shared top-100 limit, and fill underused source slots from eligible popularity. For the first version, use popularity within each source and a bounded adjustment for a less topic. Apply creator diversity and return ten cards when possible. Use stable ordering for tied scores.
4. **Apply edits on the next request.** Save edits atomically under a new preference revision. Resolve overlapping instructions for the same topic by the latest explicit edit. Clearing the active list resets the explicit topic adjustment. A feed response and its event records carry the preference revision and bundle ID so replay can reconstruct the scoring inputs. If feeds are cached later, key the cache by session, preference revision, history snapshot, and bundle so an edit takes effect on the next request.
5. **Use feedback over time.** When a viewer marks interest or completes a simulated watch event, update the session history for subsequent requests. First use a small recent history of positive item topics, then compare with the learned retrieval and ranking models from the existing roadmap. A viewer can add or remove interests at any stage.

| Proposed local API | Contract |
| --- | --- |
| `POST /sessions` | Create or restore an empty or existing local profile. |
| `POST /topics/resolve` | Return catalog topic suggestions for a phrase, or an unmatched result. |
| `PUT /interests` | Replace the session's confirmed interests. An empty list clears them. Return the saved preference revision. |
| `GET /feed` | Return eligible cards and reasons for the current session, including an empty or brand-new profile. |
| `POST /events` | Record a shown card or subsequent feedback once per event ID for that session. |

## Evaluation and acceptance

| Check | How to run it | Evidence to keep |
| --- | --- | --- |
| Feed without interests | Replay new and returning sessions that provide no topics. Add an earlier positive event before the returning request. | Cold feed fills from eligible popularity. The returning feed can use history. Retrying the same fixture gives the same result. |
| Feed with interests | Replay confirm, more, less, edit, and clear on fixtures with catalog support. Include ambiguous text, a topic with zero eligible candidates, and a less-only profile. | Expected topic moves in the intended direction on fixed cases. Clearing removes the explicit contribution on the next request. Eligibility and fill behavior hold across paths. |
| Offline recommendation quality | For each fixed later validation query, compare global popularity with topic plus popularity while hiding history from both scorers. Derive the topic profile from a strictly earlier standard prefix and report unavailable profiles. In a warm replay, compare history plus popularity with history plus topics plus popularity. Use the same eligible catalog and candidate budget. | Paired Recall@100 and uncertainty, user and item coverage, counts by history and prior item exposure, plus topic match and fallback rates. Report the overall comparison and results among profiles with usable topics. |
| Real onboarding behavior | Use manual browser walkthroughs for both routes. If a live study is later available, randomly vary how the optional prompt is offered and preserve skip in every group. Compare by assigned group. | Time to first usable feed, completion and skip rates, reasons that match the actual result, and whether feedback improves subsequent pages. |

KuaiRand records videos shown and observed responses. We use those observations to simulate onboarding and check whether topics from earlier interactions help recover later observed long views. Hand-labeled phrases and browser walkthroughs test actual text entry and editing. The existing standard-versus-randomized ranker experiment still measures how ranking changes transfer across the two exposure policies. [KuaiRand study design](https://arxiv.org/html/2208.08696#S3.SS2) · [Preference elicitation evaluation research](https://arxiv.org/abs/2409.17436)

## Implementation order

| Increment | What we build | Exit check |
| --- | --- | --- |
| 1. Reproduce the default feed | Use the existing splits. Audit the standard data, fit train-only popularity, and implement exact Recall@100 and a top-10 response on an empty profile. | One CLI run produces a real score and saves its config, candidate coverage, and split fingerprint. |
| 2. Add the optional topic path | Join the metadata supplement, resolve phrases, and pass a nullable or empty topic list through the same recommendation function. | Both no-input and typed-input requests return eligible feeds. Topic edits and unknown inputs pass fixed replay cases. |
| 3. Ship a local browser demo | Expose both onboarding choices, the feed, the interest editor, and local demo feedback. Add history-based topic candidates after a first feedback event. | Starting from a fresh session, skip or save a topic, see a feed, give feedback, edit or clear preferences, and see the next feed. Save both replay traces. |
| 4. Measure and compare | Run the simulated onboarding and history comparisons. Reproduce the TechJam ranking reference and keep the exposure-shift analysis in its planned evaluation. | A report includes paired recall deltas, baseline metrics, fallback and match rates, and limitations of the evidence. |
| 5. Add the four-stage recommendation stack | Connect HNSW retrieval, two-tower pre-ranking, long-view ranking, and list re-ranking in that order. Keep input optional through serving and replay. | Both journeys pass with the chosen bundle. Publish batch/API parity and stage latency, and retain the previous compatible bundle. |

Start with the existing split command and tests in the [Windows setup instructions](../../README.md#prepare-the-phase-1-dataset). The first new code increment is the popularity scorer and fixed validation run. Increment 3 delivers both browser routes. The [full recommendation pipeline](../project_plan.md#end-to-end-pipeline) defines the stages that the local feed subsequently runs.
