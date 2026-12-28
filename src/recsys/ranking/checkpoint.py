"""Save and load the factorization machine together with its feature encoder."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from recsys.models.factorization_machine import FactorizationMachine
from recsys.ranking.features import FIELDS, FeatureEncoder

CHECKPOINT = "factorization_machine.npz"


@dataclass(frozen=True)
class Ranker:
    encoder: FeatureEncoder
    model: FactorizationMachine

    def score(self, rows: np.ndarray) -> np.ndarray:
        """Return one long-view logit for each row with the raw feature fields."""
        return self.model.predict(self.encoder.transform(rows)[0])


def save_ranker(folder: Path, ranker: Ranker) -> None:
    encoder, model = ranker.encoder, ranker.model
    categories = {f"{field}_keys": keys for field, keys in zip(FIELDS, encoder.categories, strict=True)}
    codes = {f"{field}_codes": ids for field, ids in zip(FIELDS, encoder.codes, strict=True)}
    np.savez_compressed(folder / CHECKPOINT, weights=model.weights, factors=model.factors,
                        bias=model.bias, duration_edges=encoder.duration_edges, **categories, **codes)


def load_ranker(folder: Path) -> Ranker:
    with np.load(folder / CHECKPOINT) as saved:
        encoder = FeatureEncoder(saved["duration_edges"], tuple(saved[f"{field}_keys"] for field in FIELDS),
                                 tuple(saved[f"{field}_codes"] for field in FIELDS))
        model = FactorizationMachine(*saved["factors"].shape, learning_rate=0.0, seed=0)
        model.weights, model.factors, model.bias = saved["weights"], saved["factors"], saved["bias"]
    if len(model.weights) != encoder.size:
        raise ValueError(f"{CHECKPOINT}: the encoder and the weights have different sizes.")
    return Ranker(encoder, model)
