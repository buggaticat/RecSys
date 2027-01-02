"""Fill a feed page from declared topics, recent activity, and popularity."""

from collections import Counter
from collections.abc import Collection, Iterator, Mapping, Sequence

from recsys.data.interest_topics import BY_ID
from recsys.demo.video_cards import Bundle, Video

# Each letter is one slot: declared Topic, History, or Popularity.
SLOTS = {
    (False, False): "P",
    (True, False): "TTPTTPTTTP",
    (False, True): "PHPHPPHPHP",
    (True, True): "TTPTHTPTHP",
}
LESS_WEIGHT = 0.1
HISTORY_TOPICS = 3
SIGNALS = {"like": 1, "long_view": 1, "not_interested": -2}


def recommend(bundle: Bundle, interests: Mapping[str, str], history: Sequence[tuple[int, str]],
              exclude: Collection[int], limit: int = 10) -> list[dict]:
    """Return up to ``limit`` unseen videos with the source that chose each one.

    ``interests`` maps a topic to "more" or "less". ``history`` holds
    (video_id, signal) pairs from earlier feedback in the same session.
    """
    affinity: Counter[str] = Counter()
    for video_id, signal in history:
        if topics := bundle.by_id[video_id].topics:
            affinity[topics[-1]] += SIGNALS[signal]
    declared = [topic for topic, direction in interests.items() if direction == "more"]
    watched = [topic for topic, score in affinity.most_common(HISTORY_TOPICS)
               if score > 0 and topic not in interests]

    def direction(video: Video) -> str | None:
        # The most specific instruction wins: "less Sports" can sit beside "more Basketball".
        return next((interests[t] for t in reversed(video.topics) if t in interests), None)

    def weight(video: Video) -> float:
        choice = direction(video)
        disliked = choice is None and any(affinity[topic] < 0 for topic in video.topics)
        return video.training_long_views * (LESS_WEIGHT if choice == "less" or disliked else 1)

    excluded = set(exclude)
    pool = sorted((v for v in bundle.videos if v.video_id not in excluded),
                  key=lambda video: (-weight(video), video.video_id))
    used: set[int] = set()

    def matching(topics: list[str], explicit: bool) -> Iterator[tuple[Video, str]]:
        """Take turns between topics so one large topic cannot fill every slot."""
        queues = [
            (topic, iter([v for v in pool if topic in v.topics
                          and direction(v) == ("more" if explicit else None)]))
            for topic in topics
        ]
        while queues:
            for entry in list(queues):
                video = next((v for v in entry[1] if v.video_id not in used), None)
                if video is None:
                    queues.remove(entry)
                else:
                    yield video, entry[0]

    sources = {
        "T": matching(declared, explicit=True),
        "H": matching(watched, explicit=False),
        "P": ((video, None) for video in pool if video.video_id not in used),
    }
    reasons = {"T": "Matches {}", "H": "Because you liked or watched {}", "P": "Popular in this catalog"}
    names = {"T": "interest", "H": "history", "P": "popularity"}
    slots = SLOTS[bool(declared), bool(watched)]
    page = []
    while len(page) < limit:
        slot = slots[len(page) % len(slots)]
        picked = next(sources[slot], None)
        if picked is None and slot != "P":
            slot, picked = "P", next(sources["P"], None)
        if picked is None:
            break
        video, topic = picked
        used.add(video.video_id)
        page.append({"video": video, "source": names[slot], "topic": topic,
                     "reason": reasons[slot].format(BY_ID[topic].label if topic else "")})
    return page
