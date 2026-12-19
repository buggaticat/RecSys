# RecSys

A CPU-first short-video recommender project on KuaiRand. The initial benchmark uses KuaiRand-Pure to test candidate retrieval, long-view ranking, and transfer from standard to randomized exposures.

## Setup on Windows

From the repository root, with Python 3.11 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\recsys.exe --help
```

The CLI currently supports help and version checks. The first implementation milestone is a chronological standard-log split and a reproducible popularity evaluation on a small KuaiRand-Pure sample.

## Project documents

- [Agent instructions](AGENTS.md) define coding and experiment practices.
