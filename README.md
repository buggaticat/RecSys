# RecSys

A CPU-first short-video recommender project on KuaiRand. The initial benchmark uses KuaiRand-Pure to test candidate retrieval, long-view ranking, and transfer from standard to randomized exposures.

## Setup on Windows

From the repository root, with Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\recsys.exe --help
```

## Prepare the Phase 1 dataset

Download and unpack the official [KuaiRand-Pure archive](https://zenodo.org/records/10439422). Pass the directory containing its three impression log CSVs to the CLI. For the local layout below, keep the CSVs under `data/raw/kuairand-pure`.

```powershell
.\.venv\Scripts\recsys.exe prepare-splits --raw-dir data/raw/kuairand-pure --output-dir data/processed/kuairand-pure-v1
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The demo API tests also need `python -m pip install -e ".[demo,test]"` and are skipped without it.

The command writes four CSVs and a `manifest.json` with input SHA-256 hashes and the impression, user, item, and long-view counts for each split. It preserves the input columns and assigns each impression a stable source-record ID. The output directory must be new. Use the standard training and validation files for model development and reserve both test files for final evaluation.

## Run the popularity benchmark

```powershell
.\.venv\Scripts\recsys.exe benchmark-popularity --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir runs/popularity-pure-v1
```

Each standard-validation long view gives one query and one observed target. The scorer ranks catalog videos by training long-view count, breaking ties by ascending video ID. A video is eligible when its upload day precedes the query day or it appeared in a strictly earlier standard impression. Validation labels determine the targets and leave the popularity counts fixed.

The run saves `popularity.csv`, one result for each validation target in `validation_predictions.csv`, and input checksums, candidate coverage, and Recall@100 in `metrics.json`. The report shows recall across all positive queries and among eligible targets. Use a new output directory for each run.

The reference run on full Pure standard validation achieved **20.65% Recall@100** with 8,081 hits across 39,132 long-view impressions. All validation targets were eligible and every query received 100 candidates.

Add `--hide-seen` to apply the hard filter that runs between retrieval and pre-ranking. It skips videos shown to the same user strictly before the query and reads further down the list to fill the pool. `metrics.json` reports how many videos each rule removed per query, how many targets were hidden, and recall at 100, 200, and 300 up to `--k`.

```powershell
.\.venv\Scripts\recsys.exe benchmark-popularity --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --k 300 --hide-seen --output-dir runs/popularity-pool300-hide-seen-v1
```

| Pool size | No filter | Seen videos hidden |
| --- | ---: | ---: |
| 100 | 20.65% | 21.65% |
| 200 | 29.26% | 30.16% |
| 300 | 35.99% | 37.22% |

## Request an empty-profile feed

Run the popularity benchmark first, then use its existing output and the same catalog and split inputs.

```powershell
.\.venv\Scripts\recsys.exe feed --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --popularity-run runs/popularity-pure-v1 --as-of 2022-04-22
```

The JSON response returns up to 10 video IDs and their training long-view counts. Ties go to the lower video ID. An earlier upload day or a prior training impression qualifies a video, and an explicit future upload date excludes it. The CLI interprets the supplied date as the start of the dataset's event day and checks that it follows the training window. If fewer videos qualify, the response includes the shortfall. It verifies the catalog and train file against the saved run and scans training once to establish earlier exposures. The result uses the offline KuaiRand catalog snapshot.

## Run the browser demo

A local, TikTok-style vertical feed. A new viewer can type interests or skip, then like, dismiss, and edit interests while scrolling. It uses popularity and topic matching only. The trained ranker is not connected.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[demo]"
.\.venv\Scripts\recsys.exe fetch-metadata --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir data/raw/kuairand-supplement-pure
.\.venv\Scripts\recsys.exe build-demo --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --popularity-run runs/popularity-pure-v1 --metadata-dir data/raw/kuairand-supplement-pure --as-of 2022-04-22 --output runs/demo-v1/bundle.json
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

Open [the executed notebook](notebooks/kuairand_pure_eda.ipynb) in VS Code or Jupyter to see the charts and aggregated results. The [EDA report](notebooks/KUAIRAND_PURE_EDA_REPORT.md) explains the findings and the follow-up experiments they motivate.

For a fresh run, prepare the splits and popularity artifacts using the commands above. Install the analysis dependencies in the Python environment you select as the notebook kernel.

```powershell
.\.venv\Scripts\python.exe -m pip install pandas numpy matplotlib ipykernel
```

Select that kernel and choose **Run All**. The notebook reads the standard training and validation logs and the popularity artifacts from the paths above. It checks the benchmark input hashes before producing results.

## Project documents

- [Progress report](reports/progress_report/report.pdf) presents the approach and results so far, with charts. The LaTeX source and chart script are in the same folder.
- [Agent instructions](AGENTS.md) define coding and experiment practices.
