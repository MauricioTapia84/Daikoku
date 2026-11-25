import json
import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path


def formal_message_reducer(history: Iterable[dict], incoming: dict) -> list[dict]:
    result = [dict(item) for item in history if isinstance(item, dict)]
    if isinstance(incoming, dict) and incoming.get("role") and incoming.get("content"):
        result.append({"role": str(incoming["role"]), "content": str(incoming["content"])})
    deduplicated = []
    seen = set()
    for item in result:
        key = (str(item.get("role", "")), str(item.get("content", "")))
        if key not in seen:
            seen.add(key)
            deduplicated.append(item)
    return deduplicated[-20:]


def continuity_metrics(before_history: Iterable[dict], after_history: Iterable[dict]) -> dict:
    before = [dict(item) for item in before_history if isinstance(item, dict)]
    after = [dict(item) for item in after_history if isinstance(item, dict)]
    overlap = sum(1 for item in after if item in before)
    ratio = overlap / len(after) if after else 1.0
    return {
        "before_entries": len(before),
        "after_entries": len(after),
        "retained_entries": overlap,
        "continuity_ratio": round(ratio, 6),
        "classification": "improved" if ratio >= 0.5 else "degraded_or_replaced",
    }


class SessionMemoryStore:
    def __init__(self, db_path: str | Path, ttl_days: int = 30):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ttl_days = max(1, int(ttl_days))
        self._initialize()

    @contextmanager
    def _connect(self):
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def _initialize(self):
        try:
            with self._connect() as connection:
                quick_check = str(connection.execute("PRAGMA quick_check").fetchone()[0])
                if quick_check != "ok":
                    raise sqlite3.DatabaseError("SQLite quick_check failed")
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        history_json TEXT NOT NULL,
                        memory_summary TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL
                    )
                """)
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS check_points (
                        checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        trace_id TEXT,
                        state_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                """)
        except sqlite3.DatabaseError:
            quarantine = self.db_path.with_suffix(self.db_path.suffix + ".corrupt")
            if self.db_path.exists():
                self.db_path.replace(quarantine)
            with self._connect() as connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS sessions (
                        session_id TEXT PRIMARY KEY,
                        history_json TEXT NOT NULL,
                        memory_summary TEXT NOT NULL,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        expires_at TEXT NOT NULL
                    )
                """)
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS check_points (
                        checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
                        session_id TEXT NOT NULL,
                        trace_id TEXT,
                        state_json TEXT NOT NULL,
                        created_at TEXT NOT NULL
                    )
                """)

    def save_session(self, session_id: str, history: Iterable[dict], memory_summary: str = ""):
        now = datetime.now(UTC)
        normalized_history = [dict(item) for item in history if isinstance(item, dict)]

        with self._connect() as connection:
            existing = connection.execute(
                "SELECT created_at FROM sessions WHERE session_id = ?",
                (str(session_id),),
            ).fetchone()
            created_at = existing["created_at"] if existing else now.isoformat()
            connection.execute("""
                INSERT INTO sessions (
                    session_id, history_json, memory_summary, created_at, updated_at, expires_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    history_json = excluded.history_json,
                    memory_summary = excluded.memory_summary,
                    updated_at = excluded.updated_at,
                    expires_at = excluded.expires_at
            """, (
                str(session_id),
                json.dumps(normalized_history, ensure_ascii=False),
                str(memory_summary or ""),
                created_at,
                now.isoformat(),
                (now + timedelta(days=self.ttl_days)).isoformat(),
            ))

    def load_session(self, session_id: str) -> dict:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM sessions WHERE session_id = ?",
                (str(session_id),),
            ).fetchone()

        if not row:
            return {}

        if datetime.fromisoformat(row["expires_at"]) < datetime.now(UTC):
            self.delete_session(session_id)
            return {}

        return {
            "session_id": row["session_id"],
            "history": json.loads(row["history_json"]),
            "memory_summary": row["memory_summary"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "expires_at": row["expires_at"],
        }

    def list_sessions(self) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("SELECT * FROM sessions ORDER BY updated_at DESC").fetchall()

        sessions = []
        for row in rows:
            try:
                expires = datetime.fromisoformat(row["expires_at"])
            except ValueError:
                expires = datetime.now(UTC)
            if expires >= datetime.now(UTC):
                sessions.append({
                    "session_id": row["session_id"],
                    "memory_summary": row["memory_summary"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "expires_at": row["expires_at"],
                })
        return sessions

    def save_checkpoint(self, session_id: str, trace_id: str, state: dict):
        with self._connect() as connection:
            connection.execute("""
                INSERT INTO check_points (session_id, trace_id, state_json, created_at)
                VALUES (?, ?, ?, ?)
            """, (
                str(session_id),
                str(trace_id or ""),
                json.dumps(state, ensure_ascii=False),
                datetime.now(UTC).isoformat(),
            ))

    def list_checkpoints(self, session_id: str) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute("""
                SELECT * FROM check_points
                WHERE session_id = ?
                ORDER BY checkpoint_id DESC
            """, (str(session_id),)).fetchall()

        return [
            {
                "checkpoint_id": row["checkpoint_id"],
                "session_id": row["session_id"],
                "trace_id": row["trace_id"],
                "state": json.loads(row["state_json"]),
                "created_at": row["created_at"],
            }
            for row in rows
        ]

    def get_checkpoint(self, session_id: str, checkpoint_id: int) -> dict:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT * FROM check_points WHERE session_id = ? AND checkpoint_id = ?",
                (str(session_id), int(checkpoint_id)),
            ).fetchone()
        if not row:
            return {}
        return {
            "checkpoint_id": row["checkpoint_id"],
            "session_id": row["session_id"],
            "trace_id": row["trace_id"],
            "state": json.loads(row["state_json"]),
            "created_at": row["created_at"],
        }

    def restore_checkpoint(self, session_id: str, checkpoint_id: int) -> dict:
        checkpoint = self.get_checkpoint(session_id, checkpoint_id)
        if not checkpoint:
            return {}
        state = checkpoint.get("state", {})
        history = state.get("history", [])
        summary = str(state.get("memory_summary", "") or "")
        self.save_session(session_id, history, summary)
        return checkpoint

    def delete_session(self, session_id: str):
        with self._connect() as connection:
            connection.execute("DELETE FROM sessions WHERE session_id = ?", (str(session_id),))
            connection.execute("DELETE FROM check_points WHERE session_id = ?", (str(session_id),))

    def cleanup_expired(self) -> int:
        now = datetime.now(UTC).isoformat()
        with self._connect() as connection:
            expired = connection.execute(
                "SELECT session_id FROM sessions WHERE expires_at < ?",
                (now,),
            ).fetchall()
            connection.execute("DELETE FROM sessions WHERE expires_at < ?", (now,))
            for row in expired:
                connection.execute("DELETE FROM check_points WHERE session_id = ?", (row["session_id"],))
        return len(expired)

    def export_session(self, session_id: str) -> dict:
        session = self.load_session(session_id)
        if session:
            session["checkpoints"] = self.list_checkpoints(session_id)
        return session

    def import_session(self, payload: dict) -> str:
        session_id = str(payload.get("session_id") or "imported_session").strip()
        history = payload.get("history", [])
        summary = str(payload.get("memory_summary", "") or "")
        self.save_session(session_id, history, summary)

        for checkpoint in payload.get("checkpoints", []):
            self.save_checkpoint(
                session_id,
                str(checkpoint.get("trace_id") or ""),
                checkpoint.get("state", {}),
            )
        return session_id
