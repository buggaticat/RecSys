"""A two-tower model that any stage can train and score with.

The user tower reads recent long views with a transformer. The video tower reads what a video is.
Both return vectors of length 1, and score = user vector . video vector / temperature.

Retrieval trains it with `SampledSoftmax` and puts `video_vectors` in a search index. Pre-ranking can
train a separate copy with `LabelLogLoss` and call `score_candidates`.
"""

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
import torch
from torch import Tensor, nn
from torch.nn import functional

from recsys.data.impression_log import Requests
from recsys.data.video_inputs import LENGTHS, VideoInputs, shared_slots
from recsys.data.watch_history import History
from recsys.models import watch_history_windows
from recsys.models.two_tower_objectives import Objective
from recsys.models.watch_history_windows import GAPS, TABS, WATCHED_EDGES, Windows

ENCODE_USERS = 512
ENCODE_VIDEOS = 8192


@dataclass(frozen=True)
class TwoTowerConfig:
    """`configs/retrieval.yaml` explains each setting."""

    size: int
    id_size: int
    label_size: int
    video_layers: list[int]
    user_layers: list[int]
    history: int
    width: int
    blocks: int
    heads: int
    dropout: float
    temperature: float
    own_vector_views: int
    shared_video_slots: int
    shared_creator_slots: int
    batch: int
    per_window: int
    rate: float
    embedding_rate: float
    decay: float
    device: str

    def __post_init__(self) -> None:
        counts = (self.size, self.id_size, self.label_size, *self.video_layers, *self.user_layers, self.width,
                  self.blocks, self.heads, self.shared_video_slots, self.shared_creator_slots, self.batch,
                  self.per_window)
        if min(counts) < 1 or min(self.temperature, self.rate, self.embedding_rate) <= 0:
            raise ValueError("Two-tower sizes, rates and temperature must be positive.")
        if self.history < 2 or self.history % 2 or self.width % self.heads:
            raise ValueError("Two-tower history must be even, and heads must divide width.")
        if not 0 <= self.dropout < 1 or min(self.decay, self.own_vector_views) < 0:
            raise ValueError("Two-tower dropout must be in [0, 1), and decay and own_vector_views cannot be negative.")
        if self.device not in ("auto", "cpu", "cuda"):
            raise ValueError("Two-tower device must be auto, cpu or cuda.")


class VideoTable(nn.Module):
    """Look up everything known about a video. Both towers read videos through this one table."""

    def __init__(self, videos: VideoInputs, views: np.ndarray, config: TwoTowerConfig) -> None:
        super().__init__()
        creator_views = np.bincount(videos.creator, views, minlength=videos.creators)
        slot, slots = shared_slots(views, config.own_vector_views, config.shared_video_slots)
        creator_slot, creator_slots = shared_slots(creator_views, config.own_vector_views, config.shared_creator_slots)
        # These stay in normal memory, because a large catalog would crowd the GPU.
        self.columns = [torch.from_numpy(column.astype(np.int32)) for column in
                        (slot, creator_slot[videos.creator], videos.length, videos.upload_type, videos.labels)]
        self.id = nn.Embedding(slots, config.id_size)
        self.creator = nn.Embedding(creator_slots, config.id_size)
        self.length = nn.Embedding(LENGTHS, config.label_size)
        self.upload_type = nn.Embedding(videos.upload_types, config.label_size)
        self.labels = nn.EmbeddingBag(videos.label_count, config.label_size, mode="mean", padding_idx=0)
        for table in self.children():
            nn.init.normal_(table.weight, std=0.02)
        with torch.no_grad():
            self.labels.weight[0] = 0
        self.size = 2 * config.id_size + 3 * config.label_size

    def forward(self, item: Tensor) -> Tensor:
        distinct, place = torch.unique(item, return_inverse=True)
        rows = distinct.cpu()
        slot, creator, length, upload_type, labels = (column[rows].to(item.device).long() for column in self.columns)
        known = torch.cat([self.id(slot), self.creator(creator), self.length(length),
                           self.upload_type(upload_type), self.labels(labels)], dim=-1)
        return known[place]


def _layers(size_in: int, hidden: list[int], size_out: int, dropout: float) -> nn.Sequential:
    layers: list[nn.Module] = []
    for size in hidden:
        layers += [nn.Linear(size_in, size), nn.ReLU(), nn.Dropout(dropout)]
        size_in = size
    return nn.Sequential(*layers, nn.Linear(size_in, size_out))


class TwoTower(nn.Module):
    """`views` counts each catalog video's training long views, which decide who gets an ID vector of their own."""

    def __init__(self, videos: VideoInputs, views: np.ndarray, config: TwoTowerConfig, seed: int) -> None:
        super().__init__()
        self.config, self.catalog = config, len(videos)
        self._rng = np.random.default_rng(seed)
        torch.manual_seed(seed)
        self.table = VideoTable(videos, views, config)
        self.video_tower = _layers(self.table.size, config.video_layers, config.size, config.dropout)
        self.view = nn.Linear(self.table.size, config.width)
        self.watched = nn.Embedding(len(WATCHED_EDGES) + 1, config.width)
        self.gap = nn.Embedding(GAPS, config.width)
        self.position = nn.Embedding(config.history, config.width)
        block = nn.TransformerEncoderLayer(config.width, config.heads, 4 * config.width, config.dropout,
                                           activation="gelu", batch_first=True, norm_first=True)
        self.encoder = nn.TransformerEncoder(block, config.blocks, nn.LayerNorm(config.width),
                                             enable_nested_tensor=False)
        self.since = nn.Embedding(GAPS, config.label_size)
        self.hour = nn.Embedding(24, config.label_size)
        self.tab = nn.Embedding(TABS, config.label_size)
        self.user_tower = _layers(config.width + 3 * config.label_size, config.user_layers, config.size, config.dropout)
        for table in (self.watched, self.gap, self.position, self.since, self.hour, self.tab):
            nn.init.normal_(table.weight, std=0.02)
        gpu = config.device == "cuda" or (config.device == "auto" and torch.cuda.is_available())
        self.device = torch.device("cuda" if gpu else "cpu")
        self.to(self.device)

    def encode_users(self, windows: Windows) -> Tensor:
        """Return one vector for each request in `windows`."""
        length = windows.item.shape[1]
        position = torch.arange(length, device=self.device)
        views = (self.view(self.table(windows.item)) + self.watched(windows.watched) + self.gap(windows.gap)
                 + self.position(position))
        # Each view sees only itself and earlier ones, so one pass answers a request at every place.
        later = nn.Transformer.generate_square_subsequent_mask(length, device=self.device, dtype=views.dtype)
        read = self.encoder(views, mask=later, is_causal=True)[windows.window, windows.place]
        now = [self.since(windows.since), self.hour(windows.hour), self.tab(windows.tab)]
        return functional.normalize(self.user_tower(torch.cat([read, *now], dim=1)).float(), dim=1)

    def encode_videos(self, item: Tensor) -> Tensor:
        return functional.normalize(self.video_tower(self.table(item)).float(), dim=1)

    @torch.inference_mode()
    def user_vectors(self, requests: Requests, history: History) -> np.ndarray:
        """Return one vector per request. A request with no earlier long view gets zeros."""
        self.eval()
        vectors = np.zeros((len(requests), self.config.size), dtype=np.float32)
        known = np.flatnonzero(history.exists_for(requests))
        for first in range(0, len(known), ENCODE_USERS):
            rows = known[first:first + ENCODE_USERS]
            some = requests[rows]
            start, place = watch_history_windows.latest(some, history, self.config.history)
            with self._fast():
                vectors[rows] = self.encode_users(self._load(some, history, start, place)).cpu().numpy()
        return vectors

    @torch.inference_mode()
    def video_vectors(self) -> np.ndarray:
        """Return one vector per catalog video."""
        self.eval()
        vectors = np.empty((self.catalog, self.config.size), dtype=np.float32)
        for first in range(0, self.catalog, ENCODE_VIDEOS):
            item = torch.arange(first, min(first + ENCODE_VIDEOS, self.catalog), device=self.device)
            with self._fast():
                vectors[first:first + ENCODE_VIDEOS] = self.encode_videos(item).cpu().numpy()
        return vectors

    def score_candidates(self, requests: Requests, history: History, candidates: np.ndarray) -> np.ndarray:
        """Score one row of candidate videos per request. Padding (-1) scores -inf."""
        users, videos = self.user_vectors(requests, history), self.video_vectors()
        scores = np.einsum("rd,rcd->rc", users, videos[candidates]) / self.config.temperature
        return np.where(candidates >= 0, scores, -np.inf)

    def train_epochs(self, requests: Requests, history: History, objective: Objective, epochs: int) -> Iterator[float]:
        """Yield the mean loss after each epoch. The model is usable between epochs.

        Every request needs at least one earlier long view in `history`.
        """
        config = self.config
        start, place, known = watch_history_windows.plan(requests, history, config.history)
        if not known.all():
            raise ValueError("Every training request needs an earlier long view.")
        tables = [module.weight for module in self.modules() if isinstance(module, nn.Embedding | nn.EmbeddingBag)]
        table_ids = {id(weight) for weight in tables}
        optimizer = torch.optim.AdamW([
            {"params": tables, "lr": config.embedding_rate},
            {"params": [weight for weight in self.parameters() if id(weight) not in table_ids]},
        ], lr=config.rate, weight_decay=config.decay)
        for _ in range(epochs):
            self.train()
            total = count = 0
            for rows in watch_history_windows.batches(start, config.batch, config.per_window, self._rng):
                windows = self._load(requests[rows], history, start[rows], place[rows])
                with self._fast():
                    loss = objective.loss(rows, self.encode_users(windows), self.encode_videos, config.temperature)
                optimizer.zero_grad()
                loss.backward()
                nn.utils.clip_grad_norm_(self.parameters(), 1.0)
                optimizer.step()
                total += loss.item() * len(rows)
                count += len(rows)
            if not math.isfinite(total):
                raise ValueError("Two-tower training produced a non-finite loss.")
            self.eval()
            yield total / count

    def _load(self, requests: Requests, history: History, start: np.ndarray, place: np.ndarray) -> Windows:
        return watch_history_windows.load(requests, history, start, place, self.device)

    def _fast(self) -> torch.autocast:
        """Use 16-bit numbers on the GPU, which halves its memory use. The CPU keeps 32-bit ones."""
        return torch.autocast(self.device.type, dtype=torch.bfloat16, enabled=self.device.type == "cuda")
