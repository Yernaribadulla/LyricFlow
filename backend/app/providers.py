import asyncio
import json
import os
import random
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Protocol

import httpx

from .lyrics import duration_matches, normalize, parse_lrc, query_track, score
from .models import Lyrics, Track
from .storage import Storage
from .version import VERSION


class FingerprintProvider(Protocol):
    """Optional future provider; no recording or DRM circumvention in this app."""

    async def identify(self, pcm: bytes, sample_rate: int) -> Track | None: ...


def retry_delay(header: str | None, attempt: int) -> float:
    try:
        delay = float(header) if header else 2**attempt
    except ValueError:
        try:
            delay = (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds()
        except (ValueError, TypeError):
            delay = 2**attempt
    return max(0, delay) * (1 + random.random() * 0.2)


class LRCLib:
    def __init__(self, storage: Storage, client: httpx.AsyncClient | None = None):
        self.storage = storage
        self.client = client or httpx.AsyncClient(
            base_url="https://lrclib.net",
            timeout=12,
            headers={
                "User-Agent": os.getenv(
                    "LYRICFLOW_USER_AGENT",
                    f"LyricFlow/{VERSION} (https://github.com/Yernaribadulla/LyricFlow)",
                )
            },
        )
        self.lock = asyncio.Lock()
        self.next_request = 0.0

    async def search(self, track: Track) -> list[dict]:
        query = query_track(track)
        if not query.title:
            return []
        params = {"track_name": query.title}
        if query.artist:
            params["artist_name"] = query.artist
        records = await self._search(params)
        # Catalogues may list only the first credited artist. Keep full credits for ranking.
        raw_artist = (
            re.split(r"\s+[-вЂ“вЂ”]\s+", track.title, maxsplit=1)[0]
            if re.search(r"\s+[-вЂ“вЂ”]\s+", track.title)
            else track.artist
        )
        first_artist = normalize(re.split(r",|\s+&\s+", raw_artist, maxsplit=1)[0])
        if not records and first_artist and first_artist != query.artist:
            records = await self._search({"track_name": query.title, "artist_name": first_artist})
        return records

    async def _search(self, params: dict[str, str]) -> list[dict]:
        key = json.dumps(params, sort_keys=True)
        async with self.lock:
            cached = self.storage.get(key)
            if cached is not None:
                return cached
            for attempt in range(3):
                await asyncio.sleep(max(0, self.next_request - time.monotonic()))
                try:
                    response = await self.client.get("/api/search", params=params)
                    self.next_request = time.monotonic() + 0.5
                    if response.status_code == 429 or response.status_code >= 500:
                        self.next_request = time.monotonic() + retry_delay(
                            response.headers.get("Retry-After"), attempt
                        )
                        response.raise_for_status()
                    response.raise_for_status()
                    records = response.json()
                    if not isinstance(records, list):
                        raise ValueError("Invalid LRCLIB response")
                    records = records[:100]
                    self.storage.put(key, records, 3600 * 24 * 7 if records else 300)
                    return records
                except (httpx.TransportError, httpx.HTTPStatusError):
                    if attempt == 2:
                        raise
                    self.next_request = max(self.next_request, time.monotonic() + 2**attempt)
            return []

    async def find(self, track: Track) -> Lyrics:
        records = await self.search(track)
        settings = self.storage.settings()
        if settings.duration_filter:
            records = [r for r in records if duration_matches(track, r, settings.duration_tolerance_seconds)]
        tolerance = settings.duration_tolerance_seconds if settings.duration_filter else None
        ranked = sorted(
            ((score(track, r, tolerance), r) for r in records), key=lambda pair: pair[0], reverse=True
        )
        if not ranked or ranked[0][0] < 0.84:
            return Lyrics()
        # Do not guess between different artist/title identities with close scores.
        if len(ranked) > 1 and ranked[0][0] - ranked[1][0] < 0.025:
            a, b = ranked[0][1], ranked[1][1]
            if (normalize(a.get("trackName", "")), normalize(a.get("artistName", ""))) != (
                normalize(b.get("trackName", "")),
                normalize(b.get("artistName", "")),
            ):
                return Lyrics()
        best = ranked[0][1]
        identity = (normalize(best.get("trackName", "")), normalize(best.get("artistName", "")))
        for confidence, record in ranked:
            if ranked[0][0] - confidence > 0.025:
                break
            if (
                record.get("syncedLyrics")
                and (normalize(record.get("trackName", "")), normalize(record.get("artistName", "")))
                == identity
            ):
                best = record
                break
        result = self.decode(best)
        result.metadata.update(
            {"candidates_compared": str(len(ranked)), "match_score": f"{ranked[0][0]:.3f}"}
        )
        if track.duration and best.get("duration"):
            result.metadata["duration_delta"] = f"{abs(track.duration - float(best['duration'])):.1f}"
        return result

    @staticmethod
    def decode(record: dict) -> Lyrics:
        if record.get("instrumental"):
            result = Lyrics(mode="instrumental")
        elif record.get("syncedLyrics"):
            result = parse_lrc(record["syncedLyrics"])
        elif record.get("plainLyrics"):
            result = Lyrics(mode="plain", plain=record["plainLyrics"])
        else:
            result = Lyrics()
        result.provider, result.record_id = record.get("_provider", "LRCLIB"), record.get("id")
        return result

    async def close(self) -> None:
        await self.client.aclose()
