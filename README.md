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

## Repository layout

The package has one folder per recommendation stage, on top of shared folders that know nothing about stages. Imports only point down this list, never up.

| Folder in `src/recsys` | What it holds |
| --- | --- |
| `demo`, `serving` | The browser demo and the request-time feed |
| `retrieval` | Channels (`popularity`, `itemcf`, `content`, `two_tower`), exact search, quota merging, and the channel experiment |
| `filtering` | Hard rules that hide videos between retrieval and pre-ranking |
| `ranking` | Ranking features and the fine-ranking benchmark |
| `models` | The two-tower model with its training objectives, the factorization machine, and Adam |
| `evaluation` | Recall with paired user bootstrap, GAUC, and nDCG@5 |
| `data` | Splits, catalog eligibility, the impression log, user history, captions, and topics |
| `config.py`, `artifacts.py`, `parallel.py` | Settings files, input fingerprints, all-or-nothing run folders, and the shared thread pool |

Tests mirror these folders. Settings files are in `configs/`; popularity uses one, and the other stages still set theirs in code. Documents are in [`docs/`](docs/README.md).

**To add a retrieval channel,** subclass `Channel` in `retrieval/channels`, implement `fit` and `score`, and register it in `retrieval/benchmark.py`.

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
.\.venv\Scripts\recsys.exe benchmark-popularity --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --config configs/popularity.yaml --output-dir runs/popularity-recent-v1
```

Popularity recommends the videos with the most long views in the last two days. Settings are in [`configs/popularity.yaml`](configs/popularity.yaml): copy the file, change a value, and pass the copy to `--config`.

- **Test.** Each long view in the validation week is one request. It is a hit if the watched video is among the 100 recommended.
- **Count.** The count moves with time. Each request sees only strictly earlier long views, including those from earlier in the validation week. Ties go to the lower video ID.
- **Availability.** A video can be recommended after its upload day or once it has appeared in a strictly earlier standard impression.
- **Seen videos.** Videos already shown to that person are hidden by the filter that runs between retrieval and pre-ranking, and the next most popular ones take their place.

| Count long views from | Repeats allowed | Seen videos hidden |
| --- | ---: | ---: |
| All of training, then stop (earlier version) | 20.65% | 21.65% |
| Every earlier day | 20.76% | 22.04% |
| **Last 2 days** | 27.31% | **28.40%** |

Recall@100 on 39,132 validation long views. Two days was chosen on April 19–21, where one and two days were nearly tied. The run saves `metrics.json` with its settings, one row per request in `validation_predictions.csv`, and the list as it stood when training ended in `popularity.csv`, which the feed uses. Use a new output directory for each run.

## Run the retrieval benchmark

```powershell
.\.venv\Scripts\recsys.exe benchmark-retrieval --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --metadata-dir data/raw/kuairand-supplement-pure --config configs/retrieval.yaml --output-dir runs/retrieval-pure-v5
```

This adds retrieval channels one at a time while always returning 100 videos, so recall cannot rise just because more videos were fetched. It takes about eight minutes. `--channels popularity itemcf` runs a shorter ladder.

- **Settings.** ItemCF and the two-tower read their settings from [`configs/retrieval.yaml`](configs/retrieval.yaml): copy the file, change a value, and pass the copy to `--config`. Content and merging still keep theirs in Python.
- **Tuning.** Settings and quotas are chosen on April 19–21, the last three training days, separately for every set of channels. Models are then refitted on all of training and scored on validation. Test files stay sealed.
- **Search.** The two-tower's videos are searched with an exact FAISS index, which compares the user with every video. The other channels score every video directly.
- **Shared rules.** Every run leaves out videos the user was already shown. Requests see only strictly earlier long views. A request with no history gets popularity.
- **Uncertainty.** Every interval resamples the same users for every run.

### Channel results on validation

| Pool of 100 videos | Recall@100 | Change from the row above (95% interval) | Slots chosen |
| --- | --- | --- | --- |
| Popularity, seen videos hidden | 21.65% | | 100 |
| + ItemCF | 36.66% | +15.00 points (14.51 to 15.47) | ItemCF 100 |
| + Content | 36.66% | 0 | Content 0 |
| + Two-tower | **40.11%** | +3.46 points (3.03 to 3.88) | Two-tower 60, ItemCF 40 |

Popularity scores 20.65% when repeats are allowed. Popularity here still counts all of training and then stops, so these gains are measured against a weaker baseline than the current 28.40%. They need rerunning.

The current plan pre-ranks a merged pool of 200–300 videos. These results are for 100, so quotas and gains still need measuring at 200 and 300.

| Channel | Alone | Lost if removed from the full set |
| --- | --- | --- |
| Popularity | 21.65% | 0.45 points |
| ItemCF | 36.20% | 0.99 points |
| Content | 17.63% | 0 |
| Two-tower | 38.68% | 3.46 points |

- **Popularity** gets no slots of its own but still fills short lists, mainly for people with no history.
- **Content** helps popularity on its own (22.20% in a separate three-channel run) and adds nothing once ItemCF is present, so it can be left out of this pool.
- **History** decides the gain. People with no earlier long view stay at popularity's 28.00%. People with one to four go from 21.72% to 38.53%.
- **The biggest hits lose out.** Recall on videos with more than 1,000 training impressions falls from 82.03% to 72.84%, while recall on videos with 101 to 1,000 rises from 1.13% to 32.93%.

These are offline results on videos that Kuaishou chose to show. In a check on the tuning days, ItemCF also retrieved more of the videos people were shown and did not long-view (20.9%, against 13.3% for popularity), so part of the gain is predicting what gets shown. An online claim would need a live test.

## Request an empty-profile feed

Run the popularity benchmark first, then use its existing output and the same catalog and split inputs.

```powershell
.\.venv\Scripts\recsys.exe feed --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --popularity-run runs/popularity-recent-v1 --as-of 2022-04-22
```

The JSON response returns up to 10 video IDs and their long-view counts from the last two training days. Ties go to the lower video ID. An earlier upload day or a prior training impression qualifies a video, and an explicit future upload date excludes it. The CLI interprets the supplied date as the start of the dataset's event day and checks that it follows the training window. If fewer videos qualify, the response includes the shortfall. It verifies the catalog and train file against the saved run and scans training once to establish earlier exposures. The result uses the offline KuaiRand catalog snapshot.

## Run the browser demo

A local, TikTok-style vertical feed. A new viewer can type interests or skip, then like, dismiss, and edit interests while scrolling. It uses popularity and topic matching only. The trained ranker is not connected.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[demo]"
.\.venv\Scripts\recsys.exe fetch-metadata --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir data/raw/kuairand-supplement-pure
.\.venv\Scripts\recsys.exe build-demo --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --popularity-run runs/popularity-recent-v1 --metadata-dir data/raw/kuairand-supplement-pure --as-of 2022-04-22 --output runs/demo-v1/bundle.json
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

The CPU factorization machine predicts `long_view` from five categorical fields: user, video, author, feed tab, and a video-duration decile. It learns the duration cutoffs and category vocabularies from standard training only. Unknown categories use reserved field-specific slots. The comparator is the training video long-view rate smoothed toward the global rate with 20 prior impressions.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[ranking]"
.\.venv\Scripts\recsys.exe benchmark-ranking --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir runs/ranking-pure-v1
```

Both methods score every standard validation impression in source order, including repeat exposures. The benchmark uses stable source-order tie breaking for nDCG@5 and half-credit for tied scores in AUC. nDCG@5 averages all users, with zero for users without positives. GAUC averages users with both classes, weighted by their positive counts. The selection metric is the mean of GAUC and nDCG@5. Validation selects the retained epoch. Test logs stay sealed. [TechJam protocol](https://github.com/TimSeah/TikTokTechJam2026/blob/main/docs/problem_statement.md#24-available-resources--data) · [Starter-kit details](https://github.com/DhairyaKakkar/TikTok-TechJam-2026/blob/main/NOTES_STARTER_KIT.md)

A completed run writes `metrics.json` with hyperparameters, input hashes, per-epoch metrics, validation slices, and paired user-bootstrap intervals. It saves the model arrays and encoder in `factorization_machine.npz`, and one row per impression in `validation_predictions.csv`. Use a new output directory for every run. These are logged-impression metrics and describe a different evaluation population from the retrieval Recall@100 benchmark.

### KuaiRand-Pure validation result

The seed-0 run trained on 1,141,112 impressions and scored all 124,909 validation impressions from 22,377 users. It selected epoch 7 of 11 and finished in 104 seconds on CPU.

| Model | GAUC | nDCG@5 | Mean |
| --- | ---: | ---: | ---: |
| Smoothed item popularity | 0.6387 | 0.5227 | 0.5807 |
| Local factorization machine | 0.6671 | 0.5358 | 0.6015 |
| Published TechJam validation reference | 0.6674 | 0.5357 | 0.6016 |

The local model improved the mean by **0.0207**, with a **95% paired user-bootstrap interval of +0.0184 to +0.0232** for the fixed checkpoint on this validation set. Those intervals describe the observed validation population after epoch selection. The overall gain did not hold on every surface. Tab 4 had validation nDCG@5 of 0.5457 for the FM and 0.5467 for popularity across 7,877 impressions. The [run metrics](runs/ranking-pure-v1/metrics.json) contain all duration and surface slices. All 124,909 logits reproduced from the saved weights and encoder. [Published TechJam reference](https://github.com/TimSeah/TikTokTechJam2026/blob/main/docs/problem_statement.md#24-available-resources--data)
## Explore KuaiRand-Pure

Open [the executed notebook](notebooks/kuairand_pure_eda.ipynb) in VS Code or Jupyter to see the charts and aggregated results. The [EDA report](docs/reports/kuairand_pure_eda.md) explains the findings and the follow-up experiments they motivate.

For a fresh run, prepare the splits and popularity artifacts using the commands above. Install the analysis dependencies in the Python environment you select as the notebook kernel.

```powershell
.\.venv\Scripts\python.exe -m pip install pandas numpy matplotlib ipykernel
```

Select that kernel and choose **Run All**. The notebook reads the standard training and validation logs and the popularity artifacts from the paths above. It checks the benchmark input hashes before producing results.

## Project documents

The [documentation index](docs/README.md) lists the reports. [AGENTS.md](AGENTS.md) defines coding and experiment practices.
