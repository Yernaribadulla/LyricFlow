"""Corroborate track metadata, never average unrelated playback clocks."""

from .lyrics import query_track, similarity


def corroborate(active, sources):
    track = active.event.track
    query = query_track(track)
    matches, artists, disagreements = [], set(), 0
    for source in sources:
        if source is active or source.event.source_id == active.event.source_id:
            continue
        other = query_track(source.event.track)
        if not query.title or similarity(query.title, other.title) < 0.95:
            continue
        if query.artist and other.artist and similarity(query.artist, other.artist) < 0.9:
            disagreements += 1
            continue
        # Matching names alone are insufficient for borrowing metadata.
        if not track.duration or not other.duration or abs(track.duration - other.duration) > 2:
            disagreements += 1
            continue
        if source.event.playing != active.event.playing or abs(active.clock.now() - source.clock.now()) > 2:
            disagreements += 1
            continue
        matches.append(source)
        if other.artist:
            artists.add(other.artist)
    if not query.artist and len(artists) == 1:
        track = track.model_copy(update={"artist": next(iter(artists))})
    note = (
        f"Метаданные и позиция совпадают: {len(matches) + 1} источника"
        if matches
        else "Один подтверждённый источник"
    )
    if disagreements:
        note += f"; несовпадающих с похожим названием: {disagreements}"
    return track, len(matches), note
