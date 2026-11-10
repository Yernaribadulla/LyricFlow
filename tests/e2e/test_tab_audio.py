"""Exercise real tabCapture with owned audio, including a competing noisy tab."""

import array
import io
import math
import os
import wave

import pytest
from playwright.sync_api import sync_playwright

from tests.e2e.test_browser_pipeline import BASE, HTML, PORT, ROOT, backend, wait_for  # noqa: F401

pytestmark = pytest.mark.skipif(os.getenv("LYRICFLOW_CAPTURE_E2E") != "1", reason="Opt-in tab capture E2E")


def pulse_wav():
    samples = array.array(
        "h",
        (
            int(12000 * math.sin(i * 2 * math.pi * 80 / 16000)) if i % 8000 < 2000 else 0
            for i in range(16000 * 60)
        ),
    )
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(samples.tobytes())
    return buffer.getvalue()


def test_selected_tab_audio_isolated_from_other_tab(backend, tmp_path):  # noqa: F811
    client = backend["client"]
    settings = client.get("/api/settings").json()
    client.post("/api/settings", json={**settings, "fx_enabled": True}).raise_for_status()
    with sync_playwright() as p:
        extension = str(ROOT / "extension")
        context = p.chromium.launch_persistent_context(
            str(tmp_path / "profile"),
            channel="chromium",
            headless=False,
            args=[
                f"--disable-extensions-except={extension}",
                f"--load-extension={extension}",
                "--autoplay-policy=no-user-gesture-required",
            ],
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
            options.locator("#token").fill(backend["token"])
            options.locator("#port").fill(str(PORT))
            options.locator("form button").click()
            audio = pulse_wav()
            context.route(
                "https://www.youtube.com/**",
                lambda route: route.fulfill(
                    body=audio if "fixture.wav" in route.request.url else HTML,
                    content_type="audio/wav" if "fixture.wav" in route.request.url else "text/html",
                ),
            )
            music = context.new_page()
            music.goto("https://www.youtube.com/watch?v=fixture-owned")
            music.locator("button").click()
            music.locator("audio").evaluate("(el)=>{el.loop=true}")
            wait_for(lambda: client.get("/api/status").json()["playing"])
            selected = client.get("/api/status").json()["source_id"]
            client.post("/api/source/select", json={"source_id": selected}).raise_for_status()
            music.bring_to_front()
            print('Manual step: press Alt+Shift+L in the owned fixture tab to grant tabCapture.', flush=True)
            wait_for(lambda: client.get("/api/status").json()["audio"]["available"], timeout=180)
            wait_for(lambda: client.get("/api/status").json()["audio"]["beat"] >= 3)
            # Keep the selected media playing silently; a separate tab makes loud bass pulses.
            music.locator("audio").evaluate("(el)=>{el.volume=0}")
            other = context.new_page()
            other.goto("https://www.youtube.com/watch?v=competing-owned")
            other.locator("button").click()
            music.wait_for_timeout(1200)
            before = client.get("/api/status").json()["audio"]["beat"]
            for _ in range(12):
                music.wait_for_timeout(100)
                frame = client.get("/api/status").json()["audio"]
                assert frame["available"] and frame["level"] < 0.005 and frame["beat"] == before
            music.locator("audio").evaluate("(el)=>{el.volume=1}")
            wait_for(lambda: client.get("/api/status").json()["audio"]["beat"] > before)
            music.locator("audio").evaluate("(el)=>el.pause()")
            wait_for(lambda: client.get("/api/status").json()["audio"]["status"] == "waiting")
            options.locator("#capture-stop").click()
            music.locator("audio").evaluate("(el)=>el.play()")
            wait_for(
                lambda: client.get("/api/status").json()["audio"]["status"] in ("waiting_tab", "stalled")
            )
        finally:
            context.close()
