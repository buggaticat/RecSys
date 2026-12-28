# Short-video recommender research reading list

Five papers per area, ordered by what to read first for the KuaiRand-Pure project. The list favors 2022–2026 publications in major ML, retrieval, recommender systems, data systems, and systems venues. Older papers establish methods or evaluation practices we can still use. Award labels link to the conference organizers.

## First reading pass

Read the problem setup, method figure or algorithm, and evaluation protocol in each of these papers. Each reading should answer one build decision.

| Read | Decision for this project |
| --- | --- |
| **KuaiRand**, CIKM 2022 | Write down what was randomized, which logs and labels we use, and the unit each metric measures. [Paper](https://arxiv.org/abs/2208.08696) |
| **Time to Split**, RecSys 2025 | Freeze global date splits and keep user history strictly before each query. [Paper](https://arxiv.org/abs/2507.16289) |
| **Sampling-Bias-Corrected Neural Modeling**, RecSys 2019 | Get the two-tower baseline running, then add a sampling correction as a controlled experiment. [Paper](https://research.google/pubs/sampling-bias-corrected-neural-modeling-for-large-corpus-item-recommendations/) |
| **Progressive Layered Extraction**, RecSys 2020 | Compare long-view-only and long-view-plus-likes models with a shared network. Use PLE as the next architecture if the tasks interfere. [Paper](https://doi.org/10.1145/3383313.3412236) |
| **Counteracting Duration Bias**, KDD 2024 | Audit metrics by video length before adding a watch-time correction. The authors provide a KuaiRand-Pure implementation. [Paper](https://arxiv.org/abs/2406.07932) · [Code](https://github.com/hyz20/CWM) |
| **Full-stage Diversified Recommendation**, WWW 2024 | Compare score ordering, a creator cap, and a greedy relevance–diversity method on fixed candidates. [Paper](https://doi.org/10.1145/3589334.3648144) |

## 1. Catalog eligibility and filtering

Our first implementation is a point-in-time catalog mask. For example, exclude videos whose recorded upload time is later than the query. Track coverage for records with missing timestamps. The papers cover hard exclusions, unwanted items, and retrieving from the remaining catalog.

| Paper | What to apply |
| --- | --- |
| **IR Evaluation and Learning in the Presence of Forbidden Documents** · SIGIR 2022 | Treat the eligibility mask as an invariant. Check that zero forbidden items enter recommendations, and compute relevance against the remaining eligible catalog. [Paper](https://www.amazon.science/publications/ir-evaluation-and-learning-in-the-presence-of-forbidden-documents) |
| **Not All Videos Become Outdated: Short-Video Recommendation by Learning to Deconfound Release Interval Bias** · RecSys 2024 | Use upload time for point-in-time availability and study video age separately as a ranking feature or audit slice. [Paper](https://arxiv.org/abs/2408.17332) |
| **You Don’t Bring Me Flowers: Mitigating Unwanted Recommendations Through Conformal Risk Control** · RecSys 2025, **Best Full Paper** | Start with hard exclusions for explicit user requests if such events exist. Study learned suppression thresholds only after checking that the negative labels and calibration split support them. [Paper](https://arxiv.org/abs/2507.16829) · [Code](https://github.com/geektoni/mitigating-harm-recsys) · [Award](https://recsys.acm.org/best-papers/) |
| **Filtered-DiskANN: Graph Algorithms for Approximate Nearest Neighbor Search with Filters** · WWW 2023 | Establish an exact masked-search reference. If we scale the item index, measure recall and latency at different filter selectivities. [Paper](https://harsha-simhadri.org/pubs/Filtered-DiskANN23.pdf) |
| **ACORN: Performant and Predicate-Agnostic Search Over Vector Embeddings and Structured Data** · SIGMOD 2024 | If indexing becomes necessary, test retrieval with combinations of eligibility predicates. Include queries whose allowed subset is small. [Paper](https://arxiv.org/abs/2403.04871) · [Code](https://github.com/guestrin-lab/ACORN) |

## 2. Candidate retrieval and two-tower models

Start with popularity and content-vector HNSW retrieval. Compare exact and approximate search on identical vectors, and measure observed-positive Recall@100 on the same eligible catalog. Treat learned retrieval papers below as follow-up options when the content baseline is measured.

| Paper | What to apply |
| --- | --- |
| **Sampling-Bias-Corrected Neural Modeling for Large Corpus Item Recommendations** · RecSys 2019 | Train the two towers with in-batch negatives. Compare ordinary softmax against logits corrected by the training item sampling frequency. Measure the effect for rarely shown videos. [Paper](https://research.google/pubs/sampling-bias-corrected-neural-modeling-for-large-corpus-item-recommendations/) |
| **PinnerFormer: Sequence Modeling for User Representation at Pinterest** · KDD 2022 | Start with pooled viewing history. Test a small causal sequence encoder with multiple future positives as supervision once the baseline runs. [Paper](https://arxiv.org/abs/2205.04507) |
| **gSASRec: Reducing Overconfidence in Sequential Recommendation Trained with Negative Sampling** · RecSys 2023, **Best Full Paper** | Use as a sequential retrieval comparator. Compare its generalized binary cross-entropy with ordinary sampled binary cross-entropy on the same histories. [Paper](https://eprints.gla.ac.uk/301348/) · [Code](https://github.com/asash/gSASRec-pytorch/) · [Award](https://recsys.acm.org/best-papers/) |
| **Cooperative Retriever and Ranker in Deep Recommenders** · WWW 2023 | Use retriever-selected hard negatives for ranker training, then test whether soft labels from the stronger ranker improve retrieval. [Paper](https://arxiv.org/abs/2206.14649) · [Code](https://github.com/XuHwang/CoRR_www) |
| **CS3: Efficient Online Capability Synergy for Two-Tower Recommendation** · SIGIR 2026, Industry Track | Try one extension at a time, such as transferring knowledge from the downstream model to the user and item towers. Measure the latency cost with the same candidate budget. [Paper](https://arxiv.org/abs/2604.19269) |

## 3. Pre-ranking and cascades

Train a two-tower pre-ranker for the merged candidate pool. Use 100 to 30 as a starting budget and compare with fine-ranking the full pool. Measure fine-ranker top-10 retention, observed positives kept, and end-to-end p95 latency.

| Paper | What to apply |
| --- | --- |
| **Optimizing E-commerce Search: Toward a Generalizable and Rank-Consistent Pre-Ranking Model** · SIGIR 2024 | Train a fast student to keep the items a slower teacher puts near the top. This is the first pre-ranking experiment to try. [Paper](https://arxiv.org/abs/2405.05606) |
| **Enhancing Pre-Ranking Performance: Tackling Intermediary Challenges in Multi-Stage Cascading Recommendation Systems** · KDD 2024 | Train the student on candidates from our retrieval stage, with the fine ranker supplying soft targets. Compare to training solely on logged impressions. [Paper](https://doi.org/10.1145/3637528.3671580) |
| **RankFlow: Joint Optimization of Multi-Stage Cascade Ranking Systems as Flows** · SIGIR 2022 | Replay the candidate sets that actually enter each stage and measure whether changes in score ordering survive downstream. [Paper](https://doi.org/10.1145/3477495.3532050) · [Code](https://github.com/qinjr/RankFlow) |
| **A Learnable Fully Interacted Two-Tower Model for Pre-Ranking System** · SIGIR 2025 | Try adding cheap user–item interactions once retrieval has narrowed the candidate set. Compare the student against the plain retrieval score at the same cutoff. [Paper](https://arxiv.org/abs/2509.12948) |
| **Not All Candidates Are Created Equal: A Heterogeneity-Aware Approach to Pre-ranking in Recommender Systems** · WWW 2026 | Use a stronger scorer only for ambiguous candidates near the cutoff. The authors provide a separate dataset with intermediate ranks for studying cascades on logged candidate sets. [Paper](https://arxiv.org/abs/2603.03770) · [Code](https://github.com/Toutiao-Rec/HAP) · [ToutiaoRec](https://github.com/Toutiao-Rec/ToutiaoRec) |

## 4. Fine ranking and multiple objectives

Train one shared-network model on long views, then add a like prediction head with the same input features and training budget. Compare long-view ranking on both logging policies and by video duration.

| Paper | What to apply |
| --- | --- |
| **Progressive Layered Extraction (PLE): A Novel Multi-Task Learning (MTL) Model for Personalized Recommendations** · RecSys 2020, **Best Long Paper** | Use the shared-network comparison as a baseline. Try a small PLE model with shared and task-specific experts if likes and long views benefit from different features. [Paper](https://doi.org/10.1145/3383313.3412236) · [Award](https://recsys.acm.org/best-papers/) |
| **Counteracting Duration Bias in Video Recommendation via Counterfactual Watch Time** · KDD 2024 | Treat completed watches as duration-limited observations in a separate watch-time experiment. Keep the published long-view definition for the main benchmark. [Paper](https://arxiv.org/abs/2406.07932) · [Code](https://github.com/hyz20/CWM) |
| **GradCraft: Elevating Multi-task Recommendations through Holistic Gradient Crafting** · KDD 2024 | Measure whether the two tasks push shared weights in opposing directions. If that happens, compare equal weighting with gradient balancing. [Paper](https://arxiv.org/abs/2407.19682) · [Code](https://github.com/baiyimeng/GradCraft) |
| **Actions Speak Louder than Words: Trillion-Parameter Sequential Transducers for Generative Recommendations** · ICML 2024 | Study HSTU as a reference for representing different actions in short viewing histories. A small encoder is a practical comparison against history pooling. [Paper](https://proceedings.mlr.press/v235/zhai24a.html) · [Code](https://github.com/meta-recsys/generative-recommenders) |
| **MixFormer: Co-Scaling Up Dense and Sequence in Industrial Recommenders** · KDD 2026 | Take the ByteDance design as a scaling reference. Compare a small candidate-aware history encoder against pooled history and profile the added serving cost. [Paper](https://doi.org/10.1145/3770855.3818447) |

## 5. Re-ranking and slate diversity

Keep candidate lists fixed while comparing score order with a creator cap. Measure unique creators, category coverage, and relevance on the same sets of labeled impressions. Whole-slate engagement needs slate-level feedback.

| Paper | What to apply |
| --- | --- |
| **Full-stage Diversified Recommendation: Large-scale Online Experiments in Short-video Platform** · WWW 2024 | Start with a creator cap and a greedy relevance–diversity trade-off. Audit which stage changes the diversity of the final list. [Paper](https://doi.org/10.1145/3589334.3648144) |
| **Understanding Accuracy-Fairness Trade-offs in Re-ranking through Elasticity in Economics** · SIGIR 2025 | Sweep caps or penalties. Plot relevance against coverage and the share of exposure going to rarely shown creators. Define the creator groups from training data. [Paper](https://arxiv.org/abs/2504.14991) |
| **Fast Greedy MAP Inference for Determinantal Point Process to Improve Recommendation Diversity** · NeurIPS 2018 | Compare a greedy determinantal point process, which combines ranker relevance and item similarity, with the simple creator cap. [Paper](https://proceedings.neurips.cc/paper/2018/hash/dbbf603ff0e99629dda5d75b6f75f966-Abstract.html) |
| **Non-autoregressive Generative Models for Reranking Recommendation** · KDD 2024 | For a stretch experiment, form multiple candidate slates in parallel and select one using a declared relevance–diversity score. [Paper](https://arxiv.org/abs/2402.06871) |
| **DeGRe: Dense-supervised Generative Reranking for Recommendation** · KDD 2026, **Applied Data Science Best Paper Award Honorable Mention** | Study intermediate feedback on partially built recommendation lists. Prototype with a known diversity or relevance utility before attempting learned whole-slate rewards. [Paper](https://arxiv.org/abs/2605.25749) · [Award](https://kdd2026.kdd.org/awards/) |

## 6. Serving and latency

Precompute video embeddings, run exact dot-product retrieval over the eligible pool, and batch candidate scoring. Measure retrieval, ranking, re-ranking, and total p50/p95 separately. Replay stored requests to verify parity with offline inference.

| Paper | What to apply |
| --- | --- |
| **RecPipe: Co-designing Models and Hardware to Jointly Optimize Recommendation Quality and Performance** · MICRO 2021 | Profile a ranking-only path and a cascade at different candidate budgets. Plot relevance, throughput, and tail latency together. [Paper](https://arxiv.org/abs/2105.08820) · [Code](https://github.com/harvard-acc/RecPipe) |
| **Deconstructing Staleness: Mitigating Training-Serving Skew in Industrial-scale Online Learning Models** · KDD 2026 | Record feature snapshot times and model versions. Replay the same request through both batch and serving code to test feature and score parity. [Paper](https://doi.org/10.1145/3770855.3818354) · [Conference listing](https://kdd2026.kdd.org/papers/) |
| **QuickUpdate: a Real-Time Personalization System for Large-Scale Recommendation Models** · NSDI 2024 | Compare a fixed user feature snapshot with features refreshed from new events in timestamp order. Separate freshness from model version in the replay. [Paper](https://www.usenix.org/conference/nsdi24/presentation/matam) |
| **MERGE: Next-Generation Item Indexing Paradigm for Large-Scale Streaming Recommendation** · CIKM 2026, Applied Research | Use this ByteDance paper to design a catalog-refresh test. Measure how long newly eligible items take to become retrievable and how well retrieval serves low-exposure items. [Paper](https://arxiv.org/abs/2601.20199) · [Proceedings](https://doi.org/10.1145/3799682.3840083) |
| **GPU-Disaggregated Serving for Deep Learning Recommendation Models at Scale** · NSDI 2025 | Use the paper’s measurement approach to find which stage limits throughput under load. The disaggregated GPU architecture is a scale reference. [Paper](https://www.usenix.org/conference/nsdi25/presentation/yang) |

## 7. Offline evaluation

Use exact candidate scoring for retrieval metrics and fixed logged impressions for ranker comparisons. Report standard and randomized exposures separately with uncertainty on the model differences. KuaiRand randomized occasional individual video exposures, so it supports comparing observed item responses under a different exposure policy. Whole-slate interaction effects and online uplift require additional evidence. [KuaiRand intervention design](https://hexiangnan.github.io/papers/cikm22-kuairand.pdf#page=4)

| Paper | What to apply |
| --- | --- |
| **KuaiRand: An Unbiased Sequential Recommendation Dataset with Randomly Exposed Videos** · CIKM 2022 | Use `is_rand` and the file boundaries to keep exposure policies separate. Derive metrics from observed labels and preserve the random test holdout. [Paper](https://arxiv.org/abs/2208.08696) · [Dataset](https://kuairand.com/) |
| **Time to Split: Exploring Data Splitting Strategies for Offline Evaluation of Sequential Recommenders** · RecSys 2025 | Use global date cutoffs. Explicitly choose whether test histories are frozen or updated from earlier events, and keep this choice consistent across models. [Paper](https://arxiv.org/abs/2507.16289) |
| **On Sampled Metrics for Item Recommendation** · KDD 2020, **Research Track Best Paper** | Compute retrieval ranks against the eligible catalog. Count logged positives when calculating recall and document candidate eligibility. [Paper](https://research.google/pubs/on-sampled-metrics-for-item-recommendation/) · [Award](https://kdd.org/awards/view/2020-sigkdd-best-paper-award-winners) |
| **On the Convergent Validity of Offline Evaluation Designs for Recommender Systems** · RecSys 2026 | Test whether the model ordering changes with candidate-pool construction, data filtering, or the chosen feedback signal. [Paper](https://arxiv.org/abs/2607.25097) |
| **Off-Policy Evaluation of Candidate Generators in Two-Stage Recommender Systems** · RecSys 2025 | Track candidate recall and downstream ranker quality as separate measurements. Use the paper to identify the additional logs required for off-policy pipeline evaluation. [Paper](https://www.amazon.science/publications/off-policy-evaluation-of-candidate-generators-in-two-stage-recommender-systems) |

## 8. Feedback loops and experimentation

Replay timestamped feedback and version each policy that produced a list. The local serve-and-replay experiment can verify what was shown, what was recorded, and how future features changed. Serving to real users is a separate experiment.

| Paper | What to apply |
| --- | --- |
| **KuaiSim: A Comprehensive Simulator for Recommender Systems** · NeurIPS 2023, Datasets and Benchmarks | Use an optional simulator to exercise request, session, and cross-session feedback. Report the outputs as simulated outcomes. [Paper](https://proceedings.neurips.cc/paper_files/paper/2023/hash/8c7f8f98f9a8f5650922dd4545254f28-Abstract.html) · [Code](https://github.com/Applied-Machine-Learning-Lab/KuaiSim) |
| **Powerful A/B-Testing Metrics and Where to Find Them** · RecSys 2024, Industry Track | Define engagement and guardrail metrics and record the policy, shown positions, and feedback needed to compute them. Validate a proxy against an online goal only when real experiments exist. [Paper](https://doi.org/10.1145/3640457.3688036) · [Conference session](https://recsys.acm.org/recsys24/session-11/) |
| **Off-Policy Evaluation of Slate Bandit Policies via Optimizing Abstraction** · WWW 2024 | Use the method to understand which slate actions and logging probabilities a future counterfactual experiment would need. [Paper](https://arxiv.org/abs/2402.02171) |
| **Reducing Symbiosis Bias through Better A/B Tests of Recommendation Algorithms** · WWW 2025 | In a simulated comparison of continuously updated models, keep logs from each policy identifiable. Study how shared training data changes the apparent experiment result. [Paper](https://doi.org/10.1145/3696410.3714738) |
| **Deep-learning Causal Retrieval Optimization for Efficient e-commerce Distribution in Pinterest** · KDD 2026, **Applied Data Science Best Paper Award Runner Up** | Study how explicit randomization of a retrieval decision makes its contribution measurable. For the local project, log which retrieval sources were invoked and time them separately. [Paper](https://arxiv.org/abs/2607.14161) · [Award](https://kdd2026.kdd.org/awards/) |
