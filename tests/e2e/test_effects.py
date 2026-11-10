import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, ROOT, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


def test_effects_follow_audio_and_stop_when_stale_or_paused(backend):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post(
        "/api/settings", json={**settings, "fx_enabled": True, "fx_halo": True, "fx_spark_rays": True}
    ).raise_for_status()
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        event = {
            "source_id": "audio-test",
            "playing": True,
            "position": 4.2,
            "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
        }
        bridge.send(json.dumps(event))
        wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
        client.post(
            "/api/lyrics/import", json={"text": "[00:00]Own audio-reactive test line\n[01:00]"}
        ).raise_for_status()
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.on("pageerror", lambda error: print("PAGE ERROR:", error))
            page.goto(BASE + "/overlay#token=" + backend["overlay"])
            expect(page.locator(".lyric-stage")).to_have_css("opacity", "1")
            page.wait_for_timeout(200)
            frame = {"available": True, "status": "capturing", "level": 0.7, "bass": 0.9, "beat": 0}
            client.post("/fixture/audio", json=frame).raise_for_status()
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "true")
            client.post("/fixture/audio", json={**frame, "beat": 1}).raise_for_status()
            page.wait_for_function("Number(document.querySelector('.beat-canvas').dataset.particles)>0")
            assert "scale(1.0000)" not in page.locator(".lyric-stage").get_attribute("style")
            assert (
                page.locator("body").evaluate("(el)=>getComputedStyle(el).backgroundColor")
                == "rgba(0, 0, 0, 0)"
            )
            page.screenshot(path=str(ROOT / "test-results" / "beat-effects.png"), omit_background=True)
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "false", timeout=2000)
            expect(page.locator(".beat-canvas")).to_have_attribute("data-particles", "0")
            # Reduced motion must suppress all audio-driven animation.
            page.emulate_media(reduced_motion="reduce")
            client.post("/fixture/audio", json={**frame, "beat": 2})
            page.wait_for_timeout(100)
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "false")
            page.emulate_media(reduced_motion="no-preference")
            client.post("/fixture/audio", json={**frame, "beat": 3})
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "true")
            bridge.send(json.dumps({**event, "type": "pause", "playing": False}))
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "false")
            assert (
                "scale("
                not in page.locator(".lyric-stage")
                .get_attribute("style")
                .split("transform:")[1]
                .split(";")[0]
            )
        finally:
            browser.close()
