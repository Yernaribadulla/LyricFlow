import pytest

from backend.app.models import Lyrics

ORIGINAL_LRC = "[ar:LyricFlow]\n[ti:Test Signal]\n[00:00.00]A small light wakes\n[00:02.00]Across the quiet room\n[00:04.00]We keep the rhythm close\n[00:06.00]And let the morning bloom\n[00:08.00]"


class FakeProvider:
    def __init__(self, store):
        self.store = store

    async def find(self, track):
        return Lyrics()

    async def search(self, track):
        return []

    async def close(self):
        pass


@pytest.fixture
def client(tmp_path):
    from fastapi.testclient import TestClient

    from backend.app.main import create_app

    with TestClient(create_app(tmp_path, provider_factory=FakeProvider, windows=False)) as test_client:
        yield test_client


@pytest.fixture
def auth(client):
    return {"Authorization": "Bearer " + client.app.state.engine.store.token}


def browser_event(source_id="tab:1", **kwargs):
    event = dict(
        source_id=source_id,
        track={"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
        playing=True,
        position=0,
        rate=1,
        type="checkpoint",
    )
    event.update(kwargs)
    return event
