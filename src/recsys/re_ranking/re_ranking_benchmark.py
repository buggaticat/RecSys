"""Compare MMR, DPP, and SSD on the same scored candidates."""

import json
import sys
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

from recsys.data.impression_log import read_log
from recsys.data.splits import TRAIN, VALIDATION
from recsys.data.video_categories import read_topics
from recsys.evaluation.recall_metrics import UserBootstrap
from recsys.ranking.factorization_machine_inputs import read_authors
from recsys.re_ranking.mmr_dpp_ssd import METHODS, rerank
from recsys.re_ranking.scored_candidates import FILE, Candidates, catalog_positions, validation_requests
from recsys.re_ranking.video_similarity import SimilarityWeights, VideoTraits, same
from recsys.run_folders import InputFiles, fingerprint, publish_directory, require_new, source_fingerprints, write_json
from recsys.thread_pool import in_threads

BLOCK = 128  # Requests handled together. Each thread holds one block.
SCORE_ORDER = "score order"
TIMED_REQUESTS = 500
ABOUT = (
    "`recall` is the share of requests whose logged long view is on the page. It only credits the one video "
    "Kuaishou showed, so it measures what variety costs and cannot show that people like the variety. "
    "`variety` is the mean of 1 - similarity over the page's pairs. `at_equal_variety` blends the two nearest "
    "weights of each method to land on the same variety, then compares recall on the same resampled users."
)


@dataclass(frozen=True)
class MethodWeights:
    mmr: list[float]
    dpp: list[float]
    ssd: list[float]


@dataclass(frozen=True)
class ReRankingConfig:
    """`configs/re_ranking.yaml` explains each setting."""

    slots: int
    similarity: SimilarityWeights
    ssd_window: int
    weights: MethodWeights
    compare_at: list[float]

    def __post_init__(self) -> None:
        if self.slots < 2 or self.ssd_window < 1:
            raise ValueError("A page needs at least 2 slots, and ssd_window must be positive.")
        for name, tried in asdict(self.weights).items():
            if tried != sorted(set(tried)) or not 0 < tried[0] <= tried[-1] <= 1:
                raise ValueError(f"List the {name} weights in rising order, above 0 and up to 1.")
        if not all(0 < share <= 1 for share in self.compare_at):
            raise ValueError("compare_at holds shares above 0 and up to 1.")


@dataclass
class PageMeasures:
    """One value per request for each measure, for one method at one weight."""

    recall: np.ndarray
    ndcg: np.ndarray
    variety: np.ndarray
    topics: np.ndarray  # Different main categories on the page. Unknown ones are not counted.
    creators: np.ndarray
    same_topic_next: np.ndarray  # Neighbouring videos that share a main category.


def measure(page: np.ndarray, videos: np.ndarray, target: np.ndarray, similarity: np.ndarray,
            traits: VideoTraits) -> PageMeasures:
    """`page` holds candidate positions, and `videos` and `target` hold catalog positions."""
    row, slots = np.arange(len(page))[:, None], page.shape[1]
    filled = page >= 0
    shown = np.where(filled, videos[row, page], -1)
    hit = filled & (shown == target[:, None])
    topic, creator = (np.where(filled, trait[shown], 0) for trait in (traits.topic, traits.creator))
    pairs = (filled[:, :, None] & filled[:, None, :])[:, *np.triu_indices(slots, 1)]
    distance = 1 - similarity[row[:, :, None], page[:, :, None], page[:, None, :]][:, *np.triu_indices(slots, 1)]
    return PageMeasures(
        hit.any(axis=1).astype(float), (hit / np.log2(np.arange(slots) + 2)).sum(axis=1),
        (distance * pairs).sum(axis=1) / np.maximum(pairs.sum(axis=1), 1),
        _distinct(topic), _distinct(creator), same(topic)[:, np.arange(slots - 1), np.arange(1, slots)].sum(axis=1))


def _distinct(values: np.ndarray) -> np.ndarray:
    ordered = np.sort(values, axis=1)
    return ((ordered > 0) & (np.diff(ordered, axis=1, prepend=0) > 0)).sum(axis=1)


def benchmark_re_ranking(
    splits_dir: Path, catalog_path: Path, metadata_dir: Path, candidates_run: Path, output_dir: Path,
    config: ReRankingConfig, seed: int = 0, replicates: int = 2000, say: Callable[[str], None] = lambda message: None,
) -> dict:
    """Fill every page with each method at each weight, and publish what variety costs in recall."""
    require_new(output_dir)
    started = perf_counter()
    inputs = InputFiles({
        TRAIN: splits_dir / f"{TRAIN}.csv", VALIDATION: splits_dir / f"{VALIDATION}.csv", "video_catalog": catalog_path,
        "video_topics": metadata_dir / "video_text.csv", "candidates": candidates_run / FILE,
    })
    scored = json.loads((candidates_run / "metrics.json").read_text(encoding="utf-8"))
    if scored["inputs"] != {name: file for name, file in inputs.record.items() if name != "candidates"}:
        raise ValueError(f"{candidates_run.name} was made from different files.")
    source = source_fingerprints("data", "evaluation", "ranking", "re_ranking")
    candidates, log = Candidates.load(candidates_run / FILE), read_log(splits_dir, catalog_path)
    requests = validation_requests(log)
    if candidates.impression_id.tolist() != requests.impression_id.tolist():
        raise ValueError("The candidates and the validation log list different requests.")
    if candidates.video_id.shape[1] < config.slots:
        raise ValueError("There are fewer candidates than slots.")
    traits = VideoTraits.build(log.video_ids, read_topics(catalog_path, metadata_dir), read_authors(catalog_path))
    videos = catalog_positions(log.video_ids, candidates.video_id)

    comparison = Comparison(videos, candidates.score, requests.target, traits, config)
    runs, pages = comparison.run_all()
    for label, run in runs.items():
        say(f"{label}: recall {run.recall.mean():.4f}, variety {run.variety.mean():.4f}")
    bootstrap = UserBootstrap(requests.user, seed, replicates)
    base = runs[SCORE_ORDER]
    report = {
        "schema_version": 1, "dataset": "KuaiRand-Pure", "evaluation_split": VALIDATION, "about": ABOUT,
        "inputs": inputs.record, "scored_by": scored["scored_by"], "candidates_run": candidates_run.name,
        "config": asdict(config), "seed": seed, "replicates": replicates, "requests": len(requests),
        "users": bootstrap.users, "candidates_per_request": int(videos.shape[1]),
        "requests_with_target_in_candidates": int(
            ((videos == requests.target[:, None]) & (videos >= 0)).any(axis=1).sum()),
        "known_share_of_candidates": {
            "topic": float((traits.topic[videos[videos >= 0]] > 0).mean()),
            "creator": float((traits.creator[videos[videos >= 0]] > 0).mean())},
        "runs": {label: {name: float(values.mean()) for name, values in vars(run).items()}
                 | {"recall_change": _change(run.recall - base.recall, bootstrap)} for label, run in runs.items()},
        "at_equal_variety": at_equal_variety(runs, config, bootstrap),
        "milliseconds_per_request": comparison.time_single_requests(),
        "environment": {"python": sys.version.split()[0], "numpy": np.__version__, "device": "cpu"},
        "implementation_sha256": source,
    }
    inputs.check_unchanged()
    with publish_directory(output_dir) as pending:
        np.savez_compressed(pending / "validation_pages.npz", impression_id=candidates.impression_id.astype("S"),
                            **pages)
        report["artifacts"] = {path.name: fingerprint(path) for path in sorted(pending.iterdir())}
        report["elapsed_seconds"] = round(perf_counter() - started, 1)
        write_json(pending / "metrics.json", report)
    return report


@dataclass
class Comparison:
    """The requests every method is run on."""

    videos: np.ndarray  # Catalog positions, padded with -1.
    scores: np.ndarray
    target: np.ndarray
    traits: VideoTraits
    config: ReRankingConfig

    def run_all(self) -> tuple[dict[str, PageMeasures], dict[str, np.ndarray]]:
        """Return the measures and the pages, as candidate positions, of score order and of every method and weight."""
        settings = {SCORE_ORDER: ("mmr", 0.0)}
        for method, weights in asdict(self.config.weights).items():
            settings |= {_label(method, weight): (method, weight) for weight in weights}

        def block(start: int) -> dict[str, tuple[np.ndarray, dict[str, np.ndarray]]]:
            rows = slice(start, start + BLOCK)
            videos, target = self.videos[rows], self.target[rows]
            similarity = self.traits.similarity(videos, self.config.similarity)
            pages = {label: self._page(*setting, self.scores[rows], similarity) for label, setting in settings.items()}
            return {label: (page.astype(np.int16), vars(measure(page, videos, target, similarity, self.traits)))
                    for label, page in pages.items()}

        blocks = in_threads(block, range(0, len(self.videos), BLOCK))
        measures = {label: PageMeasures(**{name: np.concatenate([done[label][1][name] for done in blocks])
                                           for name in blocks[0][label][1]}) for label in settings}
        return measures, {label: np.concatenate([done[label][0] for done in blocks]) for label in settings}

    def _page(self, method: str, weight: float, scores: np.ndarray, similarity: np.ndarray) -> np.ndarray:
        return rerank(method, scores, similarity, weight, self.config.slots, self.config.ssd_window)

    def time_single_requests(self) -> dict:
        """Time one request at a time, including its similarities, as the feed would run it."""
        report = {}
        for method in METHODS:
            taken = []
            for row in range(min(TIMED_REQUESTS, len(self.videos))):
                begin = perf_counter()
                similarity = self.traits.similarity(self.videos[row:row + 1], self.config.similarity)
                self._page(method, 0.5, self.scores[row:row + 1], similarity)
                taken.append(1000 * (perf_counter() - begin))
            report[method] = {f"p{p}": round(float(np.percentile(taken, p)), 3) for p in (50, 95)}
        return report


def at_equal_variety(runs: dict[str, PageMeasures], config: ReRankingConfig, bootstrap: UserBootstrap) -> dict:
    """Compare the methods' recall where their pages are equally varied on average."""
    base = runs[SCORE_ORDER]
    ladders = {method: [base, *(runs[_label(method, weight)] for weight in weights)]
               for method, weights in asdict(config.weights).items()}
    floor = float(base.variety.mean())
    reachable = min(max(float(run.variety.mean()) for run in ladder) for ladder in ladders.values())
    report = {"score_order_variety": floor, "variety_all_can_reach": reachable, "levels": {}}
    if reachable <= floor:
        return report
    for share in config.compare_at:
        level = floor + share * (reachable - floor)
        blends = {method: _blend(ladder, level) for method, ladder in ladders.items()}
        report["levels"][str(share)] = {
            "variety": level,
            "methods": {method: {"recall": float(blend["recall"].mean()), "ndcg": float(blend["ndcg"].mean()),
                                 "topics": float(blend["topics"].mean()), "creators": float(blend["creators"].mean()),
                                 "recall_versus_score_order": _change(blend["recall"] - base.recall, bootstrap)}
                        for method, blend in blends.items()},
            "recall_differences": {f"{first} - {second}": _change(
                                       blends[first]["recall"] - blends[second]["recall"], bootstrap)
                                   for first, second in (("dpp", "mmr"), ("ssd", "mmr"), ("ssd", "dpp"))},
        }
    return report


def _blend(ladder: list[PageMeasures], level: float) -> dict[str, np.ndarray]:
    """Mix the two neighbouring weights around `level`, as if each request picked one of them at random."""
    variety = [float(run.variety.mean()) for run in ladder]
    above = next(place for place, value in enumerate(variety) if value >= level - 1e-12)
    if above == 0:
        return vars(ladder[0])
    low, high = vars(ladder[above - 1]), vars(ladder[above])
    share = min(1.0, (level - variety[above - 1]) / (variety[above] - variety[above - 1]))
    return {name: (1 - share) * low[name] + share * high[name] for name in low}


def _change(difference: np.ndarray, bootstrap: UserBootstrap) -> dict:
    return {"difference": float(difference.mean()),
            "ci95": bootstrap.interval(difference, np.ones(len(difference), dtype=bool))}


def _label(method: str, weight: float) -> str:
    return f"{method} {weight:g}"
