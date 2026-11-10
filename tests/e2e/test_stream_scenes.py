import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


def test_intro_gaps_backing_and_automatic_karaoke(backend):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post("/api/settings", json={**settings, "auto_karaoke": True}).raise_for_status()
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        event = {
            "source_id": "scenes",
            "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
            "playing": False,
            "position": 0,
        }
        bridge.send(json.dumps(event))
        wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
        client.post(
            "/api/lyrics/import",
            json={"text": "[00:05]<00:05>Main <00:06>(ooh <00:07>yeah)<00:08>\n[00:10]\n[00:20]Next verse"},
        ).raise_for_status()
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(BASE + "/overlay#token=" + backend["overlay"])
            expect(page.locator(".overlay-notice")).to_have_text("music's coming...")
            expect(page.locator(".lyric-stage")).to_have_attribute("data-mode", "karaoke")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 6.5}))
            expect(page.locator(".current")).to_be_visible()
            expect(page.locator(".current .word.sung")).to_have_count(2)
            expect(page.locator(".current .backing-vocal")).to_have_count(2)
            expect(page.locator(".current .backing-vocal").first).to_have_css("opacity", "0.62")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 9}))
            expect(page.locator(".overlay-notice")).to_have_text("♫")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 21}))
            expect(page.locator(".current")).to_have_text("Next verse")
            # New ordinary LRC restores the user's original mode without rewriting settings.
            client.post("/api/lyrics/import", json={"text": "[00:00]Normal line"})
            expect(page.locator(".lyric-stage")).to_have_attribute("data-mode", "cinematic")
            assert client.get("/api/settings").json()["mode"] == "cinematic"
            client.post("/api/lyrics/import", json={"text": "Ordinary plain text"})
            expect(page.locator(".overlay-notice")).to_have_text("Текст без синхронизации")
            client.post("/api/settings", json={**settings, "show_lyrics_status": False})
            expect(page.locator(".lyric-stage")).to_have_css("opacity", "0")
        finally:
            browser.close()
