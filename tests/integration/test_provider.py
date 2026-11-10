import asyncio
import time

import httpx

from backend.app.engine import Engine
from backend.app.models import BrowserEvent, Lyrics, Track
from backend.app.providers import LRCLib
from backend.app.storage import Storage
from tests.conftest import FakeProvider, browser_event


async def test_provider_match_cache_and_negative_ttl(tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            200,
            json=[
                {
                    "id": 1,
                    "trackName": "Song",
                    "artistName": "Artist",
                    "duration": 180,
                    "syncedLyrics": "[00:01]Own fixture",
                }
            ],
        )

    store = Storage(tmp_path)
    provider = LRCLib(
        store, httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://lrclib.net")
    )
    track = Track(title="Song", artist="Artist", duration=180)
    assert (await provider.find(track)).mode == "synced"
    assert (await provider.find(track)).lines[0].text == "Own fixture"
    assert len(calls) == 1
    store.put("negative", [], 0.01)
    assert store.get("negative") == []
    await asyncio.sleep(0.02)
    assert store.get("negative") is None
    await provider.close()
    store.close()


async def test_duplicate_catalog_credits_are_not_false_ambiguity(tmp_path):
    records = [
        {
            "id": 1,
            "trackName": "Signal (feat. Guest)",
            "artistName": "One, Two",
            "duration": 208,
            "plainLyrics": "Own line",
        },
        {
            "id": 2,
            "trackName": "Signal (feat. Guest)",
            "artistName": "One\r\nTwo",
            "duration": 207,
            "syncedLyrics": "[00:01]Own line",
        },
    ]
    store = Storage(tmp_path)
    provider = LRCLib(
        store,
        httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=records)),
            base_url="https://lrclib.net",
        ),
    )
    result = await provider.find(Track(title="Signal (feat. Guest)", artist="One, Two", duration=207.98))
    assert result.mode == "synced" and result.record_id == 2
    await provider.close()
    store.close()


async def test_backoff_honors_retry_after(tmp_path, monkeypatch):
    from backend.app import providers

    waits, calls = [], []

    async def sleep(delay):
        waits.append(delay)

    monkeypatch.setattr(providers.asyncio, "sleep", sleep)

    def handler(request):
        calls.append(request)
        return (
            httpx.Response(429, headers={"Retry-After": "3"})
            if len(calls) == 1
            else httpx.Response(200, json=[])
        )

    store = Storage(tmp_path)
    provider = LRCLib(
        store, httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="https://lrclib.net")
    )
    assert await provider.search(Track(title="Unknown")) == []
    assert any(wait >= 2.99 for wait in waits)
    assert await provider.search(Track(title="Unknown")) == []
    assert len(calls) == 2
    await provider.close()
    store.close()


async def test_late_provider_result_cannot_replace_new_track(tmp_path):
    class SlowProvider(FakeProvider):
        async def find(self, track):
            try:
                await asyncio.sleep(0.03)
            except asyncio.CancelledError:
                pass  # even a non-cooperative provider is guarded
            return Lyrics(mode="plain", plain=track.title)

    store = Storage(tmp_path)
    engine = Engine(store, SlowProvider(store))
    engine.ingest(BrowserEvent(**browser_event(track={"title": "Old"})))
    await asyncio.sleep(0)
    engine.ingest(BrowserEvent(**browser_event(track={"title": "New"})))
    await asyncio.sleep(0.05)
    assert engine.lyrics.plain == "New"
    await engine.close()
    store.close()


async def test_manual_import_beats_pending_lookup(tmp_path):
    class Slow(FakeProvider):
        async def find(self, track):
            await asyncio.sleep(0.03)
            return Lyrics()

    store = Storage(tmp_path)
    engine = Engine(store, Slow(store))
    engine.ingest(BrowserEvent(**browser_event()))
    engine.manual_lyrics(Lyrics(mode="plain", plain="Local"))
    await asyncio.sleep(0.04)
    assert engine.lyrics.plain == "Local"
    await engine.close()
    store.close()


def test_cache_bound_and_settings_restart(tmp_path):
    store = Storage(tmp_path)
    for i in range(510):
        store.put(str(i), {"i": i}, 3600)
    assert store.db.execute("SELECT count(*) FROM cache").fetchone()[0] == 500
    settings = store.settings().model_copy(update={"selected_source": "remembered", "offset_ms": 120})
    store.save_settings(settings)
    token = store.token
    store.close()
    reopened = Storage(tmp_path)
    assert reopened.settings().offset_ms == 120
    assert reopened.settings().selected_source == "remembered"
    assert reopened.token == token
    reopened.close()


async def test_auto_priority_and_stale_events(tmp_path):
    store = Storage(tmp_path)
    engine = Engine(store, FakeProvider(store))
    engine.ingest(BrowserEvent(**browser_event("windows:1", kind="windows")))
    engine.ingest(BrowserEvent(**browser_event("browser:1", sent_at=time.time())))
    assert engine.active == "browser:1"
    engine.ingest(BrowserEvent(**browser_event("browser:1", position=99, sent_at=time.time() - 5)))
    assert engine.snapshot().position < 1
    engine.ingest(BrowserEvent(**browser_event("browser:2")))
    assert engine.active == "browser:1"
    engine.ingest(BrowserEvent(**browser_event("browser:1", playing=False, sent_at=time.time())))
    assert engine.active == "browser:2"
    await engine.close()
    store.close()
