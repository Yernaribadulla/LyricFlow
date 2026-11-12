"""Optional WinRT fallback. Browser sources always take precedence in auto mode."""

import asyncio
import logging
import sys
import time
from datetime import datetime, timezone

from .models import BrowserEvent, Track

log = logging.getLogger(__name__)


async def monitor(engine) -> None:
    if sys.platform != "win32":
        engine.windows_status = "Windows only"
        return
    try:
        from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager as Manager
        from winrt.windows.media.control import (
            GlobalSystemMediaTransportControlsSessionPlaybackStatus as Status,
        )

        manager = await Manager.request_async()
        engine.windows_status = "Available"
    except Exception as exc:
        engine.windows_status = f"Unavailable: {type(exc).__name__}"
        log.info("WinRT fallback unavailable: %s", type(exc).__name__)
        return
    while True:
        try:
            for index, session in enumerate(manager.get_sessions()):
                properties = await session.try_get_media_properties_async()
                info = session.get_playback_info()
                timeline = session.get_timeline_properties()
                playing = info.playback_status == Status.PLAYING
                rate = info.playback_rate or 1.0
                position = timeline.position.total_seconds()
                if playing and timeline.last_updated_time:
                    elapsed = (datetime.now(timezone.utc) - timeline.last_updated_time).total_seconds()
                    position += max(0, elapsed) * rate
                duration = max(0, timeline.end_time.total_seconds())
                if duration:
                    position = min(position, duration)
                engine.ingest(
                    BrowserEvent(
                        source_id=f"windows:{session.source_app_user_model_id}:{index}",
                        source_name=session.source_app_user_model_id,
                        kind="windows",
                        playing=playing,
                        position=max(0, position),
                        rate=max(0.05, min(16, rate)),
                        sent_at=time.time(),
                        track=Track(
                            title=properties.title or "",
                            artist=properties.artist or "",
                            album=properties.album_title or "",
                            duration=duration,
                        ),
                    )
                )
            engine.windows_status = "Available"
        except Exception as exc:
            engine.windows_status = f"Session read failed: {type(exc).__name__}"
        await asyncio.sleep(2)
