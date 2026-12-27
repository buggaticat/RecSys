"""Hard filters applied to retrieved candidates before pre-ranking."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass

Rule = Callable[[int], bool]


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
