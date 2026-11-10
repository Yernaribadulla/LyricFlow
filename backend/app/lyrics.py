"""LRC parsing, Unicode title normalization and conservative candidate matching."""

import math
import re
import unicodedata
from difflib import SequenceMatcher

from .models import Line, Lyrics, Track, Word

STAMP = r"(\d{1,3}):([0-5]\d)(?:[.:](\d{1,3}))?"
LINE_TAG = re.compile(r"\[" + STAMP + r"\]")
WORD_TAG = re.compile(r"<" + STAMP + r">")
META = re.compile(r"^\[([a-zA-Z]+):(.*?)\]$")
NOISE = re.compile(
    r"\b(?:official\s*(?:music\s*)?(?:video|audio|visuali[sz]er)?|lyrics?\s*(?:video)?|hd|4k|1080p|720p)\b",
    re.I,
)
VERSIONS = re.compile(r"\b(live|remix|sped\s*up|slowed|acoustic|instrumental|cover|nightcore)\b", re.I)


def seconds(groups: tuple[str, ...]) -> float:
    minutes, sec, frac = groups
    return int(minutes) * 60 + int(sec) + int((frac or "0").ljust(3, "0")) / 1000


def parse_lrc(text: str) -> Lyrics:
    metadata: dict[str, str] = {}
    lines: list[Line] = []
    for raw in text.lstrip("\ufeff").splitlines():
        raw = raw.strip()
        meta = META.fullmatch(raw)
        if meta and not meta.group(1).isdigit():
            metadata[meta.group(1).lower()] = meta.group(2)
            continue
        stamps = list(LINE_TAG.finditer(raw))
        if not stamps or stamps[0].start() != 0:
            continue
        end = 0
        prefix = []
        for stamp in stamps:
            if stamp.start() != end:
                break
            prefix.append(stamp)
            end = stamp.end()
        content = raw[end:]
        tags = list(WORD_TAG.finditer(content))
        words = []
        for i, tag in enumerate(tags):
            word = content[tag.end() : tags[i + 1].start() if i + 1 < len(tags) else len(content)]
            if word:
                words.append(Word(time=seconds(tag.groups()), text=word))
        # A malformed decreasing word timeline remains a normal line.
        if any(a.time > b.time for a, b in zip(words, words[1:])):
            words = []
        clean = WORD_TAG.sub("", content).strip()
        base = seconds(prefix[0].groups())
        # Enhanced LRC may terminate a line with an empty final word timestamp.
        finish = seconds(tags[-1].groups()) if tags and not content[tags[-1].end() :].strip() else None
        for stamp in prefix:
            start = seconds(stamp.groups())
            shifted = [Word(time=w.time + start - base, text=w.text) for w in words]
            end_time = finish + start - base if finish is not None and finish >= base else None
            lines.append(Line(time=start, end=end_time, text=clean, words=shifted))
    try:
        # LRC positive offset advances display, so subtract from timestamps.
        offset = max(-3600000, min(3600000, int(metadata.get("offset", "0")))) / 1000
    except ValueError:
        offset = 0
    for line in lines:
        line.time -= offset
        if line.end is not None:
            line.end -= offset
        for word in line.words:
            word.time -= offset
    lines.sort(key=lambda line: line.time)
    # Simultaneous translations are displayed together, not silently discarded.
    merged: list[Line] = []
    for line in lines:
        if merged and merged[-1].time == line.time:
            merged[-1].text += "\n" + line.text
            merged[-1].words = []
            merged[-1].end = (
                max(merged[-1].end, line.end) if merged[-1].end is not None and line.end is not None else None
            )
        else:
            merged.append(line)
    return Lyrics(
        mode="synced" if merged else "plain", lines=merged, plain="" if merged else text, metadata=metadata
    )


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = NOISE.sub(" ", text)
    text = re.sub(r"\b(?:feat\.?|ft\.?)\s+[^\])]+", " ", text)
    text = re.sub(r"[^\w\s]", " ", text, flags=re.UNICODE)
    return " ".join(text.split())


def query_track(track: Track) -> Track:
    title, artist = re.split(r"\s+\|\s+", track.title, maxsplit=1)[0], track.artist
    parts = re.split(r"\s+[-–—]\s+", title, maxsplit=1)
    if len(parts) == 2:
        artist, title = parts
    artist = re.sub(r"\s*[-–]\s*Topic$|VEVO$", "", artist, flags=re.I).strip()
    return track.model_copy(update={"title": normalize(title), "artist": normalize(artist)})


def similarity(a: str, b: str) -> float:
    return SequenceMatcher(None, normalize(a), normalize(b)).ratio() if a and b else 0


def score(track: Track, record: dict, duration_tolerance: float | None = None) -> float:
    query = query_track(track)
    title = record.get("trackName", "")
    artist = record.get("artistName", "")
    title_score = similarity(query.title, title)
    artist_score = similarity(query.artist, artist)
    if title_score < 0.72 or (query.artist and artist_score < 0.55):
        return 0

    def versions(s: str) -> set[str]:
        return {re.sub(r"\s+", "", v.casefold()) for v in VERSIONS.findall(s)}

    if versions(query.title) != versions(title):
        return 0
    try:
        duration = float(record.get("duration") or 0)
    except (ValueError, TypeError):
        return 0
    if not math.isfinite(duration) or duration < 0:
        return 0
    if track.duration and duration:
        delta = abs(track.duration - duration)
        tolerance = duration_tolerance if duration_tolerance is not None else max(8, track.duration * 0.04)
        if delta > tolerance:
            return 0
        duration_score = max(0, 1 - delta / tolerance)
    else:
        duration_score = 0.5
    if not query.artist:
        # Title-only detection cannot establish identity; leave choice to user.
        return 0
    return 0.6 * title_score + 0.3 * artist_score + 0.1 * duration_score


def duration_matches(track: Track, record: dict, tolerance: float) -> bool:
    if not track.duration:
        return True
    try:
        value = float(record.get("duration") or 0)
    except (TypeError, ValueError):
        return False
    return math.isfinite(value) and value > 0 and abs(value - track.duration) <= tolerance
