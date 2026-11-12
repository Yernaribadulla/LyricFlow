import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import ORIGINAL_LRC, browser_event


@pytest.mark.parametrize("path", ["status", "track", "lyrics", "sources", "settings", "logs"])
def test_reads_require_token(client, path):
    assert client.get("/api/" + path).status_code == 401


def test_health_and_host_guard(client):
    from backend.app.version import VERSION

    assert client.get("/api/health").json() == {
        "status": "ok",
        "version": VERSION,
        "desktop_available": False,
    }
    client.app.state.engine.desktop_available = True
    assert client.get("/api/health").json()["desktop_available"] is True
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400


def test_audio_socket_uses_read_only_token_and_numeric_frames(client):
    with client.websocket_connect("/ws/audio") as ws:
        ws.send_json({"type": "auth", "token": client.app.state.engine.store.overlay_token})
        frame = ws.receive_json()
        assert frame["type"] == "audio" and frame["status"] == "disabled"
        assert frame["level"] == 0 and frame["beat"] == 0
        assert "samples" not in frame and "pcm" not in frame
        ws.send_json({"type": "ping", "sent": 42})
        assert ws.receive_json() == {"type": "pong", "sent": 42}
    with client.websocket_connect("/ws/audio") as ws:
        ws.send_json({"type": "auth", "token": "bad"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()


def test_settings_import_offset_cache(client, auth):
    settings = client.get("/api/settings", headers=auth).json()
    settings["font_size"] = 72
    assert client.post("/api/settings", headers=auth, json=settings).status_code == 200
    assert client.app.state.engine.store.settings().font_size == 72
    assert (
        client.post("/api/playback/offset", headers=auth, json={"offset_ms": 150}).json()["offset_ms"] == 150
    )
    assert (
        client.post("/api/lyrics/import", headers=auth, json={"text": ORIGINAL_LRC}).json()["mode"]
        == "synced"
    )
    assert len(client.get("/api/lyrics", headers=auth).json()["lines"]) == 5
    assert client.post("/api/cache/clear", headers=auth, json={}).status_code == 200
    assert client.post("/api/settings", headers=auth, json={"width": 0}).status_code == 422


def test_websocket_auth_and_overlay_cannot_control(client):
    with client.websocket_connect("/ws/browser") as ws:
        ws.send_json({"type": "auth", "token": "bad"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    overlay_token = client.app.state.engine.store.overlay_token
    assert (
        client.post(
            "/api/playback/offset",
            headers={"Authorization": "Bearer " + overlay_token},
            json={"offset_ms": 1},
        ).status_code
        == 401
    )
    with client.websocket_connect("/ws/overlay") as ws:
        ws.send_json({"type": "auth", "token": overlay_token})
        assert ws.receive_json()["type"] == "state"
        ws.send_json({"type": "ping", "sent": 123})
        assert ws.receive_json() == {"type": "pong", "sent": 123}


def test_browser_ingestion_sources_pause_seek_reconnect(client, auth):
    token = client.app.state.engine.store.token
    with client.websocket_connect("/ws/browser") as browser:
        browser.send_json({"type": "auth", "token": token})
        assert browser.receive_json()["type"] == "ready"

        def send(event):
            browser.send_json(event)
            browser.send_json({"type": "ping"})
            browser.receive_json()  # barrier: all earlier messages ingested

        send(browser_event())
        assert client.get("/api/track", headers=auth).json()["title"] == "Test Signal"
        send(browser_event("tab:2", track={"title": "Second", "artist": "Artist"}))
        assert client.get("/api/status", headers=auth).json()["source_id"] == "tab:1"
        client.post("/api/source/select", headers=auth, json={"source_id": "tab:2"})
        send(browser_event("tab:1"))
        assert client.get("/api/status", headers=auth).json()["source_id"] == "tab:2"
        send(browser_event("tab:2", type="seeked", position=12, playing=False))
        status = client.get("/api/status", headers=auth).json()
        assert not status["playing"] and status["position"] == 12
        with client.websocket_connect("/ws/control") as control:
            control.send_json({"type": "auth", "token": token})
            assert control.receive_json()["state"]["position"] == 12
        send(browser_event("tab:2", type="removed"))
        assert client.get("/api/status", headers=auth).json()["source_id"] is None


def test_invalid_ingest_does_not_kill_connection(client):
    with client.websocket_connect("/ws/browser") as ws:
        ws.send_json({"type": "auth", "token": client.app.state.engine.store.token})
        ws.receive_json()
        ws.send_json({"source_id": "a", "position": -1})
        assert ws.receive_json()["type"] == "error"
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["type"] == "pong"


@pytest.mark.parametrize("payload", [[], {"type": "auth", "token": "кириллица"}])
def test_malformed_auth_is_cleanly_rejected(client, payload):
    with client.websocket_connect("/ws/browser") as ws:
        ws.send_json(payload)
        with pytest.raises(WebSocketDisconnect) as error:
            ws.receive_json()
        assert error.value.code == 4401


def test_no_wildcard_cors(client):
    response = client.options(
        "/api/settings", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    )
    assert response.headers.get("Access-Control-Allow-Origin") is None


def test_language_persists_and_appearance_reset_preserves_other_settings(client, auth):
    from backend.app.models import Settings

    changed = Settings(
        font_size=98,
        animation_ms=90,
        fx_enabled=True,
        fx_color="#abcdef",
        offset_ms=800,
        latency_ms=200,
        selected_source="tab:keep",
        width=2560,
        position_y=15,
        hide_on_pause=True,
        start_with_windows=True,
    ).model_dump()
    client.post("/api/settings", headers=auth, json=changed).raise_for_status()
    response = client.post("/api/settings/language", headers=auth, json={"language": "en"})
    assert response.json() == {**changed, "language": "en"}
    assert client.app.state.engine.store.settings().language == "en"
    assert client.post("/api/settings/language", headers=auth, json={"language": "xx"}).status_code == 422
    assert client.post("/api/settings/appearance/reset").status_code == 401
    reset = client.post("/api/settings/appearance/reset", headers=auth).json()
    defaults = Settings().model_dump()
    for key in ("font_size", "animation_ms", "fx_enabled", "fx_color", "mode", "backing_vocals"):
        assert reset[key] == defaults[key]
    for key in (
        "offset_ms",
        "latency_ms",
        "selected_source",
        "width",
        "position_y",
        "hide_on_pause",
        "start_with_windows",
    ):
        assert reset[key] == changed[key]
    assert reset["language"] == "en"
    assert client.app.state.engine.store.settings().model_dump() == reset


def test_capture_checks_require_fresh_selected_browser_source(client, auth):
    with client.websocket_connect("/ws/browser") as ws:
        ws.send_json({"type": "auth", "token": client.app.state.engine.store.token})
        assert ws.receive_json()["language"] == "ru"

        def check(source):
            ws.send_json({"type": "source_check", "source_id": source, "request_id": "request"})
            result = ws.receive_json()
            assert result["type"] == "source_ready" and result["request_id"] == "request"
            return result["registered"], result["active"]

        assert check("tab:1") == (False, False)
        assert check([]) == (False, False)
        ws.send_json(browser_event())
        assert check("tab:1") == (True, True)
        ws.send_json(browser_event("tab:other"))
        assert check("tab:other")[0]
        client.post("/api/source/select", headers=auth, json={"source_id": "tab:other"}).raise_for_status()
        assert check("tab:1") == (True, False)
        client.app.state.engine.sources["tab:1"].seen -= 6
        assert check("tab:1") == (False, False)
        client.post("/api/settings/language", headers=auth, json={"language": "en"})
        ws.send_json({"type": "ping"})
        assert ws.receive_json()["language"] == "en"
