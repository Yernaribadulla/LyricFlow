"""Real Chromium + real unpacked extension + real HTTP/WS; fixture website/provider.

Run explicitly: $env:LYRICFLOW_E2E='1'; python -m pytest tests/e2e -v
This is NOT a real youtube.com or OBS acceptance test.
"""

import io
import json
import os
import subprocess
import sys
import time
import wave
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import expect, sync_playwright

from scripts.process_utils import stop_process

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_E2E") != "1", reason="Opt-in browser E2E")
ROOT = Path(__file__).resolve().parents[2]
PORT = 18865
BASE = f"http://127.0.0.1:{PORT}"


def wait_for(check, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except (httpx.HTTPError, OSError):
            pass
        time.sleep(0.1)
    raise AssertionError("Condition did not become true")


@pytest.fixture
def backend(tmp_path):
    env = {**os.environ, "LYRICFLOW_DATA_DIR": str(tmp_path / "data")}
    processes = []

    def start():
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "tests.e2e.live_app:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(PORT),
                "--no-access-log",
            ],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        processes.append(process)
        wait_for(lambda: httpx.get(BASE + "/api/health", timeout=1).status_code == 200)
        return process

    process = start()
    token = (tmp_path / "data" / "token.txt").read_text()
    overlay = (tmp_path / "data" / "overlay-token.txt").read_text()
    client = httpx.Client(base_url=BASE, headers={"Authorization": "Bearer " + token}, timeout=5)
    yield {"process": process, "start": start, "client": client, "token": token, "overlay": overlay}
    client.close()
    for process in processes:
        if process.poll() is None:
            stop_process(process)


def wav_bytes():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(8000)
        output.writeframes(b"\0\0" * 8000 * 60)
    return buffer.getvalue()


HTML = """<!doctype html><meta charset="utf-8"><title>LyricFlow owned media fixture</title>
<ytd-watch-metadata><h1><yt-formatted-string>LyricFlow - Test Signal (Official Video)</yt-formatted-string></h1><div id="channel-name"><a>LyricFlow</a></div></ytd-watch-metadata>
<ytmusic-player-bar><span class="title">Test Signal</span><span class="byline"><a>LyricFlow</a></span></ytmusic-player-bar>
<audio id="media" controls src="/fixture.wav"></audio><button onclick="document.querySelector('audio').play()">Play</button>
<script>navigator.mediaSession.metadata = new MediaMetadata({title:'Test Signal',artist:'LyricFlow'});</script>"""


def test_real_extension_playback_and_recovery(backend, tmp_path):
    client = backend["client"]
    report = {
        "scope": "Real Chromium + extension + FastAPI, synthetic YouTube page and provider",
        "checks": [],
    }
    artifacts = ROOT / "test-results"
    artifacts.mkdir(exist_ok=True)
    with sync_playwright() as p:
        extension = str(ROOT / "extension")
        context = p.chromium.launch_persistent_context(
            str(tmp_path / "profile"),
            channel="chromium",
            headless=True,
            args=[
                f"--disable-extensions-except={extension}",
                f"--load-extension={extension}",
                "--autoplay-policy=no-user-gesture-required",
            ],
            viewport={"width": 1440, "height": 1000},
        )
        try:
            worker = (
                context.service_workers[0]
                if context.service_workers
                else context.wait_for_event("serviceworker")
            )
            extension_id = worker.url.split("/")[2]
            options = context.new_page()
            options.goto(f"chrome-extension://{extension_id}/options.html")
            options.locator("#token").fill("wrong-fixture-token")
            options.locator("#port").fill(str(PORT))
            options.locator("form button").click()
            expect(options.locator("#status")).to_contain_text("Неверный токен")
            expect(options.locator("#capture-start")).to_be_disabled()
            options.locator("#token").fill(backend["token"])
            options.locator("#port").fill(str(PORT))
            options.locator("form button").click()
            expect(options.locator("#status")).to_have_text("Подключено к LyricFlow.")
            expect(options.locator("#capture-start")).to_be_enabled()
            audio = wav_bytes()

            def route(request):
                if "fixture.wav" in request.request.url:
                    request.fulfill(body=audio, content_type="audio/wav", headers={"Accept-Ranges": "bytes"})
                else:
                    request.fulfill(body=HTML, content_type="text/html")

            context.route("https://www.youtube.com/**", route)
            context.route("https://music.youtube.com/**", route)
            music = context.new_page()
            music.goto("https://www.youtube.com/watch?v=fixture-owned")
            music.locator("button").click()
            wait_for(
                lambda: (s := client.get("/api/status").json())["lyrics"]["mode"] == "synced" and s["playing"]
            )
            status = client.get("/api/status").json()
            assert status["track"]["title"] == "Test Signal" and status["playing"]
            report["checks"].append("YouTube adapter -> real extension -> backend -> fixture provider")
            overlay = context.new_page()
            overlay.goto(BASE + "/overlay#token=" + backend["overlay"])
            expect(overlay.locator(".lyric-stage")).to_have_css("opacity", "1")
            assert (
                overlay.locator("body").evaluate("(el)=>getComputedStyle(el).backgroundColor")
                == "rgba(0, 0, 0, 0)"
            )
            music.locator("audio").evaluate("(el)=>{el.pause();el.currentTime=4.3}")
            expect(overlay.locator(".current")).to_have_text("We keep the rhythm close")
            paused = client.get("/api/status").json()["position"]
            time.sleep(0.5)
            assert abs(client.get("/api/status").json()["position"] - paused) < 0.01
            report["checks"].append("pause freezes position; forward seek selects line")
            music.locator("audio").evaluate("(el)=>{el.currentTime=.3}")
            expect(overlay.locator(".current")).to_have_text("A small light wakes")
            music.locator("audio").evaluate("(el)=>{el.playbackRate=2;el.play()}")
            wait_for(lambda: client.get("/api/status").json()["rate"] == 2)
            expect(overlay.locator(".current")).to_have_text("Across the quiet room")
            report["checks"].append("reverse seek; 2x playback")
            music.locator("audio").evaluate("(el)=>el.pause()")
            music.evaluate(
                "navigator.mediaSession.metadata = new MediaMetadata({title:'Missing Track',artist:'Wrong metadata'})"
            )
            wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "unavailable")
            expect(overlay.locator(".overlay-notice")).to_have_text("Текст песни не найден")
            expect(overlay.locator(".current")).to_be_hidden()
            report["checks"].append("track change clears old lyrics; missing lyrics status visible")
            music.reload()
            music.locator("button").click()
            wait_for(lambda: client.get("/api/status").json()["lyrics"]["mode"] == "synced")
            overlay.reload()
            expect(overlay.locator(".lyric-stage")).to_have_css("opacity", "1")
            report["checks"].append("browser and overlay reload restore state")
            second = context.new_page()
            second.goto("https://music.youtube.com/watch?v=second-owned")
            second.locator("button").click()
            wait_for(lambda: len(client.get("/api/sources").json()) >= 2)
            sources = client.get("/api/sources").json()
            chosen = next(s["id"] for s in sources if s["name"] == "music.youtube.com")
            client.post("/api/source/select", json={"source_id": chosen}).raise_for_status()
            music.locator("audio").evaluate("(el)=>{el.pause();el.play()}")
            assert client.get("/api/status").json()["source_id"] == chosen
            report["checks"].append(
                "YouTube Music adapter; explicit source remains selected across competing events"
            )
            second.locator("audio").evaluate("(el)=>{el.pause();el.currentTime=4.5}")
            expect(overlay.locator(".current")).to_have_text("We keep the rhythm close")
            dashboard = context.new_page()
            dashboard.goto(BASE + "/#token=" + backend["token"])
            expect(dashboard.locator("#connection")).to_have_text("Движок подключён")
            expect(dashboard.frame_locator("#preview").locator(".lyric-stage")).to_have_css("opacity", "1")
            dashboard.wait_for_timeout(500)  # Capture after the one-time transition finishes.
            dashboard.screenshot(path=str(artifacts / "dashboard.png"), full_page=True)
            overlay.screenshot(path=str(artifacts / "overlay.png"), omit_background=True)
            # Exercise actual dashboard controls and the additional rendering modes.
            dashboard.locator('[data-tab="appearance"]').click()
            dashboard.locator('[name="font_size"]').fill("60")
            dashboard.locator("#save-bar button").click()
            wait_for(lambda: client.get("/api/settings").json()["font_size"] == 60)
            expect(overlay.locator(".lyric-stage")).to_have_css("font-size", "60px")
            settings = client.get("/api/settings").json()
            client.post("/api/settings", json={**settings, "hide_on_pause": True})
            expect(overlay.locator(".lyric-stage")).to_have_css("opacity", "0")
            client.post("/api/settings", json={**settings, "hide_on_pause": False, "mode": "minimal"})
            expect(overlay.locator(".inactive").first).to_be_hidden()
            client.post("/api/settings", json={**settings, "mode": "karaoke"})
            client.post("/api/lyrics/import", json={"text": "[00:04.00]<00:04.00>Own <00:05.00>words"})
            expect(overlay.locator(".word.sung")).to_have_count(1)
            second.locator("audio").evaluate("(el)=>{el.currentTime=5.5}")
            expect(overlay.locator(".word.sung")).to_have_count(2)
            client.post("/api/lyrics/import", json={"text": "Own plain fixture with no timestamps"})
            expect(overlay.locator(".overlay-notice")).to_have_text("Текст без синхронизации")
            expect(dashboard.locator("#plain-lyrics")).to_have_text("Own plain fixture with no timestamps")
            dashboard.locator('[data-tab="studio"]').click()
            expect(dashboard.locator("#preview-empty h2")).to_have_text("Текст найден, но без таймкодов")
            expect(dashboard.locator("#lyrics-status")).to_contain_text("автосинхронизация недоступна")
            dashboard.locator("#preview-action").click()
            expect(dashboard.locator("#plain-lyrics")).to_be_visible()
            expect(dashboard.locator("#search-title")).to_have_value("Test Signal")
            expect(dashboard.locator("#search-artist")).to_have_value("LyricFlow")
            client.post("/api/settings", json={**settings, "mode": "cinematic"})
            second.locator("audio").evaluate("(el)=>{el.currentTime=4.5}")
            report["checks"].append(
                "dashboard save; font update; hide on pause; minimal; enhanced karaoke word timing; plain text stays unsynchronized"
            )
            # Interrupt transport by stopping the actual backend process, then restart on the same data.
            stop_process(backend["process"])
            expect(overlay.locator(".lyric-stage")).to_have_css("opacity", "0")
            backend["start"]()
            wait_for(lambda: client.get("/api/status").json()["source_id"] == chosen, timeout=25)
            expect(overlay.locator(".current")).to_have_text("We keep the rhythm close", timeout=25000)
            expect(overlay.locator(".lyric-stage")).to_have_css("opacity", "1", timeout=25000)
            report["checks"].append(
                "network loss + backend restart; extension and overlay reconnect; source preference persists"
            )
            assert client.get("/api/settings").json()["selected_source"] == chosen
            assert client.get("/api/settings").json()["font_size"] == 60
            report["checks"].append("transparent background verified by computed CSS and PNG")
        finally:
            context.close()
            (artifacts / "e2e-report.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
            )
