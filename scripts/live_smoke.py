"""Optional real network diagnostic, kept separate from deterministic tests."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import expect, sync_playwright
from process_utils import stop_process

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="https://www.youtube.com/watch?v=dQw4w9WgXc")
    parser.add_argument("--label", default="live-smoke")
    args = parser.parse_args()
    report = {"scope": "Real youtube.com + unpacked extension + production LRCLIB provider; no mocks"}
    with tempfile.TemporaryDirectory(prefix="lyricflow-live-", ignore_cleanup_errors=True) as temporary:
        directory = Path(temporary)
        process = subprocess.Popen(
            [sys.executable, "-m", "desktop.launcher", "--headless", "--port", "18869"],
            cwd=ROOT,
            env={**os.environ, "LYRICFLOW_DATA_DIR": str(directory / "data")},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base = "http://127.0.0.1:18869"
            for _ in range(100):
                try:
                    if httpx.get(base + "/api/health", timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.1)
            token = (directory / "data" / "token.txt").read_text()
            with (
                httpx.Client(base_url=base, headers={"Authorization": "Bearer " + token}) as api,
                sync_playwright() as p,
            ):
                extension = str(ROOT / "extension")
                context = p.chromium.launch_persistent_context(
                    str(directory / "profile"),
                    channel="chromium",
                    headless=True,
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
                    options = context.new_page()
                    options.goto("chrome-extension://" + worker.url.split("/")[2] + "/options.html")
                    options.locator("#token").fill(token)
                    options.locator("#port").fill("18869")
                    options.locator("form button").click()
                    page = context.new_page()
                    try:
                        page.goto(args.url, wait_until="domcontentloaded", timeout=30000)
                        page.wait_for_timeout(12000)
                        video = page.locator("video").first
                        if video.count():
                            report["video"] = video.evaluate(
                                "(el)=>({paused:el.paused,position:el.currentTime,duration:Number.isFinite(el.duration)?el.duration:null,readyState:el.readyState,error:el.error?.message})"
                            )
                        status = api.get("/api/status").json()
                        report["windows_media"] = status["windows_media"]
                        report["track"] = status["track"]
                        report["playing"] = status["playing"]
                        report["lyrics_mode"] = status["lyrics"]["mode"]
                        report["lyrics_lines"] = len(status["lyrics"]["lines"])
                        report["status"] = status["status"]
                        report["page_title"] = page.title()
                        if (
                            status["lyrics"]["mode"] == "synced"
                            and report.get("video", {}).get("readyState", 0) >= 2
                        ):
                            overlay_token = (directory / "data" / "overlay-token.txt").read_text()
                            overlay = context.new_page()
                            overlay.goto(base + "/overlay#token=" + overlay_token)
                            video.evaluate("(el)=>el.pause()")
                            page.wait_for_timeout(1000)
                            paused = api.get("/api/status").json()
                            page.wait_for_timeout(300)
                            report["pause_frozen"] = (
                                abs(api.get("/api/status").json()["position"] - paused["position"]) < 0.01
                            )
                            video.evaluate("(el)=>{el.currentTime=30}")
                            page.wait_for_timeout(1200)
                            seek = api.get("/api/status").json()
                            expected_line = next(
                                (
                                    line["text"]
                                    for line in reversed(seek["lyrics"]["lines"])
                                    if line["time"] <= seek["position"]
                                ),
                                "",
                            )
                            expect(overlay.locator(".current")).to_have_text(expected_line, timeout=5000)
                            report["seek_overlay_matches_lrc"] = True
                            report["seek_backend_position_error_ms"] = round(
                                abs(seek["position"] - video.evaluate("(el)=>el.currentTime")) * 1000, 2
                            )
                            report["transparent_body"] = overlay.locator("body").evaluate(
                                "(el)=>getComputedStyle(el).backgroundColor"
                            )
                            video.evaluate("(el)=>{el.currentTime=5;el.play()}")
                            page.wait_for_timeout(1500)
                            samples = []
                            for _ in range(5):
                                media_position = video.evaluate("(el)=>el.currentTime")
                                server_position = api.get("/api/status").json()["position"]
                                samples.append(abs(server_position - media_position) * 1000)
                                page.wait_for_timeout(100)
                            report["playback_position_max_error_ms_5_samples"] = round(max(samples), 2)
                        # Diagnose access failure without storing lyrics or user account data.
                        report["page_excerpt"] = page.locator("body").inner_text()[:500]
                        (ROOT / "test-results").mkdir(exist_ok=True)
                        page.screenshot(path=str(ROOT / "test-results" / (args.label + ".png")))
                    except Exception as exc:
                        report["network_or_browser_error"] = str(exc)[:500]
                finally:
                    context.close()
        finally:
            stop_process(process)
    (ROOT / "test-results" / (args.label + ".json")).write_text(
        json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(report, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
