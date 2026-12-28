from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

DEFAULT_DB = Path(__file__).parent / "data" / "research_memory.sqlite3"

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    topic TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    url TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'website',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    claim TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '',
    source_url TEXT NOT NULL DEFAULT '',
    confidence TEXT NOT NULL DEFAULT 'medium'
        CHECK(confidence IN ('low', 'medium', 'high')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending', 'in_progress', 'done')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS checkpoints (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

class ResearchDB:
    def __init__(self, path: str | Path = DEFAULT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    def create_project(self, name: str, topic: str = "") -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO projects(name, topic) VALUES (?, ?)", (name, topic)
            )
            return int(cur.lastrowid)

    def list_projects(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM projects ORDER BY id DESC").fetchall()
            return [dict(row) for row in rows]

    def _require_project(self, conn: sqlite3.Connection, project_id: int) -> None:
        row = conn.execute("SELECT id FROM projects WHERE id = ?", (project_id,)).fetchone()
        if row is None:
            raise ValueError(f"Project {project_id} does not exist.")

    def add_source(self, project_id: int, title: str, url: str,
                   source_type: str = "website", notes: str = "") -> int:
        with self.connect() as conn:
            self._require_project(conn, project_id)
            cur = conn.execute(
                """INSERT INTO sources(project_id, title, url, source_type, notes)
                   VALUES (?, ?, ?, ?, ?)""",
                (project_id, title, url, source_type, notes),
            )
            return int(cur.lastrowid)

    def add_finding(self, project_id: int, claim: str, detail: str = "",
                    source_url: str = "", confidence: str = "medium") -> int:
        if confidence not in {"low", "medium", "high"}:
            raise ValueError("confidence must be low, medium, or high")
        with self.connect() as conn:
            self._require_project(conn, project_id)
            cur = conn.execute(
                """INSERT INTO findings(project_id, claim, detail, source_url, confidence)
                   VALUES (?, ?, ?, ?, ?)""",
                (project_id, claim, detail, source_url, confidence),
            )
            return int(cur.lastrowid)

    def add_task(self, project_id: int, title: str, notes: str = "") -> int:
        with self.connect() as conn:
            self._require_project(conn, project_id)
            cur = conn.execute(
                "INSERT INTO tasks(project_id, title, notes) VALUES (?, ?, ?)",
                (project_id, title, notes),
            )
            return int(cur.lastrowid)

    def save_checkpoint(self, project_id: int, note: str = "") -> int:
        with self.connect() as conn:
            self._require_project(conn, project_id)
            cur = conn.execute(
                "INSERT INTO checkpoints(project_id, note) VALUES (?, ?)",
                (project_id, note),
            )
            return int(cur.lastrowid)

    def project_status(self, project_id: int) -> dict[str, Any]:
        with self.connect() as conn:
            self._require_project(conn, project_id)
            project = dict(conn.execute(
                "SELECT * FROM projects WHERE id = ?", (project_id,)
            ).fetchone())
            for table, key in (
                ("sources", "source_count"),
                ("findings", "finding_count"),
                ("tasks", "task_count"),
                ("checkpoints", "checkpoint_count"),
            ):
                project[key] = conn.execute(
                    f"SELECT COUNT(*) FROM {table} WHERE project_id = ?",
                    (project_id,),
                ).fetchone()[0]
            latest = conn.execute(
                """SELECT note, created_at FROM checkpoints
                   WHERE project_id = ? ORDER BY id DESC LIMIT 1""",
                (project_id,),
            ).fetchone()
            project["latest_checkpoint"] = dict(latest) if latest else None
            return project
