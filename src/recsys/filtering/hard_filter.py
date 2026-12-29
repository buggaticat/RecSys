"""The hard rules applied to merged candidates before pre-ranking, for one request at a time."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

from recsys.data.catalog import Timestamp

HOUR_MS = 60 * 60 * 1000

Rule = Callable[[int], bool]
Showing = tuple[Timestamp, bool]  # When a video was shown, and whether that became a long view.


@dataclass(frozen=True, slots=True)
class FilterResult:
    kept: list[int]
    removed: dict[str, int]


def filter_candidates(
    candidates: Iterable[int], rules: Mapping[str, Rule], limit: int | None = None
) -> FilterResult:
    """Keep candidates that no rule hides, in their original order.

    ``candidates`` are distinct video IDs. Each rule returns True to hide a
    video, and a hidden video counts against the first rule that matches.
    With a ``limit``, reading continues past hidden videos until that many are
    kept, so a long enough candidate list still fills the limit.
    """
    kept: list[int] = []
    removed = dict.fromkeys(rules, 0)
    for video_id in candidates:
        if limit is not None and len(kept) >= limit:
            break
        reason = next((name for name, hides in rules.items() if hides(video_id)), None)
        if reason is None:
            kept.append(video_id)
        else:
            removed[reason] += 1
    return FilterResult(kept, removed)


def hidden_as_not_interested(rejected_at: Timestamp | None, now: Timestamp) -> bool:
    """Say whether a person has already rejected one video, which hides it from them for good.

    ``rejected_at`` is the first showing they marked "not interested", or None if there is none.
    """
    return rejected_at is not None and rejected_at < now


def hidden_as_seen(showings: Iterable[Showing], now: Timestamp, skipped_return_hours: float | None) -> bool:
    """Say whether a person's earlier showings of one video hide it from them now.

    A long view hides it for good. A skipped video returns ``skipped_return_hours`` after it was
    last shown, or never if that is None. Showings that are not strictly before ``now`` are ignored.
    """
    return any(
        shown_at < now and (long_view or skipped_return_hours is None
                            or now[1] - shown_at[1] < skipped_return_hours * HOUR_MS)
        for shown_at, long_view in showings
    )
