# RecSys

A CPU-first short-video recommender project on KuaiRand. The initial benchmark uses KuaiRand-Pure to test candidate retrieval, long-view ranking, and transfer from standard to randomized exposures.

## Setup on Windows

From the repository root, with Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[ranking,demo,test]"
.\.venv\Scripts\recsys.exe --help
.\.venv\Scripts\python.exe -m unittest discover -s tests -t .
```

The extras add NumPy, SciPy, PyTorch, and FAISS for the learned models and FastAPI for the browser demo. The full test suite needs all three.

That installs PyTorch for the processor. To train the two-tower on an NVIDIA card, replace it with the GPU build:

```powershell
.\.venv\Scripts\python.exe -m pip install --force-reinstall "torch==2.16.0+cu132" --index-url https://download.pytorch.org/whl/cu132 --extra-index-url https://pypi.org/simple
```

## Repository layout

The package has one folder per recommendation stage, on top of shared folders that know nothing about stages. Imports only point down this list, never up.

| Folder in `src/recsys` | What it holds |
| --- | --- |
| `demo`, `serving` | The browser demo and the request-time feed |
| `retrieval` | Channels (`popularity`, `itemcf`, `content`, `two_tower`), exact search, quota merging, and the channel experiment |
| `filtering` | Hard rules that hide videos between retrieval and pre-ranking: `hard_filter` for one request, `batch` for many |
| `ranking` | The factorization machine benchmark, and the LightGBM rankers with their watch-history inputs |
| `re_ranking` | MMR, DPP, and SSD, how alike two videos are, and the comparison between them |
| `models` | The two-tower model with its training objectives, and the factorization machine |
| `evaluation` | Recall with paired user bootstrap, GAUC, and nDCG@5 |
| `data` | Splits, catalog eligibility, the impression log, user history, captions, and topics |
| `config.py`, `artifacts.py`, `parallel.py` | Settings files, input fingerprints, all-or-nothing run folders, and the shared thread pool |

Tests mirror these folders. Settings files are in `configs/`; popularity, retrieval, LightGBM ranking, and re-ranking use one each, and the factorization machine still sets its own in code. Documents are in [`docs/`](docs/README.md).

**To add a retrieval channel,** subclass `ScoreChannel` or `VectorChannel` in `retrieval/channels`, implement `fit` and `score` or `nearest`, and register it in `retrieval/benchmark.py`.

**To reuse the two-tower for another stage,** train a separate copy with that stage's objective. Retrieval learns to pick a video from the whole catalog. Pre-ranking can learn from the observed `long_view` labels and score only its candidates:

```python
model = TwoTower(video_features, video_bias, TwoTowerConfig(seed=0))
requests = impression_requests(log, training_rows)
objective = LabelLogLoss(requests.target, log.long_view[training_rows])
for loss in model.train(requests, history, objective, epochs=5):
    print(loss)
scores = model.score_candidates(later_requests, history, candidate_pool)
```

## Prepare the Phase 1 dataset

Download and unpack the official [KuaiRand-Pure archive](https://zenodo.org/records/10439422). Pass the directory containing its three impression log CSVs to the CLI. For the local layout below, keep the CSVs under `data/raw/kuairand-pure`.

```powershell
.\.venv\Scripts\recsys.exe prepare-splits --raw-dir data/raw/kuairand-pure --output-dir data/processed/kuairand-pure-v1
```

The command writes four CSVs and a `manifest.json` with input SHA-256 hashes and the impression, user, item, and long-view counts for each split. It preserves the input columns and assigns each impression a stable source-record ID. The output directory must be new. Use the standard training and validation files for model development and reserve both test files for final evaluation.

## Run the popularity benchmark

```powershell
.\.venv\Scripts\recsys.exe benchmark-popularity --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --config configs/popularity.yaml --output-dir runs/popularity-recent-v3
```

Popularity recommends the videos with the most long views in the last two days. Settings are in [`configs/popularity.yaml`](configs/popularity.yaml): copy the file, change a value, and pass the copy to `--config`.

- **Test.** Each long view in the validation week is one request. It is a hit if the watched video is among the 100 recommended.
- **Count.** The count moves with time. Each request sees only strictly earlier long views, including those from earlier in the validation week. Ties go to the lower video ID.
- **Availability.** A video can be recommended after its upload day or once it has appeared in a strictly earlier standard impression.
- **Seen videos.** The filter between retrieval and pre-ranking hides them, and the next most popular videos take their place. A skipped video returns 24 hours after it was last shown. A long-viewed one stays hidden.
- **Not interested.** A video the person marked "not interested" (`is_hate` in the logs) never comes back, even when repeats are allowed.

| Count long views from | Repeats allowed | Seen videos hidden permanently | Skipped videos return after a day |
| --- | ---: | ---: | ---: |
| All of training, then stop (earlier version) | 20.65% | 21.65% | 21.43% |
| Every earlier day | 20.76% | 22.04% | not measured |
| **Last 2 days** | 27.31% | 28.40% | **28.05%** |

Recall@100 on 39,132 validation long views. Two days was chosen on April 19–21, where one and two days were nearly tied. Letting skipped videos return costs 0.35 points (95% interval 0.25 to 0.45). It is a product choice, because people long-view a returning video about as often as a new one. The run saves `metrics.json` with its settings, one row per request in `validation_predictions.csv`, and the list as it stood when training ended in `popularity.csv`, which the feed uses. Use a new output directory for each run.

## Run the retrieval benchmark

```powershell
.\.venv\Scripts\recsys.exe benchmark-retrieval --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --metadata-dir data/raw/kuairand-supplement-pure --config configs/retrieval.yaml --output-dir runs/retrieval-pure-v7
```

Each channel hands over 150 videos, the lists are merged, and the filter hides some. The run adds channels one at a time and reports two recalls: one for a fixed list of 100 videos, which cannot rise just because more videos were fetched, and one for the whole filtered pool that pre-ranking receives. It took nine minutes with an RTX 4070 laptop GPU. `--channels popularity itemcf` runs a shorter ladder.

- **Settings.** The candidate counts, the filter, ItemCF, and the two-tower read their settings from [`configs/retrieval.yaml`](configs/retrieval.yaml): copy the file, change a value, and pass the copy to `--config`. Content and merging still keep theirs in Python.
- **Tuning.** Settings and quotas are chosen on April 19–21, the last three training days, separately for every set of channels. Models are then refitted on all of training and scored on validation. Test files stay sealed.
- **Two-tower.** The user tower reads a person's last 256 long views with a four-layer transformer, then adds the hour, the feed tab, and the time since the last view. The video tower combines ID, creator, categories, tags, length, and upload type. It is designed for KuaiRand-27K: rare videos share ID vectors, and training compares each target with other targets and random videos, corrected for popularity. It uses the GPU when there is one.
- **Search.** The two-tower's videos are searched with an exact FAISS index, which compares the user with every video. The other channels score every video directly.
- **Shared rules.** Channels never hide videos themselves. The filter hides videos that are not out yet, were marked "not interested", were long-viewed before, or were shown in the last 24 hours. Requests see only strictly earlier long views. A request with no history gets popularity.
- **Uncertainty.** Every interval resamples the same users for every run.

### Channel results on validation

**A fixed list of 100,** for comparing channels fairly:

| List of 100 videos | Recall@100 | Change from the row above (95% interval) | Slots chosen |
| --- | --- | --- | --- |
| Popularity | 21.43% | | 100 |
| + ItemCF | 35.31% | +13.88 points (13.39 to 14.34) | ItemCF 100 |
| + Content | 35.31% | 0 | Content 0 |
| + Two-tower | **40.00%** | +4.68 points (4.23 to 5.14) | Two-tower 70, ItemCF 30 |

The first two-tower, a weighted average with one linear layer, reached 38.43% in the same place and 36.90% alone. The current one gains 1.57 points (1.14 to 1.99) and 2.27 points (1.79 to 2.73).

Letting skipped videos return after a day costs recall here. With the first two-tower it was 1.68 points (1.41 to 1.96) lower than hiding every seen video permanently.

Popularity scores 20.65% when repeats are allowed. Popularity here still counts all of training and then stops, so these gains are measured against a weaker baseline than the current 28.05%. They need rerunning.

**The pool pre-ranking receives,** with 150 videos per channel. It grows with every channel, so part of each gain comes from size:

| Channels | Merged | Hidden as seen | Pool after the filter | Recall of the pool |
| --- | ---: | ---: | ---: | ---: |
| Popularity | 150 | 8 | 142 | 24.98% |
| + ItemCF | 235 | 18 | 216 | 45.26% |
| + Two-tower, without content | 305 | 20 | 285 | 58.51% |
| All four | 363 | 20 | 342 | 60.53% |

Sizes are averages per request. The plan is a pool of 200–300, which fits three channels. People with no history get popularity only, so their pool is at most 150.

| Channel | Alone | Lost if removed from the full set |
| --- | --- | --- |
| Popularity | 21.43% | 0.45 points |
| ItemCF | 34.84% | 0.38 points |
| Content | 17.35% | 0 |
| Two-tower | 39.17% | 4.68 points |

- **Popularity** gets no slots of its own but still fills short lists, mainly for people with no history.
- **Content** adds nothing to the fixed list once ItemCF is present. In the pool it adds 58 videos and 2.02 points of recall.
- **History** decides the gain. People with no earlier long view stay at popularity's 28.32%. People with one to four go from 22.02% to 41.15%.
- **The biggest hits lose out.** Recall on videos with more than 1,000 training impressions falls from 82.00% to 74.11%, while recall on videos with 101 to 1,000 rises from 0.78% to 32.37%.

These are offline results on videos that Kuaishou chose to show. In a check on the tuning days, ItemCF also retrieved more of the videos people were shown and did not long-view (20.9%, against 13.3% for popularity), so part of the gain is predicting what gets shown. An online claim would need a live test.

## Request an empty-profile feed

Run the popularity benchmark first, then use its existing output and the same catalog and split inputs.

```powershell
.\.venv\Scripts\recsys.exe feed --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --popularity-run runs/popularity-recent-v3 --as-of 2022-04-22
```

The JSON response returns up to 10 video IDs and their long-view counts from the last two training days. Ties go to the lower video ID. An earlier upload day or a prior training impression qualifies a video, and an explicit future upload date excludes it. The CLI interprets the supplied date as the start of the dataset's event day and checks that it follows the training window. If fewer videos qualify, the response includes the shortfall. It verifies the catalog and train file against the saved run and scans training once to establish earlier exposures. The result uses the offline KuaiRand catalog snapshot.

## Run the browser demo

A local, TikTok-style vertical feed. A new viewer can type interests or skip, then like, dismiss, and edit interests while scrolling. It uses popularity and topic matching only. The trained ranker is not connected.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[demo]"
.\.venv\Scripts\recsys.exe fetch-metadata --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir data/raw/kuairand-supplement-pure
.\.venv\Scripts\recsys.exe build-demo --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --popularity-run runs/popularity-recent-v3 --metadata-dir data/raw/kuairand-supplement-pure --as-of 2022-04-22 --output runs/demo-v1/bundle.json
.\.venv\Scripts\recsys.exe demo --bundle runs/demo-v1/bundle.json --database runs/demo-v1/sessions.sqlite
```

Open the printed address. The first three commands are one-time setup, and only the last is needed to start the demo again.

- **Captions and categories** come from the [KuaiRand supplement](https://zenodo.org/records/18159199) (CC BY 4.0). `fetch-metadata` reads only the start of its two ID-sorted files instead of all 6.9 GB, so it cannot check the published whole-file checksums. It compares video durations with the catalog to confirm the IDs instead. The captions file does not quote commas, so 35 Pure captions arrive split across columns. `fetch-metadata` rejoins them and records the count in `manifest.json`; those rows have lost their cover text, and 11 may be missing words after a third comma.
- **There is no footage.** KuaiRand publishes logs and metadata, so each card is a poster built from the caption, with a playback clock running at 4×. A card counts as a long view after 18 seconds of video time, or at the end of a shorter video.
- **Each page of the feed** mixes videos from topics the viewer asked for, topics they liked or watched, and overall popularity. With no interests or activity it matches `recsys feed`. A "less" topic is moved down, not removed. The mix is hand-set and has not been evaluated offline.
- **Demo activity** stays in the local SQLite file and never enters the KuaiRand data or benchmarks.
- **Keys:** ↑ and ↓ (or J and K) move between videos, Space pauses, and L likes. The browser's Back button, or the arrow beside the name, returns to the start screen and keeps your place. If the server stops, the page says so and sends any likes and long views it was holding once the server is back.
- **After re-running `fetch-metadata`,** run `build-demo` again. The page shows whatever captions the bundle captured when it was built.

## Run the ranking benchmark

The CPU factorization machine (FM) predicts `long_view` from five categorical fields: user, video, author, feed tab, and a video-duration decile. It learns the duration cutoffs and category vocabularies from standard training only. Unknown categories use reserved field-specific slots.

It is compared with two popularity scores. **Smoothed popularity** is the video's training long-view rate, pulled toward the overall rate with 20 prior impressions. **Tab-aware popularity** adds how far the tab's log-odds of a long view sit from the overall log-odds, so it also knows the tab.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[ranking]"
.\.venv\Scripts\recsys.exe benchmark-ranking --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir runs/ranking-pure-v3
```

Every method scores every standard validation impression, including repeat exposures. The metrics are reported for two kinds of list:

- **User and tab** decides the best epoch and which model wins. A list is what one person saw on one tab.
- **User** is kept to compare with TechJam. A list is everything one person saw. About 40% of validation users saw several tabs, and among the five largest tabs the long-view rate runs from 3.5% (tab 0) to 46% (tab 4), so a model scores well here just by knowing the tab.

GAUC averages the lists that have both classes, weighted by their positive counts, with half credit for tied scores. nDCG@5 averages all lists, with zero for lists without positives and ties kept in source order. The mean of the two is the selection metric. Test logs stay sealed. [TechJam protocol](https://github.com/TimSeah/TikTokTechJam2026/blob/main/docs/problem_statement.md#24-available-resources--data) · [Starter-kit details](https://github.com/DhairyaKakkar/TikTok-TechJam-2026/blob/main/NOTES_STARTER_KIT.md)

A completed run writes `metrics.json` with hyperparameters, input hashes, per-epoch metrics, validation slices, and paired user-bootstrap intervals. The user-and-tab results are under `by_user_tab`. It saves the model arrays and encoder in `factorization_machine.npz`, and one row per impression in `validation_predictions.csv`. Use a new output directory for every run. These are logged-impression metrics and describe a different evaluation population from the retrieval Recall@100 benchmark.

### KuaiRand-Pure validation result

The seed-0 run trained on 1,141,112 impressions and scored all 124,909 validation impressions from 22,377 users. It selected epoch 7 of 11 and finished in 88 seconds on CPU.

| Lists | Model | GAUC | nDCG@5 | Mean |
| --- | --- | ---: | ---: | ---: |
| **User and tab** (34,173) | Popularity, smoothed or tab-aware | 0.5998 | 0.4186 | 0.5092 |
| | Factorization machine | **0.6140** | **0.4221** | **0.5180** |
| **User** (22,377) | Smoothed popularity | 0.6387 | 0.5227 | 0.5807 |
| | Tab-aware popularity | 0.6560 | 0.5309 | 0.5935 |
| | Factorization machine | 0.6671 | 0.5358 | 0.6015 |
| | Published TechJam validation reference | 0.6674 | 0.5357 | 0.6016 |

| Gain of the factorization machine in the mean | Difference | 95% paired user-bootstrap interval |
| --- | ---: | ---: |
| **User and tab, over popularity** | **+0.0088** | +0.0063 to +0.0112 |
| User, over tab-aware popularity | +0.0080 | +0.0057 to +0.0103 |
| User, over smoothed popularity | +0.0207 | +0.0184 to +0.0232 |

**The model adds about 0.009 over popularity.** The +0.0207 reported earlier was mostly credit for knowing the tab. The two popularity scores tie on user-and-tab lists because the tab shift is the same for every video in a list. Compare values only between rows with the same kind of list, because shorter lists change the scale.

The gain does not hold everywhere. On user-and-tab lists, popularity has the higher GAUC on tab 4 (by 0.0044 across 7,877 impressions), on videos of 18 to 30 seconds (0.0072 across 13,339), and on videos up to 7 seconds (0.0500 across 1,026). Slices have no intervals. The intervals above describe the fixed checkpoint on the same validation set that chose the epoch. The [run metrics](runs/ranking-pure-v3/metrics.json) contain all slices. [Published TechJam reference](https://github.com/TimSeah/TikTokTechJam2026/blob/main/docs/problem_statement.md#24-available-resources--data)

### LightGBM on watch history

`benchmark-lightgbm` trains gradient-boosted trees on 28 inputs: the tab and hour, facts about the video, and counts of what the video, its creator, and the person did earlier. Raw user, video, and creator IDs are left out. It compares two objectives on the same inputs and the same 20 tuning tries: `binary` predicts the chance of a long view, and `lambdarank` learns which showings belong higher in a list. Settings are in [`configs/ranking.yaml`](configs/ranking.yaml) and are chosen on April 19–21.

```powershell
.\.venv\Scripts\recsys.exe benchmark-lightgbm --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --metadata-dir data/raw/kuairand-supplement-pure --baseline-run runs/ranking-pure-v3 --config configs/ranking.yaml --output-dir runs/lightgbm-pure-v1
```

**One snapshot per list.** All showings in a list use history counted at the same moment. When the counts moved between showings, a person's long-view rate fell with each skip and jumped after a long view, so the lowest rate marked the answer. Ranking by lowest rate first then scored a GAUC of 0.83. Training rows use a snapshot from the start of their day, and validation uses one from the start of April 22.

Validation, user-and-tab lists, averaged over three seeds:

| Model | GAUC | nDCG@5 | Mean |
| --- | ---: | ---: | ---: |
| Popularity | 0.5998 | 0.4186 | 0.5092 |
| LightGBM, `lambdarank` | 0.6042 | 0.4203 | 0.5123 |
| LightGBM, `binary` | 0.6063 | 0.4206 | 0.5135 |
| Factorization machine | **0.6140** | **0.4221** | **0.5180** |

- **Neither objective beats the factorization machine.** In all three seeds the 95% interval of the difference in the mean is below zero: -0.0036 to -0.0057 for `binary`, and -0.0042 to -0.0067 for `lambdarank`.
- **`binary` and `lambdarank` are close.** `binary` is ahead on average, but only one of three seeds separates them.
- **Personal history helps the trees.** Without it `binary` loses 0.0041 (0.0021 to 0.0061). The counts for one person with one creator, category, length, or tab add nothing measurable (0.0007, -0.0009 to 0.0023).
- **Refreshing the counts every morning** and ranking one day at a time gives the same order of models: 0.4922 for `binary` and 0.4959 for the factorization machine.

The factorization machine chose its epoch on this validation set, which favours it a little. The run took 17 minutes on CPU. The [run metrics](runs/lightgbm-pure-v1/metrics.json) hold every try, seed, slice, and interval.

## Compare the re-rankers

MMR, DPP, and SSD each pick a page of 10 from the same 30 scored videos, trading score against variety. The fine ranker is not built yet, so the first command trains the two-tower to score the pool saved by the retrieval benchmark.

```powershell
.\.venv\Scripts\recsys.exe score-candidates --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --metadata-dir data/raw/kuairand-supplement-pure --retrieval-run runs/retrieval-pure-v7 --output-dir runs/candidates-two-tower-v1
.\.venv\Scripts\recsys.exe benchmark-re-ranking --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --metadata-dir data/raw/kuairand-supplement-pure --candidates-run runs/candidates-two-tower-v1 --config configs/re_ranking.yaml --output-dir runs/re-ranking-v2
```

- **Similarity** is 0.4 for the same main category, 0.2 for the same creator, and 0.4 for overlapping categories and tags. These values and the weights are in [`configs/re_ranking.yaml`](configs/re_ranking.yaml) and have not been tuned.
- **Equal variety.** The methods measure variety on different scales, so they are compared where their pages are equally varied on average.

Recall@10 on 39,132 validation long views, from score order (variety 0.918) towards the most variety all three can reach (0.987). Score order gets 9.47%.

| Share of the way | MMR | DPP | SSD | DPP minus MMR (95% interval) |
| --- | ---: | ---: | ---: | ---: |
| 25% | 9.40% | 9.41% | 9.39% | +0.01 points (-0.04 to 0.06) |
| 50% | 9.29% | 9.33% | 9.26% | +0.04 points (-0.02 to 0.10) |
| 75% | 9.13% | 9.20% | 9.06% | +0.07 points (-0.01 to 0.15) |

MMR at weight 0.2 raises the main categories on a page from 6.6 to 7.8 and cuts neighbours that share one from 1.04 to 0.30, for 0.18 points of recall (0.05 to 0.30). MMR takes about 0.4 ms per request, DPP 1.1 ms, and SSD 1.4 ms.

Recall only credits the one video Kuaishou showed. The comparison measures what variety costs and cannot show whether people like it.

## Explore KuaiRand-Pure

Open [the executed notebook](notebooks/kuairand_pure_eda.ipynb) in VS Code or Jupyter to see the charts and aggregated results. The [EDA report](docs/reports/kuairand_pure_eda.md) explains the findings and the follow-up experiments they motivate.

For a fresh run, prepare the splits and popularity artifacts using the commands above. Install the analysis dependencies in the Python environment you select as the notebook kernel.

```powershell
.\.venv\Scripts\python.exe -m pip install pandas numpy matplotlib ipykernel
```

Select that kernel and choose **Run All**. The notebook reads the standard training and validation logs and the popularity artifacts from the paths above. It checks the benchmark input hashes before producing results.

## Project documents

The [documentation index](docs/README.md) lists the reports. [AGENTS.md](AGENTS.md) defines coding and experiment practices.
