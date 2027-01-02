"""Score a saved retrieval pool and keep the best few videos, as a ranker would.

The fine ranker is not built yet, so a two-tower stands in for it. A later ranker can write the same
file, and the re-ranking comparison runs on it unchanged.
"""

import json
import sys
from collections.abc import Callable
from pathlib import Path
from time import perf_counter

import numpy as np
import torch

from recsys.data.impression_log import Requests, read_log
from recsys.data.splits import TRAIN, VALIDATION, WINDOWS
from recsys.data.video_categories import read_topics
from recsys.data.video_inputs import read_video_inputs
from recsys.data.watch_history import History
from recsys.re_ranking.scored_candidates import FILE, Candidates, catalog_positions, validation_requests
from recsys.retrieval.channels.popularity import long_view_counts
from recsys.retrieval.channels.two_tower import TwoTowerChannel, TwoTowerChannelConfig
from recsys.run_folders import InputFiles, fingerprint, publish_directory, require_new, source_fingerprints, write_json

BLOCK = 512


def score_candidates(
    splits_dir: Path, catalog_path: Path, metadata_dir: Path, retrieval_run: Path, output_dir: Path, keep: int = 30,
    say: Callable[[str], None] = lambda message: None,
) -> dict:
    """Refit the two-tower that `retrieval_run` chose, score that run's pool, and save the top `keep`."""
    require_new(output_dir)
    if keep < 1:
        raise ValueError("Keep at least one candidate.")
    started = perf_counter()
    inputs = InputFiles({
        TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv",
        "video_catalog": catalog_path, "video_topics": metadata_dir / "video_text.csv",
    })
    pool_path = retrieval_run / "validation_pool.npz"
    run = json.loads((retrieval_run / "metrics.json").read_text(encoding="utf-8"))
    if run["inputs"] != inputs.record or run["artifacts"][pool_path.name] != fingerprint(pool_path):
        raise ValueError(f"{retrieval_run.name} was made from different files.")
    if "two_tower" not in run["channels"]:
        raise ValueError(f"{retrieval_run.name} has no two-tower to refit.")
    source = source_fingerprints("data", "models", "re_ranking", "retrieval")
    log, topics = read_log(splits_dir, catalog_path), read_topics(catalog_path, metadata_dir)
    requests, training = validation_requests(log), log.window(0, WINDOWS[TRAIN][2])
    with np.load(pool_path) as saved:
        if saved["impression_id"].astype(str).tolist() != requests.impression_id.tolist():
            raise ValueError("The pool and the validation log list different requests.")
        pool = catalog_positions(log.video_ids, saved["video_id"])

    epochs = run["channels"]["two_tower"]["chosen"]["epochs"]
    say(f"Training the two-tower for {epochs} epochs")
    config = TwoTowerChannelConfig(**run["channel_configs"]["two_tower"])
    channel = TwoTowerChannel(read_video_inputs(catalog_path, topics), config, run["config"]["seed"], epochs)
    model = channel.fit(log, training).model
    history = History(log, log.long_view)
    popular = np.log1p(long_view_counts(log, training))
    candidates = _best(pool, requests, history, model, popular, keep, log.video_ids)
    inputs.check_unchanged()

    listed = (candidates.video_id == log.video_ids[requests.target][:, None]) & (requests.target >= 0)[:, None]
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "evaluation_split": VALIDATION, "inputs": inputs.record,
        "scored_by": "two_tower", "about": "A stand-in until the fine ranker exists. Requests with no earlier long "
                                           "view are scored by training popularity.",
        "retrieval_run": {"name": retrieval_run.name, "pool_sha256": run["artifacts"][pool_path.name]},
        "epochs": epochs, "keep": keep, "requests": len(requests),
        "requests_without_history": int((~history.exists_for(requests)).sum()),
        "short_lists": int((candidates.video_id[:, -1] < 0).sum()),
        "pool_recall": float(((pool == requests.target[:, None]) & (pool >= 0)).any(axis=1).mean()),
        "kept_recall": float(listed.any(axis=1).mean()),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "torch": torch.__version__,
                        "gpu": torch.cuda.get_device_name() if torch.cuda.is_available() else None},
        "implementation_sha256": source,
    }
    with publish_directory(output_dir) as pending:
        candidates.save(pending / FILE)
        report["artifacts"] = {FILE: fingerprint(pending / FILE)}
        report["elapsed_seconds"] = round(perf_counter() - started, 1)
        write_json(pending / "metrics.json", report)
    return report


def _best(pool: np.ndarray, requests: Requests, history: History, model, popular: np.ndarray, keep: int,
          video_ids: np.ndarray) -> Candidates:
    pool = pool[:, :max(keep, int((pool >= 0).sum(axis=1).max()))]
    users, videos, known = model.user_vectors(requests, history), model.video_vectors(), history.exists_for(requests)
    kept = np.empty((len(pool), min(keep, pool.shape[1])), dtype=np.int64)
    best = np.empty(kept.shape)
    for start in range(0, len(pool), BLOCK):
        rows = slice(start, start + BLOCK)
        found = pool[rows]
        scores = np.where(known[rows, None], np.einsum("rd,rcd->rc", users[rows], videos[found]), popular[found])
        scores = np.where(found >= 0, scores, -np.inf)
        order = np.argsort(-scores, axis=1, kind="stable")[:, :keep]
        kept[rows], best[rows] = (np.take_along_axis(values, order, axis=1) for values in (found, scores))
    return Candidates(requests.impression_id, np.where(kept >= 0, video_ids[kept], -1), best)
