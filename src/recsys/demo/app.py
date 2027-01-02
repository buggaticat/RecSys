"""HTTP API and static page for the local demo."""

from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from recsys.data.interest_topics import BY_ID, resolve
from recsys.demo.feed_page import recommend
from recsys.demo.session_store import Store
from recsys.demo.video_cards import Bundle

LONG_VIEW_MS = 18_000  # KuaiRand's rule: 18 seconds, or completion for shorter videos.


class Phrase(BaseModel):
    text: str = Field(max_length=200)


class Interest(BaseModel):
    id: str
    direction: Literal["more", "less"] = "more"


class Interests(BaseModel):
    interests: list[Interest] = Field(max_length=30)


class Event(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    video_id: int
    type: Literal["shown", "long_view", "like", "unlike", "not_interested"]


def create_app(bundle: Bundle, store: Store) -> FastAPI:
    app = FastAPI(title="RecSys demo")
    # The server is local only. Checking the host stops other sites reaching it by DNS rebinding.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    def current_session(x_session: Annotated[str, Header()]) -> str:
        if store.interests(x_session) is None:
            raise HTTPException(404, "Unknown session.")
        return x_session

    Session = Annotated[str, Depends(current_session)]

    def profile(session: str) -> dict:
        interests, revision = store.interests(session)
        return {"session": session, "revision": revision, "interests": [
            {"id": topic, "label": BY_ID[topic].label, "direction": direction,
             "videos": bundle.topic_counts[topic]}
            for topic, direction in interests.items() if topic in BY_ID
        ]}

    @app.post("/api/sessions", status_code=201)
    def create_session() -> dict:
        return profile(store.create_session())

    @app.get("/api/profile")
    def read_profile(session: Session) -> dict:
        return profile(session)

    @app.get("/api/topics")
    def popular_topics() -> list[dict]:
        """Broad topics with the most videos, offered as starting points."""
        broad = [(count, topic) for topic, count in bundle.topic_counts.items() if BY_ID[topic].level == 1]
        return [{"id": topic, "label": BY_ID[topic].label, "videos": count}
                for count, topic in sorted(broad, reverse=True)[:12]]

    @app.post("/api/topics/resolve")
    def resolve_topic(phrase: Phrase) -> dict:
        return {"suggestions": resolve(phrase.text, bundle.topic_counts)}

    @app.put("/api/interests")
    def save_interests(body: Interests, session: Session) -> dict:
        for interest in body.interests:
            if not bundle.topic_counts[interest.id]:
                raise HTTPException(422, f"Unknown topic: {interest.id}")
        store.save_interests(session, {item.id: item.direction for item in body.interests})
        return profile(session)

    @app.get("/api/feed")
    def feed(session: Session, limit: Annotated[int, Query(ge=1, le=30)] = 10,
             exclude: Annotated[list[int], Query(max_length=60)] = []) -> dict:  # noqa: B006 - FastAPI copies it
        interests, revision = store.interests(session)
        interests = {topic: direction for topic, direction in interests.items() if topic in BY_ID}
        shown, history = store.activity(session)
        history = [entry for entry in history if entry[0] in bundle.by_id]
        page = recommend(bundle, interests, history, shown | set(exclude), limit)
        request = store.log_request(session, bundle.id, revision, [
            {"video_id": item["video"].video_id, "source": item["source"], "topic": item["topic"]}
            for item in page
        ])
        return {"request_id": request, "bundle": bundle.id, "as_of": bundle.as_of, "revision": revision,
                "shortfall": limit - len(page), "items": [_card(item) for item in page]}

    @app.post("/api/events")
    def add_event(event: Event, session: Session) -> dict:
        if event.video_id not in bundle.by_id:
            raise HTTPException(422, "Unknown video.")
        return {"recorded": store.add_event(session, event.event_id, event.video_id, event.type)}

    app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True))
    return app


def _card(item: dict) -> dict:
    video, chooser = item["video"], item["topic"]
    return {
        "video_id": video.video_id, "creator_id": video.creator_id, "caption": video.caption,
        "cover_text": video.cover_text, "duration_ms": video.duration_ms,
        "long_view_ms": min(video.duration_ms or LONG_VIEW_MS, LONG_VIEW_MS),
        "training_long_views": video.training_long_views,
        "topics": [{"id": topic, "label": BY_ID[topic].label} for topic in video.topics],
        "source": item["source"], "reason": item["reason"],
        # The topic that chose this video, so the page can offer "more" or "less" of exactly that.
        "topic": {"id": chooser, "label": BY_ID[chooser].label} if chooser else None,
    }
