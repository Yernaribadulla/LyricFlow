import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


def test_missing_source_recovery_and_old_server_warning(backend):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post("/api/settings", json={**settings, "selected_source": "previous-browser-session"})
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        bridge.send(json.dumps({"source_id": "current-tab", "track": {"title": "Test Signal"}}))
        wait_for(lambda: len(client.get("/api/sources").json()) == 1)
        assert client.get("/api/status").json()["source_id"] is None
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(BASE + "/#token=" + backend["token"])
            expect(page.locator("#preview-empty h2")).to_have_text("Выбранная вкладка недоступна")
            page.get_by_role("button", name="Включить автовыбор").click()
            wait_for(lambda: client.get("/api/status").json()["source_id"] == "current-tab")
            assert client.get("/api/settings").json()["font_size"] == settings["font_size"]
            page.route(
                "**/api/health", lambda route: route.fulfill(json={"status": "ok", "version": "0.2.0"})
            )
            personal_requests = []
            page.on(
                "request",
                lambda request: (
                    personal_requests.append(request.url)
                    if request.url.endswith("/api/desktop/personal")
                    else None
                ),
            )
            page.reload()
            expect(page.locator("#server-warning")).to_be_visible()
            expect(page.locator("#server-warning")).to_contain_text("0.2.0")
            expect(page.get_by_role("button", name="Оверлей для себя", exact=True)).to_be_disabled()
            assert not personal_requests
        finally:
            browser.close()


def test_personal_overlay_remains_findable_without_playback(backend):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post("/api/settings", json={**settings, "hide_on_pause": True, "animation_ms": 120})
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 960, "height": 360})
            page.goto(BASE + "/overlay?personal=1#token=" + backend["overlay"])
            expect(page.locator(".personal-idle")).to_contain_text("ожидание музыки")
            expect(page.locator(".personal-idle")).to_have_css("opacity", "1")
            stream = browser.new_page()
            stream.goto(BASE + "/overlay#token=" + backend["overlay"])
            expect(stream.locator(".personal-idle")).to_have_count(0)
            event = {
                "source_id": "current-tab",
                "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
                "position": 0,
                "playing": False,
            }
            bridge.send(json.dumps(event))
            wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
            expect(page.locator(".personal-idle")).to_contain_text("на паузе")
            expect(page.locator(".personal-idle")).to_have_css("opacity", "1")
            expect(page.locator(".lyric-stage")).to_have_css("opacity", "0")
            bridge.send(json.dumps({**event, "playing": True, "type": "play"}))
            expect(page.locator(".personal-idle")).to_have_css("opacity", "0")
            expect(page.locator(".lyric-stage")).to_have_css("opacity", "1")
            bridge.send(json.dumps({**event, "playing": True, "type": "seeked", "position": 4.1}))
            expect(page.locator(".current")).to_have_text("We keep the rhythm close")
            durations = page.locator(".current").evaluate(
                "el=>el.getAnimations().map(a=>a.effect.getTiming().duration)"
            )
            assert durations and all(duration >= 550 for duration in durations)
            # A new line stays opaque throughout its movement, including the very first frame.
            opacity_samples = page.locator(".current").evaluate("""el => {
                const animation = el.getAnimations()[0];
                animation.pause();
                const samples = [0, 100, 300].map(time => {
                    animation.currentTime = time;
                    return getComputedStyle(el).opacity;
                });
                animation.play();
                return samples;
            }""")
            assert opacity_samples == ["1", "1", "1"]
            font_size = page.locator(".lyric-stage").evaluate("el=>parseFloat(getComputedStyle(el).fontSize)")
            page.set_viewport_size({"width": 1440, "height": 480})
            expect(page.locator(".lyric-stage")).to_have_css("font-size", f"{font_size * 1.5:g}px")
            page.route_web_socket("**/ws/overlay", lambda ws: ws.close())
            page.reload()
            expect(page.locator(".personal-idle")).to_contain_text("подключение к серверу")
            expect(page.locator(".personal-idle")).to_have_css("opacity", "1")
        finally:
            browser.close()
