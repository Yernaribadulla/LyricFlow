from bisect import bisect_right
from dataclasses import dataclass
from time import monotonic


def active_line(times: list[float], position: float, offset_ms: int = 0) -> int:
    return bisect_right(times, position + offset_ms / 1000) - 1


@dataclass
class PlaybackClock:
    position: float = 0
    playing: bool = False
    rate: float = 1
    anchor: float = 0
    duration: float = 0

    def update(self, position: float, playing: bool, rate: float, duration: float = 0) -> None:
        self.position, self.playing, self.rate = position, playing, rate
        self.duration, self.anchor = duration, monotonic()

    def now(self) -> float:
        value = self.position + (monotonic() - self.anchor) * self.rate * self.playing
        return max(0, min(value, self.duration) if self.duration else value)
