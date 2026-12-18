"""SQLite ledger: videos, platform posts, costs and an event log.

The unique (video_id, platform) constraint on `posts` is what makes a second
publish of the same video impossible, even if a job is retried.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS videos (
    id            TEXT PRIMARY KEY,          -- e.g. 20261218-tech-01-yapay-zeka-telefon
    engine        TEXT NOT NULL,             -- tech | comedy
    topic         TEXT NOT NULL,
    topic_key     TEXT NOT NULL,             -- normalised topic used for repeat detection
    status        TEXT NOT NULL,             -- scripted | rendered | qc_failed | qc_passed | approved | scheduled | published | failed
    script_json   TEXT NOT NULL,
    video_path    TEXT,
    cover_path    TEXT,
    subtitle_path TEXT,
    duration_s    REAL,
    public_url    TEXT,
    qc_report     TEXT,
    approved_by   TEXT,
    approved_at   TEXT,
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS videos_topic_key ON videos(engine, topic_key);

CREATE TABLE IF NOT EXISTS posts (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id           TEXT NOT NULL REFERENCES videos(id),
    platform           TEXT NOT NULL,        -- youtube | instagram | tiktok
    metricool_post_id  TEXT,
    scheduled_for      TEXT,
    status             TEXT NOT NULL,        -- pending | scheduled | published | error | dry_run
    detailed_status    TEXT,
    public_link        TEXT,
    caption            TEXT,
    attempts           INTEGER NOT NULL DEFAULT 0,
    last_error         TEXT,
    created_at         TEXT NOT NULL,
    updated_at         TEXT NOT NULL,
    UNIQUE(video_id, platform)
);

CREATE TABLE IF NOT EXISTS costs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id   TEXT,
    service    TEXT NOT NULL,                -- google_tts | runway | llm
    units      REAL NOT NULL,                -- characters / credits / tokens
    unit_name  TEXT NOT NULL,
    usd        REAL NOT NULL DEFAULT 0,
    estimated  INTEGER NOT NULL DEFAULT 0,   -- 1 = estimate before production, 0 = actual
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id   TEXT,
    level      TEXT NOT NULL,                -- info | warn | error
    message    TEXT NOT NULL,
    data       TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Ledger:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        try:
            yield self.conn
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    # ---- videos -----------------------------------------------------------
    def topic_used(self, engine: str, topic_key: str) -> bool:
        row = self.conn.execute(
            "SELECT 1 FROM videos WHERE engine=? AND topic_key=?", (engine, topic_key)
        ).fetchone()
        return row is not None

    def recent_topics(self, engine: str, limit: int = 60) -> list[str]:
        rows = self.conn.execute(
            "SELECT topic FROM videos WHERE engine=? ORDER BY created_at DESC LIMIT ?", (engine, limit)
        ).fetchall()
        return [r["topic"] for r in rows]

    def recent_youtube_captions(self, engine: str, limit: int = 60) -> list[dict]:
        """Titles and hashtag sets already used, newest first (to avoid repeats)."""
        rows = self.conn.execute(
            "SELECT script_json FROM videos WHERE engine=? ORDER BY created_at DESC LIMIT ?", (engine, limit)
        ).fetchall()
        out = []
        for r in rows:
            try:
                yt = json.loads(r["script_json"]).get("captions", {}).get("youtube", {})
            except (TypeError, ValueError):
                continue
            out.append({"title": yt.get("title", ""), "hashtags": yt.get("hashtags", [])})
        return out

    def add_video(self, video_id: str, engine: str, topic: str, topic_key: str, script: dict) -> None:
        ts = now_iso()
        with self.tx() as c:
            c.execute(
                "INSERT INTO videos(id, engine, topic, topic_key, status, script_json, created_at, updated_at)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (video_id, engine, topic, topic_key, "scripted", json.dumps(script, ensure_ascii=False), ts, ts),
            )

    def update_video(self, video_id: str, **fields: Any) -> None:
        if not fields:
            return
        fields["updated_at"] = now_iso()
        cols = ", ".join(f"{k}=?" for k in fields)
        with self.tx() as c:
            c.execute(f"UPDATE videos SET {cols} WHERE id=?", (*fields.values(), video_id))

    def get_video(self, video_id: str) -> sqlite3.Row | None:
        return self.conn.execute("SELECT * FROM videos WHERE id=?", (video_id,)).fetchone()

    def videos(self, status: str | None = None) -> list[sqlite3.Row]:
        if status:
            return self.conn.execute(
                "SELECT * FROM videos WHERE status=? ORDER BY created_at", (status,)
            ).fetchall()
        return self.conn.execute("SELECT * FROM videos ORDER BY created_at").fetchall()

    def videos_created_on(self, day: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM videos WHERE substr(id,1,8)=? ORDER BY id", (day,)
        ).fetchall()

    # ---- posts ------------------------------------------------------------
    def get_post(self, video_id: str, platform: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM posts WHERE video_id=? AND platform=?", (video_id, platform)
        ).fetchone()

    def claim_post(self, video_id: str, platform: str, caption: str, scheduled_for: str) -> bool:
        """Reserve the (video, platform) slot. Returns False if it already exists."""
        ts = now_iso()
        try:
            with self.tx() as c:
                c.execute(
                    "INSERT INTO posts(video_id, platform, status, caption, scheduled_for, created_at, updated_at)"
                    " VALUES(?,?,?,?,?,?,?)",
                    (video_id, platform, "pending", caption, scheduled_for, ts, ts),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def update_post(self, video_id: str, platform: str, **fields: Any) -> None:
        fields["updated_at"] = now_iso()
        cols = ", ".join(f"{k}=?" for k in fields)
        with self.tx() as c:
            c.execute(
                f"UPDATE posts SET {cols} WHERE video_id=? AND platform=?", (*fields.values(), video_id, platform)
            )

    def posts(self, status: str | None = None) -> list[sqlite3.Row]:
        if status:
            return self.conn.execute("SELECT * FROM posts WHERE status=? ORDER BY id", (status,)).fetchall()
        return self.conn.execute("SELECT * FROM posts ORDER BY id").fetchall()

    # ---- costs & events -----------------------------------------------------
    def add_cost(self, service: str, units: float, unit_name: str, usd: float,
                 video_id: str | None = None, estimated: bool = False) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO costs(video_id, service, units, unit_name, usd, estimated, created_at)"
                " VALUES(?,?,?,?,?,?,?)",
                (video_id, service, units, unit_name, usd, int(estimated), now_iso()),
            )

    def month_units(self, service: str, month_prefix: str) -> float:
        row = self.conn.execute(
            "SELECT COALESCE(SUM(units),0) AS u FROM costs WHERE service=? AND estimated=0 AND created_at LIKE ?",
            (service, f"{month_prefix}%"),
        ).fetchone()
        return float(row["u"])

    def day_units(self, service: str, day_prefix: str) -> float:
        return self.month_units(service, day_prefix)

    def backup(self, folder: Path) -> Path:
        """Consistent dated copy of the ledger (SQLite online backup)."""
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        dest = folder / f"{self.path.stem}-{stamp}.db"
        with sqlite3.connect(dest) as out:
            self.conn.backup(out)
        return dest

    def log(self, level: str, message: str, video_id: str | None = None, data: Any = None) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO events(video_id, level, message, data, created_at) VALUES(?,?,?,?,?)",
                (video_id, level, message, json.dumps(data, ensure_ascii=False) if data is not None else None,
                 now_iso()),
            )

    def events_since(self, iso_prefix: str) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM events WHERE created_at >= ? ORDER BY id", (iso_prefix,)
        ).fetchall()

    # ---- settings -----------------------------------------------------------
    def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self.tx() as c:
            c.execute(
                "INSERT INTO settings(key, value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )
