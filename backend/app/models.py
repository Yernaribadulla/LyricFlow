from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Word(Model):
    time: float
    text: str


class Line(Model):
    time: float
    end: float | None = None
    text: str
    words: list[Word] = Field(default_factory=list)


class Lyrics(Model):
    mode: Literal["synced", "plain", "instrumental", "unavailable"] = "unavailable"
    lines: list[Line] = Field(default_factory=list)
    plain: str = ""
    metadata: dict[str, str] = Field(default_factory=dict)
    provider: str = ""
    record_id: int | None = None


class Track(Model):
    title: str = Field(default="", max_length=500)
    artist: str = Field(default="", max_length=500)
    album: str = Field(default="", max_length=500)
    duration: float = Field(default=0, ge=0, le=604800)
    media_id: str = Field(default="", max_length=1000)

    def identity(self) -> str:
        return "|".join((self.media_id, self.title.casefold(), self.artist.casefold()))


class BrowserEvent(Model):
    type: Literal[
        "checkpoint", "play", "pause", "seeked", "ended", "track_changed", "ratechange", "waiting", "removed"
    ] = "checkpoint"
    source_id: str = Field(min_length=1, max_length=250)
    source_name: str = Field(default="Browser", max_length=250)
    kind: Literal["browser", "windows"] = "browser"
    track: Track = Field(default_factory=Track)
    position: float = Field(default=0, ge=0, le=604800)
    playing: bool = False
    rate: float = Field(default=1, ge=0.05, le=16)
    sent_at: float = 0
    sequence: int = Field(default=0, ge=0)


class Settings(Model):
    language: Literal["ru", "en"] = "ru"
    mode: Literal["cinematic", "minimal", "karaoke", "compact"] = "cinematic"
    auto_karaoke: bool = False
    backing_vocals: Literal["subtle", "normal", "hide"] = "subtle"
    show_lyrics_status: bool = True
    show_intro: bool = True
    show_music_gaps: bool = True
    compare_sources: bool = True
    compare_catalogs: bool = True
    duration_filter: bool = True
    duration_tolerance_seconds: float = Field(default=5, ge=1, le=30)
    font_family: str = Field(default="Segoe UI", min_length=1, max_length=100, pattern=r"^[\w ,\-]+$")
    font_size: int = Field(default=54, ge=12, le=160)
    font_weight: int = Field(default=700, ge=100, le=900)
    color: str = Field(default="#ffffff", pattern=r"^#[0-9a-fA-F]{6}$")
    inactive_color: str = Field(default="#aaa9c2", pattern=r"^#[0-9a-fA-F]{6}$")
    outline: float = Field(default=0, ge=0, le=5)
    shadow: float = Field(default=18, ge=0, le=60)
    glow: float = Field(default=8, ge=0, le=60)
    line_spacing: float = Field(default=1.5, ge=1, le=3)
    max_width: int = Field(default=1400, ge=200, le=3840)
    alignment: Literal["left", "center", "right"] = "center"
    animation_ms: int = Field(default=420, ge=0, le=2000)
    intensity: float = Field(default=1, ge=0, le=2)
    offset_ms: int = Field(default=0, ge=-30000, le=30000)
    latency_ms: int = Field(default=0, ge=-3000, le=3000)
    auto_detection: bool = True
    auto_hide: bool = True
    hide_on_pause: bool = False
    selected_source: str | None = Field(default=None, max_length=250)
    width: int = Field(default=1920, ge=320, le=7680)
    height: int = Field(default=1080, ge=180, le=4320)
    position_x: int = Field(default=50, ge=0, le=100)
    position_y: int = Field(default=72, ge=0, le=100)
    start_with_windows: bool = False
    minimize_to_tray: bool = True
    launch_overlay: bool = False
    lan_binding: bool = False
    fx_enabled: bool = False
    fx_pulse: bool = True
    fx_glow: bool = True
    fx_waves: bool = True
    fx_particles: bool = True
    fx_halo: bool = False
    fx_spark_rays: bool = False
    fx_intensity: float = Field(default=0.7, ge=0, le=1.5)
    fx_sensitivity: float = Field(default=1, ge=0.5, le=3)
    fx_color: str = Field(default="#b4a0ff", pattern=r"^#[0-9a-fA-F]{6}$")


class AudioFrame(Model):
    type: Literal["audio"] = "audio"
    available: bool = False
    status: Literal[
        "disabled", "waiting", "waiting_tab", "starting", "capturing", "unavailable", "error", "stalled"
    ] = "disabled"
    device: str = ""
    level: float = Field(default=0, ge=0, le=1)
    bass: float = Field(default=0, ge=0, le=1)
    beat: int = Field(default=0, ge=0)


class BrowserAudioEvent(Model):
    type: Literal["audio_sample"] = "audio_sample"
    source_id: str = Field(min_length=1, max_length=250)
    level: float = Field(default=0, ge=0, le=1)
    bass: float = Field(default=0, ge=0, le=1)
    available: bool = True


class Snapshot(Model):
    track: Track | None = None
    track_identity: str = ""
    source_id: str | None = None
    position: float = 0
    playing: bool = False
    rate: float = 1
    lyrics: Lyrics = Field(default_factory=Lyrics)
    lyrics_revision: int = 0
    settings: Settings
    status: str = "Waiting for music"
    source_agreement: int = 0
    source_note: str = ""


EventType = Literal[
    "state",
    "track_changed",
    "playback_updated",
    "lyrics_loaded",
    "lyrics_unavailable",
    "playback_paused",
    "playback_resumed",
    "playback_seeked",
    "settings_changed",
    "source_changed",
]


class StateEvent(Model):
    type: EventType
    revision: int
    server_time: float
    state: Snapshot
