# Architecture

A map of the repository: what each file does, which command runs it, and where to make common changes. Results are in the [README](../README.md) and the [progress report](reports/progress_report/report.pdf).

## How a feed is made

```text
4 retrieval channels ──> merge ──> filter ──> pre-ranking ──> ranking ──> re-ranking ──> 10 videos
popularity, itemcf,      one       hide       ~300 to 30      score 30    add variety
content, two_tower       pool      seen                       carefully
```

| Stage | Folder | State |
| --- | --- | --- |
| Retrieval | `retrieval/` | Built: four channels, 150 videos each |
| Filtering | `filtering/` | Built |
| Pre-ranking | none yet | Not built. It can reuse `models/two_tower.py` with `LabelLogLoss` |
| Ranking | `ranking/` | Two rankers: the factorization machine, which scores best so far, and LightGBM. A neural ranker is not built |
| Re-ranking | `re_ranking/` | MMR, DPP, and SSD compared. Scores come from a stand-in until a ranker is connected |
| Demo | `demo/` | Runs on popularity and topics. The trained models are not connected to it |

Stages are run and scored separately for now. Each command reads files, and writes a new folder under `runs/`.

## Commands

Run them as `recsys <command>`. `cli.py` only parses arguments and calls one function.

| Command | Code it runs | Settings |
| --- | --- | --- |
| `prepare-splits` | `data/splits.py` | |
| `fetch-metadata` | `data/captions_and_categories.py` | |
| `benchmark-popularity` | `retrieval/popularity_benchmark.py` | `configs/popularity.yaml` |
| `benchmark-retrieval` | `retrieval/channel_benchmark.py` | `configs/retrieval.yaml` |
| `benchmark-ranking` | `ranking/factorization_machine_benchmark.py` | In the code |
| `benchmark-lightgbm` | `ranking/light_gbm_benchmark.py` | `configs/light_gbm.yaml` |
| `score-candidates` | `re_ranking/stand_in_ranker.py` | `configs/retrieval.yaml`, as saved in the retrieval run |
| `benchmark-re-ranking` | `re_ranking/re_ranking_benchmark.py` | `configs/re_ranking.yaml` |
| `feed` | `serving/popularity_feed.py` | |
| `build-demo`, `demo` | `demo/video_cards.py`, `demo/app.py` | |

Some commands need the output of another: `benchmark-lightgbm` reads a `benchmark-ranking` run, `score-candidates` reads a `benchmark-retrieval` run, and `benchmark-re-ranking` reads a `score-candidates` run.

## Files in `src/recsys`

### Retrieval: pick a few hundred videos from the whole catalog

| File | What it does |
| --- | --- |
| `retrieval/channels/channel_interface.py` | What every channel must provide: `fit`, then `score` or `nearest` |
| `retrieval/channels/popularity.py` | Most long-viewed videos |
| `retrieval/channels/itemcf.py` | Videos that the same people also long-viewed |
| `retrieval/channels/content.py` | Popular videos on the topics a person watches |
| `retrieval/channels/two_tower.py` | Nearest videos to the person's vector, using `models/two_tower.py` |
| `retrieval/recent_popularity.py` | Running count of long views over the last days |
| `retrieval/top_k_search.py` | Finds the best k videos for each request |
| `retrieval/merge_channels.py` | Combines the channels' lists into one pool |
| `retrieval/channel_tuning.py` | Tries settings or epochs on held-out days |
| `retrieval/channel_comparison.py` | Scores channels added in order, alone, and left out |
| `retrieval/channel_benchmark.py` | Entry point: reads inputs, runs the comparison, saves the run |
| `retrieval/popularity_benchmark.py` | Entry point for the popularity baseline alone |

### Filtering: hide videos that must not be shown

| File | What it does |
| --- | --- |
| `filtering/filter_one_request.py` | The rules, for one live request |
| `filtering/filter_many_requests.py` | The same rules for many requests at once, used offline |

### Ranking: score a short list carefully

| File | What it does |
| --- | --- |
| `ranking/factorization_machine_inputs.py` | Turns user, video, creator, tab, and length into category codes |
| `ranking/factorization_machine_benchmark.py` | Entry point: trains the factorization machine and both popularity scores |
| `ranking/light_gbm_inputs.py` | Counts watch history with DuckDB. All videos in a list share one snapshot, or the answers leak |
| `ranking/light_gbm.py` | Settings, training lists, tuning, and training for LightGBM |
| `ranking/light_gbm_benchmark.py` | Entry point: tunes both objectives, compares them with the baselines, saves the models |

### Re-ranking: turn scored videos into a varied page

| File | What it does |
| --- | --- |
| `re_ranking/mmr_dpp_ssd.py` | The three methods |
| `re_ranking/video_similarity.py` | How alike two videos are |
| `re_ranking/stand_in_ranker.py` | Scores a pool with the two-tower until a ranker is connected |
| `re_ranking/scored_candidates.py` | The file format between the ranker and re-ranking |
| `re_ranking/re_ranking_benchmark.py` | Entry point: compares the methods at equal variety |

### Models: trainable, and unaware of the stage using them

| File | What it does |
| --- | --- |
| `models/two_tower.py` | The two-tower model, with a transformer over watch history |
| `models/two_tower_objectives.py` | What it learns: the next long view, or the long-view label |
| `models/watch_history_windows.py` | Cuts long histories into pieces the transformer can read |
| `models/factorization_machine.py` | The factorization machine, in NumPy |

LightGBM is a library, so it has no file here.

### Data: everything that reads KuaiRand

| File | What it does |
| --- | --- |
| `data/splits.py` | Splits the logs by date, and defines the split dates |
| `data/impression_log.py` | Loads train and validation as arrays (`Log`), and makes `Requests` from them |
| `data/watch_history.py` | What a person did strictly before each request |
| `data/catalog.py` | Loads the video catalog and says when a video may be shown |
| `data/video_inputs.py` | Each video's creator, labels, length, and upload type as codes |
| `data/video_categories.py` | Each video's categories and tags, as a dictionary, a vector, or one main category |
| `data/interest_topics.py` | Matches typed interests, in English or Chinese, to topics |
| `data/captions_and_categories.py` | Downloads captions and category names |

### Evaluation: metrics shared by every stage

| File | What it does |
| --- | --- |
| `evaluation/recall_metrics.py` | Recall for retrieval, with 95% intervals |
| `evaluation/ranking_metrics.py` | GAUC and nDCG@5 for ranking, with 95% intervals |

### Serving and demo

| File | What it does |
| --- | --- |
| `serving/popularity_feed.py` | The default feed for a new viewer |
| `demo/app.py` | Web server and API |
| `demo/feed_page.py` | Chooses each page from interests, activity, and popularity |
| `demo/video_cards.py` | Prepares the video cards before the demo starts |
| `demo/session_store.py` | Saves viewers' activity in SQLite |
| `demo/static/` | The page itself: HTML, CSS, and JavaScript |

### Shared tools

| File | What it does |
| --- | --- |
| `cli.py` | The `recsys` command |
| `yaml_settings.py` | Loads a settings file and stops on any mistake in it |
| `run_folders.py` | Saves a run only if it finished, and records which inputs and code made it |
| `thread_pool.py` | Runs NumPy work on several cores |

## Where to make a change

| To do this | Go to |
| --- | --- |
| Change a setting | `configs/`. The comment beside each setting explains it |
| Add a retrieval channel | A new file in `retrieval/channels/`, then register it in `retrieval/channel_benchmark.py` |
| Change what gets hidden | Both files in `filtering/`. A test checks that they agree |
| Add an input to LightGBM | `GROUPS` and `build` in `ranking/light_gbm_inputs.py` |
| Add a ranker | `<name>_inputs.py`, `<name>.py`, and `<name>_benchmark.py` in `ranking/`. Score it with `evaluation/ranking_metrics.py` |
| Change the validation dates | `WINDOWS` in `data/splits.py` |
| Change what makes videos alike | `configs/re_ranking.yaml` for the weights, `re_ranking/video_similarity.py` for the rule |

## Rules the code relies on

- **Imports point one way.** Stages use `data`, `models`, and `evaluation`, and those never import a stage.
- **Only the past counts.** Every count and history stops strictly before the request. In ranking, all videos in a list share one snapshot.
- **The test files stay sealed.** `data/impression_log.py` opens only train and validation.
- **Tuning uses April 19–21.** April 22–28 is for comparing finished models.
- **Tests mirror the source.** `ranking/light_gbm_inputs.py` is tested by `tests/ranking/test_light_gbm_inputs.py`. Some tests cover several files.

Outside the package: `configs/` holds settings, `notebooks/` the data analysis, and `docs/` the documents. `data/` and `runs/` stay on the computer and out of Git.
