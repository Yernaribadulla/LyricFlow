"""Bounded secondary text lookup. API agreement is not independent timing verification."""

import asyncio
import hashlib
import re
from difflib import SequenceMatcher
from urllib.parse import quote

import httpx

from .lyrics import query_track
from .models import Lyrics, Track
from .providers import LRCLib


class LyricsCatalogs(LRCLib):
    def __init__(self, storage, client=None, secondary_client=None):
        super().__init__(storage, client)
        self.secondary = secondary_client or httpx.AsyncClient(base_url="https://api.lyrics.ovh", timeout=5)

    async def secondary_text(self, track: Track) -> tuple[str, str]:
        query = query_track(track)
        if not query.artist or not query.title:
            return "", "Недостаточно метаданных для второго каталога"
        key = "ovh:v1:" + query.artist + "\n" + query.title
        cached = self.storage.get(key)
        if cached is not None:
            return cached, "lyrics.ovh"
        try:
            response = await self.secondary.get(
                "/v1/" + quote(query.artist, safe="") + "/" + quote(query.title, safe="")
            )
            if response.status_code == 404:
                self.storage.put(key, "", 300)
                return "", "Во втором каталоге текст не найден"
            response.raise_for_status()
            value = response.json().get("lyrics", "")
            if not isinstance(value, str) or len(value) > 500000:
                raise ValueError("Invalid secondary lyrics")
            value = value.strip()
            self.storage.put(key, value, 86400 if value else 300)
            return value, "lyrics.ovh"
        except (httpx.HTTPError, ValueError, AttributeError):
            return "", "Второй каталог временно недоступен"

    async def find(self, track: Track) -> Lyrics:
        if not self.storage.settings().compare_catalogs:
            return await super().find(track)
        primary, secondary = await asyncio.gather(
            super().find(track), self.secondary_text(track), return_exceptions=True
        )
        if isinstance(secondary, BaseException):
            secondary = ("", "Второй каталог временно недоступен")
        text, note = secondary
        if isinstance(primary, BaseException):
            if not text:
                raise primary
            primary = Lyrics()
        if primary.mode == "unavailable" and text:
            return Lyrics(
                mode="plain",
                plain=text,
                provider="lyrics.ovh",
                metadata={"catalog_check": "Резервный текст без таймкодов; длительность не подтверждена"},
            )
        if text and primary.mode in ("synced", "plain"):
            own = primary.plain or "\n".join(line.text for line in primary.lines)
            # Bound comparison work even for malformed very large responses.
            a = re.findall(r"\w+", own.casefold())[:5000]
            b = re.findall(r"\w+", text.casefold())[:5000]
            agreement = SequenceMatcher(None, a, b).ratio()
            primary.metadata["catalog_check"] = (
                "Тексты LRCLIB и lyrics.ovh совпадают; источники могут пересекаться"
                if agreement >= 0.85
                else "Каталоги возвращают разные тексты — проверьте версию песни"
            )
            primary.metadata["text_agreement"] = f"{agreement:.2f}"
        else:
            primary.metadata["catalog_check"] = note
        return primary

    async def search_all(self, track: Track) -> list[dict]:
        if not self.storage.settings().compare_catalogs:
            return await super().search(track)
        records, secondary = await asyncio.gather(
            super().search(track), self.secondary_text(track), return_exceptions=True
        )
        text = secondary[0] if not isinstance(secondary, BaseException) else ""
        if isinstance(records, BaseException):
            if not text:
                raise records
            records = []
        if text:
            query = query_track(track)
            identifier = (
                -int.from_bytes(hashlib.sha256(f"{query.artist}|{query.title}".encode()).digest()[:6], "big")
                or -1
            )
            records = [
                *records,
                {
                    "id": identifier,
                    "trackName": query.title,
                    "artistName": query.artist,
                    "duration": None,
                    "plainLyrics": text,
                    "_provider": "lyrics.ovh",
                },
            ]
        return records

    async def close(self):
        await super().close()
        await self.secondary.aclose()
