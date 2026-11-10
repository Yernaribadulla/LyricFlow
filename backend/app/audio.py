"""Receive numeric levels from one explicitly captured browser tab. No system capture."""

import asyncio
import time
from collections import deque

from .models import AudioFrame, BrowserAudioEvent


class BeatAnalyzer:
    def __init__(self):
        self.history: deque[float] = deque(maxlen=30)
        self.previous = 0.0
        self.last_beat = -100.0
        self.beat = 0

    def process(self, level: float, bass: float, now: float, sensitivity: float = 1) -> int:
        energy = bass * 0.8 + level * 0.2
        baseline = sum(self.history) / len(self.history) if self.history else 0
        if (
            level > 0.005
            and energy > max(0.025, baseline * (1 + 0.7 / sensitivity))
            and energy > self.previous * 1.15
            and now - self.last_beat >= 0.24
        ):
            self.beat += 1
            self.last_beat = now
        self.history.append(energy)
        self.previous = energy
        return self.beat


class AudioService:
    def __init__(self):
        self.frame = AudioFrame()
        self.listeners: set[asyncio.Queue] = set()
        self.sources: dict[str, tuple[float, AudioFrame, BeatAnalyzer]] = {}

    def ingest(self, event: BrowserAudioEvent, engine) -> None:
        # Never accept raw audio, unknown tabs, or an unbounded set of analysis sources.
        if event.source_id not in engine.sources:
            return
        now = time.monotonic()
        old = self.sources.get(event.source_id)
        analyzer = old[2] if old and now - old[0] < 2 else BeatAnalyzer()
        beat = analyzer.process(event.level, event.bass, now, engine.settings.fx_sensitivity)
        frame = AudioFrame(
            available=event.available,
            status="capturing" if event.available else "waiting_tab",
            device=engine.sources[event.source_id].event.source_name,
            level=event.level if event.available else 0,
            bass=event.bass if event.available else 0,
            beat=beat,
        )
        self.sources[event.source_id] = (now, frame, analyzer)

    def publish(self, frame: AudioFrame) -> None:
        self.frame = frame
        message = frame.model_dump()
        for queue in self.listeners.copy():
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)

    def select(self, engine) -> AudioFrame:
        if not engine.settings.fx_enabled:
            return AudioFrame(status="disabled")
        active = engine.sources.get(engine.active)
        if not active or not active.event.playing:
            return AudioFrame(status="waiting")
        captured = self.sources.get(engine.active)
        if not captured:
            return AudioFrame(status="waiting_tab")
        if time.monotonic() - captured[0] > 0.5:
            return AudioFrame(status="stalled", beat=captured[1].beat)
        return captured[1]

    async def run(self, engine) -> None:
        while True:
            now = time.monotonic()
            self.sources = {key: value for key, value in self.sources.items() if now - value[0] < 12}
            self.publish(self.select(engine))
            await asyncio.sleep(0.05 if engine.settings.fx_enabled else 0.25)
