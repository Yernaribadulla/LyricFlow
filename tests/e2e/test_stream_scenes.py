import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


@pytest.mark.parametrize("overlay_path", ["/overlay", "/overlay.html"])
def test_chroma_covers_empty_viewport_and_normal_overlay_stays_transparent(backend, overlay_path):  # noqa: F811
    from base64 import b64encode

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 640, "height": 360})
            for query, pixel in [("?chroma=1", [0, 255, 0, 255]), ("", [0, 0, 0, 0])]:
                page.goto(BASE + overlay_path + query + "#token=" + backend["overlay"])
                expect(page.locator(".lyric-stage")).to_have_count(1)
                for width, height in [(640, 360), (360, 640)]:
                    page.set_viewport_size({"width": width, "height": height})
                    png = b64encode(page.screenshot(omit_background=True)).decode()
                    pixels = page.evaluate("""async png => {
                        const img=new Image(); img.src='data:image/png;base64,'+png; await img.decode();
                        const canvas=document.createElement('canvas');
                        canvas.width=img.width; canvas.height=img.height;
                        const ctx=canvas.getContext('2d'); ctx.drawImage(img,0,0);
                        return [[0,0],[img.width>>1,img.height>>1],[img.width-1,img.height-1]]
                            .map(([x,y])=>Array.from(ctx.getImageData(x,y,1,1).data));
                    }""", png)
                    assert pixels == [pixel] * 3
        finally:
            browser.close()


@pytest.mark.parametrize("overlay_path", ["/overlay", "/overlay.html"])
def test_intro_gaps_backing_and_automatic_karaoke(backend, overlay_path):  # noqa: F811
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
            page.goto(BASE + overlay_path + "#token=" + backend["overlay"])
            expect(page.locator(".overlay-notice")).to_have_text("Скоро начнётся вокал…")
            expect(page.locator(".lyric-stage")).to_have_attribute("data-mode", "karaoke")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 6.5}))
            expect(page.locator(".current")).to_be_visible()
            expect(page.locator(".current .word.sung")).to_have_count(2)
            expect(page.locator(".current .backing-vocal")).to_have_count(2)
            expect(page.locator(".current .backing-line")).to_have_css("opacity", "0.62")
            layout = page.locator(".current").evaluate("""el => {
                const lead=el.querySelector('.lead-vocal'),back=el.querySelector('.backing-line');
                return {leadBottom:lead.getBoundingClientRect().bottom,backTop:back.getBoundingClientRect().top,
                    ratio:parseFloat(getComputedStyle(back).fontSize)/parseFloat(getComputedStyle(lead).fontSize)};
            }""")
            assert layout["backTop"] > layout["leadBottom"]
            assert layout["ratio"] == pytest.approx(0.65)
            bridge.send(json.dumps({**event, "type": "seeked", "position": 9}))
            expect(page.locator(".overlay-notice")).to_have_text("♫")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 21}))
            expect(page.locator(".current")).to_have_text("Next verse")
            # Moving backing vocals below the lead must not reorder their karaoke timestamps.
            client.post(
                "/api/lyrics/import",
                json={"text": "[00:00]<00:00>До <00:01>(эхо) <00:02>после <00:03>(да)конец<00:04>"},
            ).raise_for_status()
            bridge.send(json.dumps({**event, "type": "seeked", "position": 1.5}))
            expect(page.locator(".current .lead-vocal")).to_have_text("До после конец")
            expect(page.locator(".current .backing-line")).to_have_text("(эхо) (да)")
            expect(page.locator(".current .lead-vocal .sung")).to_have_count(1)
            expect(page.locator(".current .backing-line .sung")).to_have_count(1)
            bridge.send(json.dumps({**event, "type": "seeked", "position": 3.2}))
            expect(page.locator(".current .lead-vocal .sung")).to_have_count(3)
            expect(page.locator(".current .backing-line .sung")).to_have_count(2)
            client.post(
                "/api/settings", json={**settings, "auto_karaoke": True, "backing_vocals": "hide"}
            ).raise_for_status()
            expect(page.locator(".current .backing-line")).to_be_hidden()
            expect(page.locator(".current .lead-vocal")).to_be_visible()
            client.post(
                "/api/settings", json={**settings, "auto_karaoke": True, "backing_vocals": "normal"}
            ).raise_for_status()
            expect(page.locator(".current .backing-line")).to_be_visible()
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
