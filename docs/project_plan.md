# Short-video recommendations with editable interests

Build a short-video feed that works immediately with or without typed interests. Viewers can choose to add or edit topics whenever they wish. The first product experiment asks whether optional stated interests can improve recommendations for viewers with little or no usable watch history. The ranking experiment asks whether improvements learned from standard impressions carry over to randomly exposed videos.

The [research reading list](research/reading_list.md) gives five papers per area and the implementation decisions to take from them.

## What a strong result looks like

The bar is a reproducible experiment with a clear decision, a strong baseline, and a report that shows where the result holds.

## What we will build

Build a short-video recommender with HNSW retrieval, two-tower pre-ranking, fine ranking, and list re-ranking. A viewer can start with a general feed or enter confirmed topics and ask to see more or less of each. Both paths can learn from earlier viewing history. Train on standard impressions and evaluate learned models on both exposure policies. Audit long-view ranking by video duration because the dataset uses a duration-dependent label. [KuaiRand dataset](https://kuairand.com/)

### Dataset scope

- **KuaiRand-27K is the scale target.** It contains about 322 million standard impressions across 27,285 users and 32 million observed video IDs. The expanded release is about 46 GB. Its broader histories and catalog support tests of sequential retrieval and search at scale.
- **KuaiRand-Pure is the first local benchmark.** Its roughly 7,600-item pool supports exact Recall@100 and comparison with the TechJam reference. Keep the Pure and 27K results labeled separately because the histories and candidate pools differ.
- **Randomized evaluation has the same scope in both versions.** The roughly 1.19 million randomized impressions come from the same small item pool. Use the broader 27K standard logs for the larger retrieval experiment and keep the randomized exposure test separate. The release contains logs and metadata. Captions are available as a supplement. [KuaiRand release comparison](https://kuairand.com/) · [Caption supplement](https://zenodo.org/records/18159199)

TikTok TechJam 2026 used KuaiRand-Pure for logged-impression ranking with `long_view`, GAUC, and nDCG@5. A public repository already implements two-stage KuaiRand retrieval and click ranking tested on the random log. Our experiment focuses on whether a controlled change to the training objective transfers across policies, including for videos with little prior exposure. [TechJam benchmark brief, mirrored on GitHub](https://github.com/TimSeah/TikTokTechJam2026/blob/main/docs/problem_statement.md#24-available-resources--data) · [Public two-stage recommender](https://github.com/azxav/recsys_kuirand)

## Recommendations from typed interests

Interests are an optional input. A new viewer who skips starts with eligible popularity, and an existing viewer who skips can receive history-based recommendations. Build and test both browser journeys before adding trained models. The full request flow, evaluation, and execution order are in the [optional interests system design](design/optional_interests.md).

### What existing products do

| Product | Publicly documented behavior | Design choice for RecSys |
| --- | --- | --- |
| Instagram Your Algorithm | Shows inferred interests and accepts topic feedback to adjust recommendations. Its Reels launch described typing topics to see more or less of. [Meta overview](https://about.fb.com/news/2026/12/introducing-reeltalk-jimmy-rees-asks-what-shapes-your-instagram-algorithms/) · [Launch coverage](https://www.techradar.com/computing/social-media/instagram-just-gave-users-algorithm-control-and-this-could-change-the-face-of-social-media) | Give users an editable interest list and apply changes to the next recommendation request. |
| TikTok Manage Topics | Adjusts how frequently topics appear in the For You feed. [TikTok product announcement](https://newsroom.tiktok.com/more-ways-to-discover-new-content-and-creators-you-love?lang=en) | Treat more and less as soft preferences. Keep enough eligible candidates to fill the feed. |
| Spotify Prompted Playlist | Uses an editable text prompt alongside listening history to generate a playlist and explains individual picks. [Spotify product announcement](https://newsroom.spotify.com/2026-02-23/prompted-playlist-prompts-to-try/) | Let viewers use their own wording and show which confirmed topic contributed to a recommendation. |

Research on conversational and language-based recommendation provides experiments on eliciting preferences from users with little interaction history. Our first benchmark compares explicit topic signals against popularity on the same KuaiRand catalog. [Christakopoulou et al., Towards Conversational Recommender Systems](https://research.google/pubs/towards-conversational-recommender-systems/) · [Language-based preferences in near cold-start recommendation](https://research.google/pubs/large-language-models-are-competitive-near-cold-start-recommenders-for-language-and-item-based-preferences/)

### First version

1. **Build the topic index from KuaiRand-Pure.** Join the authors' category supplement through `final_video_id` to the eligible Pure catalog by `video_id`. Validate key coverage and cardinality and spot-check known videos. Record missing labels and confidence by topic and retain a fallback for videos without usable metadata. Start with categories and a small, versioned English-to-Chinese alias list. Use captions or multilingual text embeddings as a follow-up if the first version misses common phrases. [KuaiRand category and caption documentation](https://github.com/chongminggao/KuaiRand#additional-video-level-metadata-supplementary-files)
2. **Resolve text to editable interests.** A viewer types something like “basketball drills” and sees the closest supported topics to confirm. Save the phrase as the name of the viewer's interest, along with one or more confirmed catalog topic IDs and a more or less preference. Let the viewer rename, edit, or remove it. An ambiguous or unsupported phrase gets suggestions or a clear unmatched state.
3. **Retrieve matching videos before ranking.** For a viewer with no history, retrieve from confirmed more topics and rank eligible matches by training long-view counts. Balance across chosen topics when several have results. Allow zero-count videos to enter through topic metadata and keep the same catalog eligibility rules as global popularity. Fill remaining slots with eligible popular videos and apply a bounded downweight for less topics. A profile with no active preferences uses the baseline. Resolve conflicts on the same topic through the viewer's latest edit.
4. **Blend with history as it becomes available.** Give topic candidates space alongside popularity and HNSW history candidates within the same top-100 budget. Measure the change from explicit preferences before adding them to model training. The local top-10 demo uses an original interest editor and brief reasons such as “Matches Basketball.” Record the topic-index version with the model bundle and replay saved requests before promotion.

### How we will evaluate it

- **Text matching.** Hand-label a small set of English and Chinese phrases with expected catalog topics, including paraphrases, ambiguous phrases, and out-of-catalog requests. Report match accuracy on supported phrases and how often unknown phrases are correctly left unmatched.
- **Cold-start replay.** KuaiRand logs impressions and outcomes. For simulated onboarding, derive topic IDs from a small, strictly earlier slice of each viewer's standard interactions and hide their viewing history and learned user embedding from the cold-start rankers. Evaluate on later standard validation queries, with previously watched videos reported separately. Compare global popularity and topic-aware popularity on the same queries, eligible catalog, and candidate budget. Record the share of viewers for whom the simulation can form a usable topic profile. Later, compare history-only with history plus topics under the same protocol.
- **Quality and control.** Report paired Recall@100 and its uncertainty, metadata coverage, unknown-topic and fallback rates, and results by user-history size and prior item exposure. Measure the top-10 topic mix on fixed demonstration requests before and after a more, less, or remove edit. Use the same saved requests to check that edits take effect on the next request and that a topic without eligible videos still returns an eligible list. Real typed inputs demonstrate the product behavior. The offline replay estimates quality for simulated onboarding profiles.

## End-to-end pipeline

The request path is **retrieval → pre-ranking → ranking → re-ranking**. Eligibility rules, optional interests, and viewing history support the request around those four stages. This is the same division of work described in Instagram Explore's engineering writeup. The models and candidate counts below are RecSys design choices. [Instagram Explore engineering](https://engineering.fb.com/2023/08/09/ml-applications/scaling-instagram-explore-recommendations-system/)

```mermaid
flowchart LR
    A[Optional interests and viewing history] --> B[Retrieval]
    B --> C[Two-tower pre-ranking]
    C --> D[Long-view ranking]
    D --> E[Re-ranking]
    E --> F[Serve top 10]
    F --> G[Log impressions and feedback]
    G --> H[Validate data and build features]
    H --> I[Train models and build indexes]
    I --> J[Evaluate and version the bundle]
    J --> B
    J --> C
    J --> D
```

### Online stages

| Stage | What we implement | What we measure |
| --- | --- | --- |
| Request context and eligibility | Load confirmed topics when present, reconstruct usable history, and apply point-in-time catalog eligibility. Any profile can request a feed, including an empty profile. | Catalog coverage, missing inputs, fallback use, and fill rate |
| Retrieval | Build an HNSW index over precomputed content vectors. Query it separately for confirmed topics and for recent positively viewed videos when those signals exist. Add eligible popularity candidates, deduplicate by video ID, and keep source information. | Observed-positive Recall@100, HNSW overlap with exact search on the same vectors, and p95 retrieval latency |
| Filtering | Hide videos that are unavailable at the request time or were already shown to the same viewer, using named hard rules in `recsys.filtering`. Apply the same rules to every retrieval channel. Use likes, shares, and long views on hidden videos as history signals. Lower scores for disliked topics later, in re-ranking. | Videos removed by each rule, observed positives hidden, and pool size after filtering |
| Pre-ranking | A separate lightweight two-tower model scores the merged candidates with cheap user and item features. Encode the request once and reuse compatible precomputed item vectors. Train on observed standard impressions and include empty-interest and sparse-history cases. | Positive survival, recall of the fine ranker's top 10 among the kept candidates, and total cascade latency |
| Ranking | Score the shortlist for `long_view` with a CPU tree baseline followed by a small neural ranker. Add richer interactions such as topic matches and past response rates. Compare matched variants with and without an auxiliary like head. | nDCG@5 and GAUC on the same logged impression sets, grouped by user and tab, against popularity that knows the tab, plus validation replay of the shortlist |
| Re-ranking | Turn the scores into a list. Remove duplicates, apply a creator cap and bounded more or less topic preferences, and recheck eligibility. Use a stable tie rule and safe popularity fill when required. | Top-10 topic mix, unique creators, observed-target retention, fill rate, and repeat rate |
| Serving and feedback | Use one scorer for the API and offline replay. Return the feed and short source reasons, then log actual impressions and later responses with request, bundle, and preference versions. | Browser flow checks, replay parity, event deduplication, end-to-end p50 and p95, and error and fallback rates |

Start on Pure with **about 100 videos from each retrieval channel → merge and deduplicate → filter → pre-rank the whole remaining pool, expected to be 200–300 → 30 scored by the fine ranker → 10 displayed**. The planned channels are popularity, topic and content, and item-to-item collaborative filtering, with two-tower retrieval tested as a fourth. There is no separate cut before pre-ranking, because channel scores are not comparable. When comparing channels, give every setup the same total pool and report Recall at 100, 200, and 300. Treat these counts as validation knobs. Fine-rank the full pool in the control run to see what the pre-ranking cut costs and saves. Distinguish the HNSW index's agreement with exact nearest neighbors from the recommender's recall of observed long-view targets.

### Offline and operations

| Stage | What we build |
| --- | --- |
| Ingestion and data quality | Preserve raw standard and randomized logs. Use the verified chronological splits, aggregate daily EDA over train and validation, and validate schemas, joins, IDs, and catalog coverage. Record a feed impression when it is shown, with later feedback linked by ID. |
| Content and feature preparation | Join category metadata, map confirmed bilingual topic aliases to catalog IDs, compute train-only popularity, and build user and item features from information available before each request. Record metadata gaps and availability assumptions. |
| Training and indexing | Build deterministic content vectors from categories and tags first. Compare exact cosine search with HNSW on the same normalized vectors. Give the pre-ranker its own weights, learned on logged `long_view` labels, and publish separate pre-rank and fine-rank checkpoints. A trained fine ranker can later provide teacher scores in an isolated comparison. [Faiss indexes](https://github.com/facebookresearch/faiss/wiki/Faiss-indexes) · [Two towers for pre-ranking](https://arxiv.org/abs/2509.12948) |
| Evaluation | Run exact retrieval, candidate-survival replay, logged-impression ranking, and full list checks. Tune using standard validation and freeze model, index, and policy settings before held-out standard and randomized evaluation. Treat inferred onboarding topics as a simulation. |
| Artifact promotion and operations | Version the data and feature contracts, topic mapping, content vectors and index, model weights, and policy settings in one compatible bundle. Replay both browsing paths before promoting a bundle. Log per-stage candidate counts and latency, and keep the previous bundle for rollback. |
| Refresh and scale | Update request history when feedback arrives. Rebuild popularity, catalog artifacts, and model bundles in reproducible batch runs when we have new data. Profile 27K on a bounded subset before growing the index or training workload. The [production design](design/system_design.md) covers the hypothetical deployment. |

## Phases and exit criteria

| Phase | Work | Done when |
| --- | --- | --- |
| 1. Data and baseline | Keep the verified splits, run train and validation EDA, and build the popularity scorer, exact Recall@100 evaluator, and TechJam ranking reference. | The same input fingerprints reproduce counts and metrics. A CLI returns eligible top-10 results for an empty profile. |
| 2A. Optional interests and first local feed | Join category metadata, resolve and confirm typed interests, and expose both onboarding paths with simple topic and popularity sources. Let demo feedback supply an early history signal. | A browser user can skip or add interests, receive a feed, give feedback, and edit or clear topics. Both paths pass replay. |
| 2B. HNSW retrieval | Build and load a versioned content-vector index, query by topic or history, and merge with popularity. Keep exact search as the reference. | A fixed Pure validation run reports ANN overlap, observed-positive Recall@100, eligibility coverage, and p95 latency. |
| 3A. Two-tower pre-ranking | Train the compact scorer on standard impressions and connect it to the merged retrieval pool. Compare its cut with the retriever's ordering at the same budget. | It returns a reproducible shortlist of up to 30 and reports observed-positive survival. Freeze the shortlist size only after the fine-ranker comparison. |
| 3B. Fine ranking | Train the CPU tree baseline and matched long-view and long-view-plus-like neural variants. Compare scoring all retrieved candidates with the pre-ranking cascade. | Standard validation reports ranking quality, fine-ranker top-10 retention, and the end-to-end latency tradeoff. |
| 4. Re-ranking | Apply catalog constraints, duplicate removal, topic controls, and creator diversity to the same scored candidates. | Fixed replay shows the intended effects of topic edits and the creator cap, with eligibility and fill checks. |
| 5. End-to-end serving and evaluation | Publish a compatible local bundle, connect all four stages, and replay both onboarding paths. Freeze settings, evaluate both exposure policies, and report performance and fallbacks. | Browser journeys, batch/API parity, per-stage and end-to-end latency, and the held-out results are documented. The previous bundle can be restored. |
| 6. KuaiRand-27K scale experiment | Profile processing, training, vector storage, and HNSW on a bounded 27K run. Compare HNSW with exact search on fixed queries. | A separate report records catalog size, peak memory, runtime, retrieval quality, and latency. |

Phase 1 is complete and the Phase 2A browser demo runs locally. The next step is to finish the 2A offline checks, meaning the simulated cold-start comparison and a hand-labeled phrase set, then add the four learned and policy stages in order.

### Phase 1 checklist

1. Pin the KuaiRand-Pure version and record source files, timestamp conventions, labels, and exposure policy. Start with a small deterministic sample of the standard log to exercise ingestion, dates, and the popularity baseline end to end.
2. The split command has been verified on the full Pure release. Keep standard train (April 8–21, 2022), standard validation (April 22–28), and separate standard and randomized test partitions (April 29–May 8). Audit train and validation for daily label rates, duration, concentration of exposures, and eligible-catalog coverage. Limit training and model selection to standard train and validation.
3. Fit popularity using training data. Run exact Recall@100 on standard validation, then score the validation impressions with the TechJam factorization machine. Check that the reference's features, splits, and metric conventions match before comparing with its reported 0.6016 average of GAUC and nDCG@5. Record any differences in the run report. [TechJam reference protocol](https://github.com/TimSeah/TikTokTechJam2026/blob/main/docs/problem_statement.md#24-available-resources--data) · [Public notes on the starter kit](https://github.com/DhairyaKakkar/TikTok-TechJam-2026/blob/main/NOTES_STARTER_KIT.md)

### Experiment rules

- Build histories from events available strictly before each prediction. Exclude same-impression responses, the randomized-exposure flag, and aggregate snapshots with unknown cutoffs from model inputs. Exclude items first available after the request from retrieval and report how eligibility filters affect coverage.
- Group ranking metrics by user and tab to choose epochs and compare models. Report the per-user numbers beside them only to compare with TechJam. Long-view rates differ so much by tab that per-user lists reward a model for knowing the tab.
- Define video-length and prior-exposure slices from training data. Report retrieval Recall@100 and ranking nDCG@5 and GAUC separately by exposure policy. Use paired user-level bootstrap intervals for deltas, report eligible users and observations per slice, and check shared user and surface coverage where supported.
- Set the standard-exposure tolerance using validation. Claim a ranking improvement only if the randomized-test nDCG@5 delta has an interval above zero and the standard-test result stays within that tolerance. An inconclusive result completes the experiment when the protocol and results are documented.
- Compare the creator cap and score ordering on the same scored candidates. Report unique creators and observed ranking quality on candidates with logged labels. [Full-stage diversity study](https://doi.org/10.1145/3589334.3648144)
- Compare the pre-ranking cascade with fine-ranking the entire retrieved pool. Report fine-ranker top-10 retention, survival of logged positives, and end-to-end p95 on identical requests.
