import asyncio
import sys
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from backend.app import windows_media


@pytest.mark.parametrize(
    "playing,rate,duration,expected",
    [
        (True, 1, 300, [120, 122]),
        (True, 2, 300, [240, 244]),
        (True, 1, 121, [120, 121]),
        (False, 1, 300, [0, 0]),
    ],
)
async def test_old_windows_timestamp_continues_past_one_minute(
    monkeypatch, playing, rate, duration, expected
):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    samples = []

    class Session:
        source_app_user_model_id = "Fixture"

        async def try_get_media_properties_async(self):
            return SimpleNamespace(title="Fixture", artist="Test", album_title="")

        def get_playback_info(self):
            return SimpleNamespace(playback_status=1 if playing else 0, playback_rate=rate)

        def get_timeline_properties(self):
            return SimpleNamespace(
                position=timedelta(0),
                end_time=timedelta(seconds=duration),
                last_updated_time=base - timedelta(seconds=120),
            )

    class Manager:
        @staticmethod
        async def request_async():
            return SimpleNamespace(get_sessions=lambda: [Session()])

    async def sleep(_):
        if len(samples) == 2:
            raise asyncio.CancelledError()

    monkeypatch.setattr(windows_media, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(
        windows_media, "datetime", SimpleNamespace(now=lambda _: base + timedelta(seconds=2 * len(samples)))
    )
    monkeypatch.setattr(windows_media, "asyncio", SimpleNamespace(sleep=sleep))
    monkeypatch.setitem(
        sys.modules,
        "winrt.windows.media.control",
        SimpleNamespace(
            GlobalSystemMediaTransportControlsSessionManager=Manager,
            GlobalSystemMediaTransportControlsSessionPlaybackStatus=SimpleNamespace(PLAYING=1),
        ),
    )
    engine = SimpleNamespace(ingest=lambda event: samples.append(event.position))
    with pytest.raises(asyncio.CancelledError):
        await windows_media.monitor(engine)
    assert samples == expected
