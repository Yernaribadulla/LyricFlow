import json
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from websockets.sync.client import connect

from tests.e2e.test_browser_pipeline import BASE, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")


def test_languages_and_scoped_reset_keep_drafts_and_user_text(backend):  # noqa: F811
    client = backend["client"]
    initial = client.get("/api/settings").json()
    client.post(
        "/api/settings", json={**initial, "font_size": 100, "offset_ms": 700, "position_y": 20}
    ).raise_for_status()
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(BASE + "/#token=" + backend["token"])
            expect(page.locator('[name="font_size"]')).to_have_value("100")
            page.locator('[data-tab="playback"]').click()
            page.locator('[name="offset_ms"]').fill("1200")
            page.locator("#search-title").fill("Студия")
            page.locator('[data-language="en"]').click()
            expect(page.locator("#page-title")).to_have_text("Playback")
            expect(page.locator('[name="offset_ms"]')).to_have_value("1200")
            expect(page.locator("#search-title")).to_have_value("Студия")
            expect(page.locator("#search-title")).to_have_attribute("placeholder", "Song title")
            page.locator('[data-tab="appearance"]').click()
            expect(page.locator("#reset-appearance")).to_have_text("Reset appearance")
            page.locator("#reset-appearance").click()
            expect(page.locator('[name="font_size"]')).to_have_value(str(initial["font_size"]))
            expect(page.locator('[name="offset_ms"]')).to_have_value("1200")
            saved = client.get("/api/settings").json()
            assert saved["offset_ms"] == 700 and saved["position_y"] == 20 and saved["language"] == "en"
            page.reload()
            expect(page.locator("#page-title")).to_have_text("Studio")
            expect(page.locator('[name="offset_ms"]')).to_have_value("700")
            # Inspect interface text only; data-user-content and text input are explicitly excluded.
            untranslated = page.evaluate("""() => {
                const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),found=[];
                while(walker.nextNode()) {const n=walker.currentNode;
                    if(!n.parentElement.closest('[data-user-content],input,textarea,script,style,[data-language]') && /[а-яё]/i.test(n.nodeValue)) found.push(n.nodeValue.trim());}
                return found;
            }""")
            assert not untranslated, untranslated
            page.locator('[data-language="ru"]').click()
            expect(page.locator("#page-title")).to_have_text("Студия")
            expect(page.locator("#reset-appearance")).to_have_text("Сбросить оформление")
            expect(page.locator("#search-title")).to_have_attribute("placeholder", "Название песни")
        finally:
            browser.close()


def test_overlay_notices_follow_language_but_song_text_does_not(backend):  # noqa: F811
    client = backend["client"]
    with connect(BASE.replace("http:", "ws:") + "/ws/browser") as bridge, sync_playwright() as p:
        bridge.send(json.dumps({"type": "auth", "token": backend["token"]}))
        bridge.recv()
        event = {
            "source_id": "language-test",
            "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
            "position": 0,
            "playing": False,
        }
        bridge.send(json.dumps(event))
        wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
        client.post(
            "/api/lyrics/import", json={"text": "[00:05]Студия\n[00:10]Оформление"}
        ).raise_for_status()
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(BASE + "/overlay.html#token=" + backend["overlay"])
            expect(page.locator(".overlay-notice")).to_have_text("Скоро начнётся вокал…")
            client.post("/api/settings/language", json={"language": "en"}).raise_for_status()
            expect(page.locator(".overlay-notice")).to_have_text("music's coming...")
            bridge.send(json.dumps({**event, "type": "seeked", "position": 6}))
            expect(page.locator(".current")).to_have_text("Студия")
            client.post("/api/settings/language", json={"language": "ru"}).raise_for_status()
            expect(page.locator(".current")).to_have_text("Студия")
        finally:
            browser.close()
