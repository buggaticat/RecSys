"""Ways to choose a channel's settings on held-out days."""

from collections.abc import Callable, Iterator, Sequence
from typing import Protocol

import numpy as np

from recsys.data.impression_log import Log
from recsys.retrieval.channels.channel_interface import Channel

Trial = tuple[dict, Channel]


class Search(Protocol):
    """Yields fitted channels to compare, then refits the chosen settings on more data."""

    def trials(self, log: Log, rows: np.ndarray) -> Iterator[Trial]:
        """Yield (settings, channel). A trial may reuse the last channel, so score it before the next."""
        ...

    def refit(self, log: Log, rows: np.ndarray, settings: dict) -> Channel:
        ...


class GridSearch:
    """Fit a new channel for each value of one setting."""

    def __init__(self, build: Callable[..., Channel], setting: str = "", values: Sequence[float] = ()) -> None:
        self.build = build
        self.choices = [{setting: value} for value in values] or [{}]

    def trials(self, log: Log, rows: np.ndarray) -> Iterator[Trial]:
        for settings in self.choices:
            yield settings, self.refit(log, rows, settings)

    def refit(self, log: Log, rows: np.ndarray, settings: dict) -> Channel:
        return self.build(**settings).fit(log, rows)


class EpochSearch:
    """Train once and treat the channel after each epoch as a trial. `build` takes `epochs`."""

    def __init__(self, build: Callable[..., Channel], max_epochs: int) -> None:
        self.build, self.max_epochs = build, max_epochs

    def trials(self, log: Log, rows: np.ndarray) -> Iterator[Trial]:
        channel = self.build(epochs=self.max_epochs)
        for epoch, fitted in enumerate(channel.fit_by_epoch(log, rows), start=1):
            yield {"epochs": epoch}, fitted

    def refit(self, log: Log, rows: np.ndarray, settings: dict) -> Channel:
        return self.build(**settings).fit(log, rows)
