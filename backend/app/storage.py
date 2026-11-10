import json
import os
import secrets
import sqlite3
import time
from pathlib import Path

from .models import Settings


def data_directory() -> Path:
    configured = os.getenv("LYRICFLOW_DATA_DIR")
    return Path(configured) if configured else Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "LyricFlow"


class Storage:
    def __init__(self, directory: Path):
        directory.mkdir(parents=True, exist_ok=True)
        self.directory = directory
        self.db = sqlite3.connect(directory / "lyricflow.sqlite", check_same_thread=False)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("CREATE TABLE IF NOT EXISTS settings (id INTEGER PRIMARY KEY, value TEXT)")
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT, expires REAL, touched REAL)"
        )
        self.db.commit()
        self.token = self._token("token.txt")
        self.overlay_token = self._token("overlay-token.txt")

    def _token(self, name: str) -> str:
        path = self.directory / name
        if not path.exists():
            try:
                with path.open("x", encoding="utf-8") as file:
                    file.write(secrets.token_urlsafe(32))
                if os.name != "nt":
                    path.chmod(0o600)
            except FileExistsError:
                pass
        return path.read_text(encoding="utf-8").strip()

    def settings(self) -> Settings:
        row = self.db.execute("SELECT value FROM settings WHERE id=1").fetchone()
        return Settings.model_validate_json(row[0]) if row else Settings()

    def save_settings(self, settings: Settings) -> None:
        self.db.execute("INSERT OR REPLACE INTO settings VALUES (1, ?)", (settings.model_dump_json(),))
        self.db.commit()

    def get(self, key: str):
        row = self.db.execute(
            "SELECT value FROM cache WHERE key=? AND expires>?", (key, time.time())
        ).fetchone()
        return json.loads(row[0]) if row else None

    def put(self, key: str, value, ttl: float) -> None:
        now = time.time()
        encoded = json.dumps(value, ensure_ascii=False)
        if len(encoded.encode("utf-8")) > 2 * 1024 * 1024:
            return
        self.db.execute("INSERT OR REPLACE INTO cache VALUES (?, ?, ?, ?)", (key, encoded, now + ttl, now))
        self.db.execute("DELETE FROM cache WHERE expires < ?", (now,))
        self.db.execute(
            "DELETE FROM cache WHERE key NOT IN (SELECT key FROM cache ORDER BY touched DESC LIMIT 500)"
        )
        while (
            self.db.execute("SELECT COALESCE(SUM(length(CAST(value AS BLOB))), 0) FROM cache").fetchone()[0]
            > 64 * 1024 * 1024
        ):
            self.db.execute(
                "DELETE FROM cache WHERE key IN (SELECT key FROM cache ORDER BY touched ASC LIMIT 1)"
            )
        self.db.commit()

    def clear_cache(self) -> None:
        self.db.execute("DELETE FROM cache")
        self.db.commit()
        self.db.execute("VACUUM")

    def close(self) -> None:
        self.db.close()
