"""A busy renderer must skip decoration work and resume at the current lyric time."""

import json
import os
import threading

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, ROOT, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


def test_4k_effect_budget_and_recovery_after_busy_renderer(backend):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post("/api/settings", json={**settings, "fx_enabled": True, "fx_halo": True}).raise_for_status()
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        event = {"source_id": "stress", "playing": True, "position": 0,
                 "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 600}}
        bridge.send(json.dumps(event))
        wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
        client.post("/api/lyrics/import", json={"text": "\n".join(
            f"[00:{i:02}]Fixture line {i} (echo)" for i in range(60))}).raise_for_status()
        stop = threading.Event()
        failures = []

        def audio():
            try:
                with httpx.Client(base_url=BASE, headers={"Authorization": "Bearer " + backend["token"]}) as c:
                    beat = 0
                    while not stop.is_set():
                        c.post("/fixture/audio", json={"available": True, "status": "capturing",
                               "level": .6, "bass": .8, "beat": beat // 5}).raise_for_status()
                        beat += 1
                        stop.wait(.05)
            except Exception as error:
                failures.append(str(error))

        pump = threading.Thread(target=audio)
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 3840, "height": 2160}, device_scale_factor=2)
            cdp = page.context.new_cdp_session(page)
            cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            page.add_init_script("""window.draws=[];
                const clear=CanvasRenderingContext2D.prototype.clearRect;
                CanvasRenderingContext2D.prototype.clearRect=function(...args) {
                    window.draws.push(performance.now());return clear.apply(this,args);
                };""")
            page.goto(BASE + "/overlay.html#token=" + backend["overlay"])
            pump.start()
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "true")
            page.evaluate("window.draws=[]")
            page.wait_for_timeout(1500)
            metrics = page.evaluate("""() => {
                const c=document.querySelector('canvas'),times=window.draws;
                return {width:c.width,height:c.height,frames:times.length,
                    fps:times.length>1?(times.length-1)*1000/(times.at(-1)-times[0]):0,
                    font:getComputedStyle(document.querySelector('.lyric-stage')).fontSize};
            }""")
            assert metrics["width"] * metrics["height"] <= 1280 * 720 + 2000
            assert 0 < metrics["fps"] <= 34
            assert metrics["font"] == str(settings["font_size"]) + "px"
            page.evaluate("() => {const end=performance.now()+700;while(performance.now()<end){}}")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 40}))
            expect(page.locator(".current .lead-vocal")).to_contain_text("Fixture line 40")
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "true")
            stop.set()
            pump.join(timeout=5)
            assert not failures
            expect(page.locator(".beat-canvas")).to_have_attribute("data-active", "false", timeout=2500)
            (ROOT / "test-results" / "render-budget.json").write_text(json.dumps(metrics, indent=2))
        finally:
            stop.set()
            if pump.ident:
                pump.join(timeout=5)
            browser.close()
