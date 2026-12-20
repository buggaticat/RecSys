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

The command writes four CSVs and a `manifest.json` with input SHA-256 hashes and the impression, user, item, and long-view counts for each split. It preserves the input columns and assigns each impression a stable source-record ID. The output directory must be new. Use the standard training and validation files for model development and reserve both test files for final evaluation.

## Run the popularity benchmark

```powershell
.\.venv\Scripts\recsys.exe benchmark-popularity --splits-dir data/processed/kuairand-pure-v1 --catalog data/raw/kuairand-pure/video_features_basic_pure.csv --output-dir runs/popularity-pure-v1
```

Each standard-validation long view gives one query and one observed target. The scorer ranks catalog videos by training long-view count, breaking ties by ascending video ID. A video is eligible when its upload day precedes the query day or it appeared in a strictly earlier standard impression. Validation labels determine the targets and leave the popularity counts fixed.

The run saves `popularity.csv`, one result for each validation target in `validation_predictions.csv`, and input checksums, candidate coverage, and Recall@100 in `metrics.json`. The report shows recall across all positive queries and among eligible targets. Use a new output directory for each run.

The reference run on full Pure standard validation achieved **20.65% Recall@100** with 8,081 hits across 39,132 long-view impressions. All validation targets were eligible and every query received 100 candidates.

## Project documents

- [Agent instructions](AGENTS.md) define coding and experiment practices.
