"""Rank videos by the long views they received in the days just before a moment."""

from bisect import bisect_left, insort
from collections.abc import Iterable, Iterator

from recsys.data.catalog import Timestamp

DAY_MS = 24 * 60 * 60 * 1000


class RecentPopularity:
    """A ranking that moves forward through time and never looks ahead.

    At any moment a video's count is its number of long views strictly before that moment and
    no more than `window_days` old. With `window_days=None` every earlier long view counts.
    Equal counts rank the lower video ID first.
    """

    def __init__(self, video_ids: Iterable[int], long_views: Iterable[tuple[Timestamp, int]],
                 window_days: float | None) -> None:
        self.counts = dict.fromkeys(video_ids, 0)
        self._ranked = sorted((0, video_id) for video_id in self.counts)  # (-count, video ID)
        self._events = sorted(event for event in long_views if event[1] in self.counts)
        self._window_ms = None if window_days is None else window_days * DAY_MS
        self._added = self._expired = 0
        self._moment: Timestamp = (0, 0)

    def move_to(self, moment: Timestamp) -> None:
        """Count the long views before `moment` and drop the ones that are now too old."""
        if moment < self._moment:
            raise ValueError("Popularity can only move forward in time.")
        self._moment = moment
        while self._added < len(self._events) and self._events[self._added][0] < moment:
            self._change(self._events[self._added][1], +1)
            self._added += 1
        if self._window_ms is not None:
            oldest = moment[1] - self._window_ms
            while self._expired < self._added and self._events[self._expired][0][1] < oldest:
                self._change(self._events[self._expired][1], -1)
                self._expired += 1

    def ranked(self) -> Iterator[int]:
        """Yield every video, most popular first."""
        return (video_id for _, video_id in self._ranked)

    def _change(self, video_id: int, by: int) -> None:
        # Move one video within the sorted list, which is much cheaper than sorting it again.
        count = self.counts[video_id]
        del self._ranked[bisect_left(self._ranked, (-count, video_id))]
        self.counts[video_id] = count + by
        insort(self._ranked, (-count - by, video_id))
