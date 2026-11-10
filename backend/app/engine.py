import asyncio
import logging
import time
from dataclasses import dataclass, field
from queue import Queue

from .models import BrowserEvent, Lyrics, Settings, Snapshot, StateEvent
from .providers import LRCLib
from .source_check import corroborate
from .storage import Storage
from .synchronization import PlaybackClock

log = logging.getLogger(__name__)


@dataclass
class Source:
    event: BrowserEvent
    seen: float = field(default_factory=time.monotonic)
    clock: PlaybackClock = field(default_factory=PlaybackClock)


class Engine:
    def __init__(self, store: Storage, provider: LRCLib):
        self.store, self.provider = store, provider
        self.settings = store.settings()
        self.sources: dict[str, Source] = {}
        self.active: str | None = None
        self.track_key = ""
        self.lyrics = Lyrics()
        self.lyrics_revision = 0
        self.revision = 0
        self.status = "Waiting for music"
        self.listeners: set[asyncio.Queue] = set()
        self.lookup: asyncio.Task | None = None
        self.generation = 0
        self.windows_status = "Not started"
        self.desktop_available = False
        self.desktop_requests = Queue(maxsize=4)

    def snapshot(self) -> Snapshot:
        source = self.sources.get(self.active)
        agreement, note = 0, ""
        if source and self.settings.compare_sources:
            _, agreement, note = corroborate(source, self.sources.values())
        return Snapshot(
            track=source.event.track if source else None,
            track_identity=source.event.track.identity() if source else "",
            source_id=self.active,
            position=source.clock.now() if source else 0,
            playing=source.event.playing if source else False,
            rate=source.event.rate if source else 1,
            lyrics=self.lyrics,
            lyrics_revision=self.lyrics_revision,
            settings=self.settings,
            status=self.status,
            source_agreement=agreement,
            source_note=note,
        )

    def message(self, event="state") -> dict:
        return StateEvent(
            type=event, revision=self.revision, server_time=time.time(), state=self.snapshot()
        ).model_dump()

    def broadcast(self, event: str) -> None:
        self.revision += 1
        message = self.message(event)
        for queue in self.listeners.copy():
            # Each message contains a complete snapshot. Drop obsolete queued states.
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(message)

    def choose(self) -> str | None:
        if self.settings.selected_source:
            return self.settings.selected_source if self.settings.selected_source in self.sources else None
        if not self.settings.auto_detection:
            return self.active if self.active in self.sources else None
        browser = [key for key, s in self.sources.items() if s.event.kind == "browser"]
        pool = browser or list(self.sources)
        playing = [key for key in pool if self.sources[key].event.playing]
        if self.active in (playing or pool):
            return self.active
        return (playing or pool or [None])[0]

    def refresh(self, event="playback_updated") -> None:
        previous = self.active
        self.active = self.choose()
        source = self.sources.get(self.active)
        track = source.event.track if source else None
        if source and self.settings.compare_sources:
            track, _, _ = corroborate(source, self.sources.values())
        key = f"{self.active}:{track.identity()}:{round(track.duration / 2)}" if track else ""
        if key != self.track_key:
            self.track_key = key
            self.generation += 1
            if self.lookup:
                self.lookup.cancel()
            self.lyrics = Lyrics()
            self.lyrics_revision += 1
            self.status = "Searching lyrics" if source and source.event.track.title else "Unknown Track"
            if source and source.event.track.title:
                self.lookup = asyncio.create_task(self.load_lyrics(track, self.generation))
            event = "track_changed"
        elif previous != self.active:
            event = "source_changed"
        self.broadcast(event)

    async def load_lyrics(self, track, generation: int) -> None:
        try:
            lyrics = await self.provider.find(track)
            if generation != self.generation:
                return
            self.set_lyrics(lyrics)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("Lyrics lookup failed: %s", type(exc).__name__)
            if generation == self.generation:
                self.status = "Lyrics service unavailable — retry with manual search"
                self.broadcast("lyrics_unavailable")

    def set_lyrics(self, lyrics: Lyrics) -> None:
        self.lyrics = lyrics
        self.lyrics_revision += 1
        self.status = {
            "synced": "Synchronized lyrics",
            "plain": "Plain lyrics — no timestamps",
            "unavailable": "No confident match — search or import LRC",
            "instrumental": "Instrumental",
        }[lyrics.mode]
        self.broadcast("lyrics_unavailable" if lyrics.mode == "unavailable" else "lyrics_loaded")

    def manual_lyrics(self, lyrics: Lyrics) -> None:
        self.generation += 1
        if self.lookup:
            self.lookup.cancel()
        self.set_lyrics(lyrics)

    def ingest(self, event: BrowserEvent) -> None:
        if event.type == "removed":
            self.sources.pop(event.source_id, None)
            self.refresh("source_changed")
            return
        old = self.sources.get(event.source_id)
        if old and event.sent_at and event.sent_at < old.event.sent_at:
            return
        if not old and len(self.sources) >= 64:
            return
        source = Source(event)
        # Extension timestamps are from this machine's epoch clock. Limit transport correction.
        delay = max(0, min(0.3, time.time() - event.sent_at)) if event.sent_at else 0
        position = event.position + (delay * event.rate if event.playing else 0)
        source.clock.update(position, event.playing, event.rate, event.track.duration)
        self.sources[event.source_id] = source
        event_name = {
            "play": "playback_resumed",
            "pause": "playback_paused",
            "seeked": "playback_seeked",
        }.get(event.type, "playback_updated")
        self.refresh(event_name)

    def update_settings(self, settings: Settings) -> None:
        lookup_changed = any(
            getattr(self.settings, key) != getattr(settings, key)
            for key in (
                "compare_sources",
                "compare_catalogs",
                "duration_filter",
                "duration_tolerance_seconds",
            )
        )
        self.store.save_settings(settings)
        self.settings = settings
        if lookup_changed:
            self.track_key = ""
        self.refresh("settings_changed")

    def source_list(self) -> list[dict]:
        return [
            {
                "id": key,
                "name": s.event.source_name,
                "track": s.event.track.model_dump(),
                "playing": s.event.playing,
                "kind": s.event.kind,
                "active": key == self.active,
            }
            for key, s in self.sources.items()
        ]

    async def sweep(self) -> None:
        while True:
            await asyncio.sleep(3)
            expired = [key for key, s in self.sources.items() if time.monotonic() - s.seen > 12]
            for key in expired:
                del self.sources[key]
            if expired:
                self.refresh("source_changed")

    async def close(self) -> None:
        if self.lookup:
            self.lookup.cancel()
            await asyncio.gather(self.lookup, return_exceptions=True)
        await self.provider.close()
