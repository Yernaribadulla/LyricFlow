import asyncio
import hmac
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from queue import Full
from time import monotonic
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .audio import AudioService
from .catalogs import LyricsCatalogs
from .engine import Engine
from .lyrics import duration_matches, parse_lrc, score
from .models import BrowserAudioEvent, BrowserEvent, Model, Settings, Track
from .providers import LRCLib
from .storage import Storage, data_directory
from .version import VERSION
from .windows_media import monitor


class SearchRequest(Model):
    title: str = Field(min_length=1, max_length=500)
    artist: str = Field(default="", max_length=500)
    duration: float = Field(default=0, ge=0, le=604800)


class ImportRequest(Model):
    text: str = Field(min_length=1, max_length=500000)


class Selection(Model):
    source_id: str | None = Field(default=None, max_length=250)


class Offset(Model):
    offset_ms: int = Field(ge=-30000, le=30000)


class Language(Model):
    language: Literal["ru", "en"]


class ApplyLyrics(Model):
    record_id: int
    track_identity: str


def create_app(
    directory: Path | None = None, provider_factory=LyricsCatalogs, windows: bool = True
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        store = Storage(directory or data_directory())
        engine = Engine(store, provider_factory(store))
        app.state.engine = engine
        app.state.candidates = {}
        app.state.audio = AudioService()
        tasks = [asyncio.create_task(engine.sweep()), asyncio.create_task(app.state.audio.run(engine))]
        if windows:
            tasks.append(asyncio.create_task(monitor(engine)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await engine.close()
            store.close()

    app = FastAPI(title="LyricFlow", version=VERSION, lifespan=lifespan)
    # LAN requires explicit launcher setting. A token is still required for all data.
    allowed = ["127.0.0.1", "localhost", "testserver"]
    if os.getenv("LYRICFLOW_LAN") == "1":
        allowed = ["*"]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        try:
            size = int(request.headers.get("content-length", "0"))
        except ValueError:
            return JSONResponse({"detail": "Invalid content length"}, 400)
        if size > 600000:
            return JSONResponse({"detail": "Request too large"}, 413)
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self' ws: wss:; img-src 'self' data:; frame-ancestors 'self'; object-src 'none'"
        )
        return response

    def engine() -> Engine:
        return app.state.engine

    def authorize(authorization: str = Header(default="")) -> None:
        expected = "Bearer " + engine().store.token
        if not hmac.compare_digest(authorization.encode(), expected.encode()):
            raise HTTPException(401, "Local control token required")

    protected = [Depends(authorize)]

    @app.post("/api/desktop/personal", dependencies=protected)
    async def personal_overlay():
        if not engine().desktop_available:
            raise HTTPException(
                409, "Запустите настольную версию LyricFlow без --headless для личного оверлея"
            )
        try:
            engine().desktop_requests.put_nowait("personal")
        except Full:
            raise HTTPException(429, "Окно уже открывается") from None
        return {"ok": True}

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": VERSION, "desktop_available": engine().desktop_available}

    @app.get("/api/status", dependencies=protected)
    async def status():
        return {
            **engine().snapshot().model_dump(),
            "windows_media": engine().windows_status,
            "overlay_token": engine().store.overlay_token,
            "audio": app.state.audio.frame.model_dump(),
        }

    @app.get("/api/track", dependencies=protected)
    async def track():
        return engine().snapshot().track

    @app.get("/api/lyrics", dependencies=protected)
    async def lyrics():
        return engine().lyrics

    @app.get("/api/sources", dependencies=protected)
    async def sources():
        return engine().source_list()

    @app.get("/api/settings", dependencies=protected)
    async def settings():
        return engine().settings

    @app.post("/api/settings", dependencies=protected)
    async def save_settings(value: Settings):
        engine().update_settings(value)
        return value

    @app.post("/api/settings/language", dependencies=protected)
    async def set_language(value: Language):
        engine().update_settings(engine().settings.model_copy(update={"language": value.language}))
        return engine().settings

    @app.post("/api/settings/appearance/reset", dependencies=protected)
    async def reset_appearance():
        defaults = Settings()
        fields = {
            "mode",
            "font_family",
            "font_size",
            "font_weight",
            "color",
            "inactive_color",
            "outline",
            "shadow",
            "glow",
            "line_spacing",
            "max_width",
            "alignment",
            "backing_vocals",
            "animation_ms",
            "intensity",
        }
        fields.update(key for key in Settings.model_fields if key.startswith("fx_"))
        engine().update_settings(
            engine().settings.model_copy(update={key: getattr(defaults, key) for key in fields})
        )
        return engine().settings

    @app.post("/api/playback/offset", dependencies=protected)
    async def offset(value: Offset):
        engine().update_settings(engine().settings.model_copy(update={"offset_ms": value.offset_ms}))
        return engine().settings

    @app.post("/api/source/select", dependencies=protected)
    async def select(value: Selection):
        if value.source_id and value.source_id not in engine().sources:
            raise HTTPException(404, "Source is not connected")
        engine().update_settings(engine().settings.model_copy(update={"selected_source": value.source_id}))
        return engine().source_list()

    @app.post("/api/lyrics/import", dependencies=protected)
    async def import_lyrics(value: ImportRequest):
        result = parse_lrc(value.text)
        result.provider = "Local file"
        engine().manual_lyrics(result)
        return result

    @app.post("/api/lyrics/search", dependencies=protected)
    async def search(value: SearchRequest):
        track = Track(**value.model_dump())
        try:
            search_method = getattr(engine().provider, "search_all", engine().provider.search)
            records = await search_method(track)
            current_settings = engine().settings
            if current_settings.duration_filter:
                records = [
                    r
                    for r in records
                    if duration_matches(track, r, current_settings.duration_tolerance_seconds)
                ]
        except Exception:
            raise HTTPException(502, "Lyrics provider unavailable; try later") from None
        app.state.candidates = {r["id"]: r for r in records if "id" in r}
        return [
            {
                "id": r["id"],
                "title": r.get("trackName"),
                "artist": r.get("artistName"),
                "duration": r.get("duration"),
                "synced": bool(r.get("syncedLyrics")),
                "score": score(track, r),
                "provider": r.get("_provider", "LRCLIB"),
            }
            for r in sorted(app.state.candidates.values(), key=lambda r: score(track, r), reverse=True)
        ]

    @app.post("/api/lyrics/apply", dependencies=protected)
    async def apply_lyrics(value: ApplyLyrics):
        current = engine().snapshot().track
        if (current.identity() if current else "") != value.track_identity:
            raise HTTPException(409, "Track changed; search again")
        record = app.state.candidates.get(value.record_id)
        if record is None:
            raise HTTPException(404, "Search again to select this result")
        engine().manual_lyrics(LRCLib.decode(record))
        return engine().lyrics

    @app.post("/api/cache/clear", dependencies=protected)
    async def clear_cache():
        engine().store.clear_cache()
        return {"ok": True}

    @app.get("/api/logs", dependencies=protected)
    def logs():
        path = engine().store.directory / "lyricflow.log"
        if not path.exists():
            return {"text": "No log entries"}
        with path.open("rb") as file:
            file.seek(max(0, path.stat().st_size - 40000))
            return {"text": file.read().decode("utf-8", errors="replace")}

    async def socket_auth(ws: WebSocket, role: str) -> bool:
        await ws.accept()
        try:
            message = await asyncio.wait_for(ws.receive_json(), 5)
            if not isinstance(message, dict):
                await ws.close(4401)
                return False
            expected = engine().store.overlay_token if role in ("overlay", "audio") else engine().store.token
            token = message.get("token", "")
            if (
                message.get("type") != "auth"
                or not isinstance(token, str)
                or not hmac.compare_digest(token.encode(), expected.encode())
            ):
                await ws.close(4401)
                return False
            return True
        except (TimeoutError, ValueError, WebSocketDisconnect):
            await ws.close(4401)
            return False

    @app.websocket("/ws/{role}")
    async def websocket(ws: WebSocket, role: Literal["overlay", "control", "browser", "audio"]):
        if not await socket_auth(ws, role):
            return
        if role == "browser":
            await ws.send_json({"type": "ready", "language": engine().settings.language})
            try:
                while True:
                    data = await asyncio.wait_for(ws.receive_json(), 35)
                    if not isinstance(data, dict):
                        await ws.send_json({"type": "error", "message": "Expected an event object"})
                        continue
                    if data.get("type") == "ping":
                        await ws.send_json(
                            {"type": "pong", "sent": data.get("sent"), "language": engine().settings.language}
                        )
                        continue
                    if data.get("type") == "source_check":
                        source_id = data.get("source_id")
                        source = engine().sources.get(source_id) if isinstance(source_id, str) else None
                        registered = bool(
                            source and source.event.kind == "browser" and monotonic() - source.seen < 5
                        )
                        await ws.send_json(
                            {
                                "type": "source_ready",
                                "request_id": data.get("request_id"),
                                "registered": registered,
                                "active": registered and engine().active == data.get("source_id"),
                            }
                        )
                        continue
                    try:
                        if data.get("type") == "audio_sample":
                            app.state.audio.ingest(BrowserAudioEvent.model_validate(data), engine())
                            continue
                        event = BrowserEvent.model_validate(data)
                        event.kind = "browser"
                        engine().ingest(event)
                    except ValidationError:
                        await ws.send_json({"type": "error", "message": "Invalid playback event"})
            except (WebSocketDisconnect, TimeoutError, ValueError):
                return
        queue: asyncio.Queue = asyncio.Queue(maxsize=2)
        listeners = app.state.audio.listeners if role == "audio" else engine().listeners
        listeners.add(queue)
        queue.put_nowait(app.state.audio.frame.model_dump() if role == "audio" else engine().message())

        async def sender():
            while True:
                await asyncio.wait_for(ws.send_json(await queue.get()), 10)

        async def receiver():
            while True:
                data = await asyncio.wait_for(ws.receive_json(), 35)
                if not isinstance(data, dict):
                    continue
                if data.get("type") == "ping":
                    # Send via the same queue to avoid concurrent websocket writes.
                    if not queue.full():
                        queue.put_nowait({"type": "pong", "sent": data.get("sent")})

        tasks = [asyncio.create_task(sender()), asyncio.create_task(receiver())]
        try:
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except asyncio.CancelledError:
            pass  # ASGI server is shutting down or the client disconnected.
        finally:
            listeners.discard(queue)
            for task in tasks:
                task.cancel()
            try:
                await asyncio.gather(*tasks, return_exceptions=True)
            except asyncio.CancelledError:
                pass

    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    dist = root / "frontend" / "dist"
    if dist.exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/")
        @app.get("/overlay")
        @app.get("/overlay.html")
        def frontend():
            return FileResponse(dist / "index.html")

    return app


app = create_app()
