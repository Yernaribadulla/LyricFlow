"""Short, reproducible measurement; no external lyrics, no long-run memory claims."""

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import psutil
from playwright.sync_api import sync_playwright
from process_utils import process_tree, stop_process
from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parents[1]


def main():
    results = {"scope": "Fixture provider; real backend and Chromium; short run, not a soak test"}
    with tempfile.TemporaryDirectory(prefix="lyricflow-benchmark-", ignore_cleanup_errors=True) as temporary:
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "tests.e2e.live_app:app", "--port", "18868", "--no-access-log"],
            cwd=ROOT,
            env={**os.environ, "LYRICFLOW_DATA_DIR": temporary},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base = "http://127.0.0.1:18868"
            for _ in range(100):
                try:
                    if httpx.get(base + "/api/health", timeout=1).status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.1)
            measured = max(process_tree(process), key=lambda p: p.memory_info().rss)
            results["python"] = sys.version.split()[0]
            results["logical_cpus"] = psutil.cpu_count()
            results["backend_idle_cpu_percent_one_core_10s"] = measured.cpu_percent(interval=10)
            results["backend_idle_rss_mib"] = round(measured.memory_info().rss / 2**20, 2)
            token = (Path(temporary) / "token.txt").read_text()
            overlay_token = (Path(temporary) / "overlay-token.txt").read_text()
            with connect("ws://127.0.0.1:18868/ws/browser") as browser, sync_playwright() as playwright:
                browser.send(json.dumps({"type": "auth", "token": token}))
                browser.recv()
                chromium = playwright.chromium.launch(headless=True)
                page = chromium.new_page(viewport={"width": 1920, "height": 1080})
                page.goto(base + "/overlay#token=" + overlay_token)
                event = {
                    "type": "checkpoint",
                    "source_id": "benchmark",
                    "source_name": "Owned fixture",
                    "track": {"title": "Test Signal", "artist": "LyricFlow", "duration": 60},
                    "position": 0,
                    "playing": True,
                    "rate": 1,
                }
                before_cpu = sum(measured.cpu_times()[:2])
                before_rss = measured.memory_info().rss
                start = time.perf_counter()
                for second in range(15):
                    event["position"] = second % 8
                    event["sent_at"] = time.time()
                    browser.send(json.dumps(event))
                    page.wait_for_timeout(1000)
                elapsed = time.perf_counter() - start
                results["backend_active_cpu_percent_one_core_15s"] = round(
                    (sum(measured.cpu_times()[:2]) - before_cpu) / elapsed * 100, 2
                )
                results["backend_active_rss_mib"] = round(measured.memory_info().rss / 2**20, 2)
                results["backend_rss_delta_mib_15s"] = round(
                    (measured.memory_info().rss - before_rss) / 2**20, 2
                )
                intervals = page.evaluate("""() => new Promise(resolve => {
                    const values=[]; let last=performance.now();
                    function tick(now) {values.push(now-last);last=now;if(values.length<180)requestAnimationFrame(tick);else resolve(values.slice(1));}
                    requestAnimationFrame(tick);
                })""")
                results["headless_overlay_raf_median_ms"] = round(statistics.median(intervals), 2)
                results["headless_overlay_raf_p95_ms"] = round(
                    sorted(intervals)[int(0.95 * len(intervals))], 2
                )
                results["headless_overlay_raf_mean_fps"] = round(1000 / statistics.mean(intervals), 2)
                results["note"] = (
                    "RAF cadence is not proof of GPU compositing quality or OBS output FPS. CPU percent is relative to one logical CPU. Chromium RAM is not included in backend RSS."
                )
                chromium.close()
        finally:
            stop_process(process)
    target = ROOT / "test-results" / "performance.json"
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
