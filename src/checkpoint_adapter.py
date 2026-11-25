import importlib.util
from pathlib import Path


class LangGraphCheckpointAdapter:
    """Detecta el checkpoint oficial y conserva fallback local nativo."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.official_available = importlib.util.find_spec("langgraph.checkpoint.sqlite") is not None
        self.official_saver = None

        if self.official_available:
            try:
                from langgraph.checkpoint.sqlite import SqliteSaver
                self.official_saver = SqliteSaver.from_conn_string(str(self.db_path))
            except Exception:
                self.official_available = False

    def status(self) -> dict:
        return {
            "official_available": self.official_available,
            "official_saver": self.official_saver is not None,
            "fallback": "session_memory_store_sqlite",
            "time_travel": "native_checkpoint_history_by_checkpoint_id",
        }
