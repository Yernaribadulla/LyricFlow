"""Offline provider for end-to-end transport tests; never used by the product."""

import hmac
import time

from fastapi import Header, HTTPException

from backend.app.audio import BeatAnalyzer
from backend.app.lyrics import parse_lrc
from backend.app.main import create_app
from backend.app.models import AudioFrame, Lyrics

LRC = "[00:00.00]A small light wakes\n[00:02.00]Across the quiet room\n[00:04.00]We keep the rhythm close\n[00:06.00]And let the morning bloom\n[00:09.00]"


class FixtureProvider:
    def __init__(self, store):
        pass

    async def find(self, track):
        if track.title in ("Test Signal", "Second Signal") and track.artist == "LyricFlow":
            return parse_lrc(LRC)
        return Lyrics()

    async def search(self, track):
        return []

    async def close(self):
        pass


app = create_app(provider_factory=FixtureProvider, windows=False)


@app.post("/fixture/audio")
async def fixture_audio(value: AudioFrame, authorization: str = Header(default="")):
    if not hmac.compare_digest(authorization, "Bearer " + app.state.engine.store.token):
        raise HTTPException(401)
    app.state.audio.sources[app.state.engine.active] = (time.monotonic(), value, BeatAnalyzer())
    app.state.audio.publish(value)
    return {"ok": True}
