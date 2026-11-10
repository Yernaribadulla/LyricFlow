from backend.app.audio import AudioService, BeatAnalyzer
from backend.app.engine import Engine
from backend.app.models import BrowserAudioEvent, BrowserEvent, Settings
from backend.app.storage import Storage
from tests.conftest import FakeProvider, browser_event


def test_silence_and_steady_tone_do_not_generate_repeated_beats():
    analyzer = BeatAnalyzer()
    for i in range(30):
        assert analyzer.process(0, 0, i * 0.05) == 0
    for i in range(30, 130):
        beat = analyzer.process(0.5, 0.7, i * 0.05)
    assert beat == 1


def test_detects_bass_onsets_without_double_triggers():
    analyzer = BeatAnalyzer()
    for i in range(100):
        value = 0.7 if i % 10 < 3 else 0
        beat = analyzer.process(value, value, i * 0.05)
    assert beat == 10


def test_old_settings_keep_effects_off_until_enabled():
    settings = Settings.model_validate({"font_size": 54})
    assert not settings.fx_enabled and settings.fx_particles and settings.fx_waves


async def test_only_selected_music_tab_can_drive_effects(tmp_path):
    store = Storage(tmp_path)
    engine = Engine(store, FakeProvider(store))
    audio = AudioService()
    engine.ingest(BrowserEvent(**browser_event("music")))
    engine.ingest(BrowserEvent(**browser_event("game")))
    engine.update_settings(
        engine.settings.model_copy(update={"fx_enabled": True, "selected_source": "music"})
    )
    audio.ingest(BrowserAudioEvent(source_id="game", level=1, bass=1), engine)
    assert audio.select(engine).status == "waiting_tab"
    audio.ingest(BrowserAudioEvent(source_id="music", level=0.3, bass=0.4), engine)
    assert audio.select(engine).level == 0.3
    audio.ingest(BrowserAudioEvent(source_id="unknown", level=1, bass=1), engine)
    assert "unknown" not in audio.sources
    engine.ingest(BrowserEvent(**browser_event("music", playing=False)))
    assert audio.select(engine).status == "waiting"
    await engine.close()
    store.close()
