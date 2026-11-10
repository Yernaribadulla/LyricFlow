import pytest
from pydantic import ValidationError

from backend.app.lyrics import normalize, parse_lrc, query_track, score
from backend.app.models import Settings, Track
from backend.app.synchronization import active_line


@pytest.mark.parametrize(
    "stamp,value",
    [("00:01", 1), ("00:01.1", 1.1), ("01:02.12", 62.12), ("00:01.123", 1.123), ("00:01:123", 1.123)],
)
def test_precision(stamp, value):
    assert parse_lrc(f"[{stamp}]Свет ✨").lines[0].time == value


def test_sort_repeat_metadata_offset_and_empty():
    result = parse_lrc("[ar:Artist]\n[00:04.00]last\n[00:01.00][00:02.00]repeat\n[00:03.00]\n[offset:250]")
    assert [line.time for line in result.lines] == [0.75, 1.75, 2.75, 3.75]
    assert result.lines[2].text == ""
    assert result.metadata["ar"] == "Artist"


def test_word_level_and_translations():
    result = parse_lrc("[00:01.00]<00:01.00>Hello <00:01.50>world\n[00:02.00]Bonjour\n[00:02.00]Привет")
    assert result.lines[0].words[1].time == 1.5
    assert result.lines[1].text == "Bonjour\nПривет"


def test_repeated_enhanced_lrc_moves_words():
    result = parse_lrc("[00:01][00:05]<00:01>Hi <00:02>there")
    assert result.lines[1].words[1].time == 6


@pytest.mark.parametrize("text", ["[broken]not a timestamp", "Hello\nмир", "[00:99.0]bad", ""])
def test_no_fake_timestamps(text):
    result = parse_lrc(text)
    assert result.mode == "plain" and not result.lines


def test_bad_offset_ignored():
    assert parse_lrc("[offset:no]\n[00:01]line").lines[0].time == 1


@pytest.mark.parametrize(
    "position,offset,expected", [(0, 0, -1), (1, 0, 0), (1.9, 100, 1), (4, 0, 2), (2, -100, 0)]
)
def test_binary_search(position, offset, expected):
    assert active_line([1, 2, 3], position, offset) == expected


def test_title_normalization():
    assert normalize("Песня (Official Video) [4K]") == "песня"
    track = query_track(Track(title="Artist — Song (Lyrics)", artist="Channel"))
    assert (track.artist, track.title) == ("artist", "song")
    assert "remix" in normalize("Song (Remix)")
    assert normalize("Song feat. Guest") == "song"


def test_youtube_label_suffix_and_multiple_artists():
    track = query_track(
        Track(title="Cartoon, Jéja - On & On (feat. Daniel Levi) | Electronic Pop | NCS - Music")
    )
    assert track.title == "on on"
    assert track.artist == "cartoon jéja"
    assert score(track, {"trackName": "On & On", "artistName": "Cartoon", "duration": 208}) > 0.84


def record(**kwargs):
    return dict(trackName="Song", artistName="Artist", duration=180, **kwargs)


def test_matching_rejects_versions_duration_wrong_artist_and_unknown():
    assert score(Track(title="Song", artist="Artist", duration=180), record()) == pytest.approx(1)
    assert score(Track(title="Song remix", artist="Artist", duration=180), record()) == 0
    assert score(Track(title="Song", artist="Artist", duration=240), record()) == 0
    assert score(Track(title="Song", artist="Stranger", duration=180), record()) == 0
    assert score(Track(title="Song", duration=180), record()) == 0


@pytest.mark.parametrize(
    "patch",
    [
        {"font_size": 0},
        {"offset_ms": 99999},
        {"color": "red; background:url(x)"},
        {"mode": "fake"},
        {"width": 0},
        {"intensity": float("nan")},
        {"font_family": "x;url()"},
    ],
)
def test_invalid_settings(patch):
    with pytest.raises(ValidationError):
        Settings(**patch)


def test_clock_pause_rate_and_seek(monkeypatch):
    from backend.app import synchronization

    now = [100.0]
    monkeypatch.setattr(synchronization, "monotonic", lambda: now[0])
    clock = synchronization.PlaybackClock()
    clock.update(10, True, 2, 60)
    now[0] += 2
    assert clock.now() == 14
    clock.update(14, False, 2, 60)
    now[0] += 5
    assert clock.now() == 14
    clock.update(1, True, 1, 60)
    now[0] += 0.1
    assert clock.now() == pytest.approx(1.1)
