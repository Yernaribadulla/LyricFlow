import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, ROOT, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


@pytest.mark.parametrize("query", ["", "?personal=1"])
def test_cinematic_moves_the_same_lines_without_text_replacement_or_blink(backend, query):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post("/api/settings", json={**settings, "animation_ms": 650, "intensity": 0.55}).raise_for_status()
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        event = {
            "source_id": "motion",
            "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
            "position": 3.2,
            "playing": False,
        }
        bridge.send(json.dumps(event))
        wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
        client.post(
            "/api/lyrics/import",
            json={
                "text": "[00:00]First line\n[00:03]Keep this line\n[00:06]Move this line (echo)\n[00:09]Following line\n[00:12]Final line"
            },
        ).raise_for_status()
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            page.goto(BASE + "/overlay.html" + query + "#token=" + backend["overlay"])
            expect(page.locator(".current")).to_have_text("Keep this line")
            before = page.evaluate("""() => {
                window.nextRow=document.querySelector('[data-line-index="2"]');
                window.nextText=nextRow.querySelector('.lead-vocal');
                window.oldCurrent=document.querySelector('.current');
                return nextRow.getBoundingClientRect().y;
            }""")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 6.2}))
            expect(page.locator(".current")).to_have_attribute("data-line-index", "2")
            samples = page.evaluate("""() => {
                const current=document.querySelector('.current'), animation=current.getAnimations()[0];
                const same=current===nextRow && current.querySelector('.lead-vocal')===nextText;
                const oldRetained=oldCurrent===document.querySelector('[data-line-index="1"]');
                const result={same,oldRetained,samples:[]};
                for(const time of [0,325,650]) {
                    for(const el of document.querySelectorAll('.lyric-line'))for(const a of el.getAnimations()){a.pause();a.currentTime=time;}
                    result.samples.push({y:current.getBoundingClientRect().y,opacity:Number(getComputedStyle(current).opacity)});
                }
                result.duration=animation.effect.getTiming().duration;
                return result;
            }""")
            assert samples["same"] and samples["oldRetained"]
            assert samples["duration"] == 650
            start, middle, end = samples["samples"]
            assert start["y"] == pytest.approx(before, abs=1)
            assert start["y"] > middle["y"] > end["y"]
            assert all(sample["opacity"] >= 0.44 for sample in samples["samples"])
            assert end["opacity"] == 1
            page.evaluate(
                "() => document.querySelectorAll('.lyric-line').forEach(el=>el.getAnimations().forEach(a=>a.finish()))"
            )
            expect(page.locator(".outgoing")).to_have_count(0)
            page.screenshot(
                path=str(ROOT / "test-results" / ("motion-personal.png" if query else "motion-stream.png")),
                omit_background=True,
            )
            # A new seek interrupts the transition without retaining an unbounded set of old lines.
            for position in [9.2, 3.2, 6.2]:
                bridge.send(json.dumps({**event, "type": "seeked", "position": position}))
                expect(page.locator(".current")).to_have_attribute("data-line-index", str(int(position // 3)))
                assert page.locator(".lyric-line").count() <= 5
            page.emulate_media(reduced_motion="reduce")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 9.2}))
            expect(page.locator(".current")).to_have_text("Following line")
            assert page.locator(".current").evaluate("(el)=>el.getAnimations().length") == 0
        finally:
            browser.close()
