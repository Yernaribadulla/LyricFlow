import httpx
import pytest

from backend.app.catalogs import LyricsCatalogs
from backend.app.engine import Engine
from backend.app.lyrics import duration_matches, parse_lrc
from backend.app.models import BrowserEvent, Track
from backend.app.storage import Storage
from tests.conftest import FakeProvider, browser_event


@pytest.mark.parametrize(
    "secondary_status,secondary_text,expected",
    [(200, "Own line", "совпадают"), (200, "Different verses completely", "разные"), (503, "", "недоступен")],
)
async def test_catalog_comparison_preserves_primary_timing(
    tmp_path, secondary_status, secondary_text, expected
):
    store = Storage(tmp_path)
    record = {
        "id": 1,
        "trackName": "Song",
        "artistName": "Artist",
        "duration": 180,
        "syncedLyrics": "[00:01]Own line",
    }
    provider = LyricsCatalogs(
        store,
        httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=[record])),
            base_url="https://lrclib.net",
        ),
        httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda req: httpx.Response(secondary_status, json={"lyrics": secondary_text})
            ),
            base_url="https://api.lyrics.ovh",
        ),
    )
    try:
        result = await provider.find(Track(title="Song", artist="Artist", duration=180))
        assert result.mode == "synced" and result.lines[0].time == 1
        assert expected in result.metadata["catalog_check"]
    finally:
        await provider.close()
        store.close()


async def test_secondary_plain_fallback_and_disabled_network(tmp_path):
    store = Storage(tmp_path)
    calls = []

    def secondary(req):
        calls.append(req)
        return httpx.Response(200, json={"lyrics": "Own secondary text"})

    provider = LyricsCatalogs(
        store,
        httpx.AsyncClient(
            transport=httpx.MockTransport(lambda req: httpx.Response(200, json=[])),
            base_url="https://lrclib.net",
        ),
        httpx.AsyncClient(transport=httpx.MockTransport(secondary), base_url="https://api.lyrics.ovh"),
    )
    try:
        track = Track(title="Song", artist="Artist", duration=180)
        result = await provider.find(track)
        assert result.mode == "plain" and not result.lines and result.provider == "lyrics.ovh"
        store.save_settings(store.settings().model_copy(update={"compare_catalogs": False}))
        assert (await provider.find(track)).mode == "unavailable"
        assert len(calls) == 1
    finally:
        await provider.close()
        store.close()


async def test_source_corroboration_fills_missing_artist_without_moving_clock(tmp_path):
    store = Storage(tmp_path)
    engine = Engine(store, FakeProvider(store))
    engine.ingest(
        BrowserEvent(**browser_event("browser", track={"title": "Signal", "duration": 180}, position=10))
    )
    engine.ingest(
        BrowserEvent(
            **browser_event(
                "windows",
                kind="windows",
                track={"title": "Signal", "artist": "Artist", "duration": 180},
                position=10,
            )
        )
    )
    assert engine.active == "browser" and engine.snapshot().source_agreement == 1
    assert "artist" in engine.track_key
    engine.ingest(
        BrowserEvent(
            **browser_event(
                "windows",
                kind="windows",
                track={"title": "Signal", "artist": "Artist", "duration": 180},
                position=70,
            )
        )
    )
    assert engine.snapshot().source_agreement == 0
    assert 10 <= engine.snapshot().position < 11
    await engine.close()
    store.close()


def test_strict_duration_filter_and_explicit_vocal_end():
    track = Track(duration=180)
    assert duration_matches(track, {"duration": 184.9}, 5)
    for duration in (None, "invalid", float("nan"), 200):
        assert not duration_matches(track, {"duration": duration}, 5)
    result = parse_lrc("[offset:200]\n[00:02]<00:02>Own <00:04>line<00:05>\n[00:09]Next")
    assert result.lines[0].end == 4.8
    assert result.lines[1].end is None


def test_personal_overlay_requires_desktop_runtime(client, auth):
    assert client.post("/api/desktop/personal", json={}).status_code == 401
    assert client.post("/api/desktop/personal", json={}, headers=auth).status_code == 409
    client.app.state.engine.desktop_available = True
    assert client.post("/api/desktop/personal", json={}, headers=auth).status_code == 200
    assert client.app.state.engine.desktop_requests.get_nowait() == "personal"


async def test_manual_search_filters_unknown_duration_and_labels_catalog(client, auth):
    async def search_all(track):
        return [
            {
                "id": 1,
                "trackName": "Song",
                "artistName": "Artist",
                "duration": 62,
                "syncedLyrics": "[00:01]Own",
            },
            {"id": 2, "trackName": "Song", "artistName": "Artist", "duration": 90},
            {
                "id": -3,
                "trackName": "Song",
                "artistName": "Artist",
                "duration": None,
                "plainLyrics": "Own",
                "_provider": "lyrics.ovh",
            },
        ]

    client.app.state.engine.provider.search_all = search_all
    request = {"title": "Song", "artist": "Artist", "duration": 60}
    results = client.post("/api/lyrics/search", headers=auth, json=request).json()
    assert [r["id"] for r in results] == [1]
    settings = client.get("/api/settings", headers=auth).json()
    client.post("/api/settings", headers=auth, json={**settings, "duration_filter": False})
    results = client.post("/api/lyrics/search", headers=auth, json=request).json()
    assert next(r for r in results if r["id"] == -3)["provider"] == "lyrics.ovh"


async def test_catalog_manual_search_keeps_plain_secondary_result(tmp_path):
    store = Storage(tmp_path)
    provider = LyricsCatalogs(
        store,
        httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[])),
            base_url="https://lrclib.net",
        ),
        httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"lyrics": "Own secondary"})),
            base_url="https://api.lyrics.ovh",
        ),
    )
    try:
        records = await provider.search_all(Track(title="Song", artist="Artist", duration=60))
        assert len(records) == 1 and records[0]["id"] < 0 and records[0]["duration"] is None
        assert provider.decode(records[0]).provider == "lyrics.ovh"
    finally:
        await provider.close()
        store.close()
