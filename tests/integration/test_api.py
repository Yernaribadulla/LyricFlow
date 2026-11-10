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
