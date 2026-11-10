import asyncio
import json
import tempfile
from pathlib import Path

from backend.app.models import Track
from backend.app.providers import LRCLib
from backend.app.storage import Storage


async def main():
    report = {"scope": "Real LRCLIB request, no mocks; no copyrighted text in report"}
    with tempfile.TemporaryDirectory(prefix="lyricflow-provider-") as temporary:
        store = Storage(Path(temporary))
        provider = LRCLib(store)
        try:
            track = Track(title="On & On", artist="Cartoon", duration=207)
            candidates = await provider.search(track)
            lyrics = await provider.find(track)
            report.update(
                candidates=len(candidates),
                mode=lyrics.mode,
                lines=len(lyrics.lines),
                record_id=lyrics.record_id,
            )
        except Exception as exc:
            report["error"] = type(exc).__name__ + ": " + str(exc)
        finally:
            await provider.close()
            store.close()
    output = Path(__file__).resolve().parents[1] / "test-results" / "lrclib-live.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
