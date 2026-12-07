"""Thread-safe atomic JSON persistence helpers for telemetry, feedback, and config stores."""

from collections import deque
import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Callable, Deque, List, Optional

from app.config import BACKEND_DIR


def atomic_write_json(file_path: Path, data: Any) -> None:
    """Atomically writes JSON data to disk via a temp file and os.replace."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(
        dir=str(file_path.parent),
        prefix=f".{file_path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            json.dump(data, tmp_file, indent=2)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, file_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


class JsonListStore:
    """Thread-safe O(1)-prepend bounded deque backed by atomic JSON file persistence."""

    def __init__(self, file_path: Path, max_items: Optional[int] = None):
        self.file_path = file_path
        self.max_items = max_items
        self._lock = threading.RLock()
        self._items: Deque[dict] = deque(self._load(), maxlen=max_items)

    def _load(self) -> List[dict]:
        if not self.file_path.exists():
            return []
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return data[: self.max_items] if self.max_items is not None else data
        except Exception as e:
            print(f"Warning loading {self.file_path.name}: {e}")
        return []

    def _save(self) -> None:
        try:
            atomic_write_json(self.file_path, list(self._items))
        except Exception as e:
            print(f"Warning saving {self.file_path.name}: {e}")

    def list_all(self, limit: Optional[int] = None) -> List[dict]:
        with self._lock:
            if limit is None or limit >= len(self._items):
                return [dict(item) for item in self._items]
            out: List[dict] = []
            for idx, item in enumerate(self._items):
                if idx >= limit:
                    break
                out.append(dict(item))
            return out

    def prepend(self, entry: dict) -> None:
        with self._lock:
            self._items.appendleft(entry)
            self._save()

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._save()

    def update_where(self, predicate: Callable[[dict], bool], updater: Callable[[dict], None]) -> bool:
        with self._lock:
            for item in self._items:
                if predicate(item):
                    updater(item)
                    self._save()
                    return True
            return False


APP_DIR = BACKEND_DIR / "app"
telemetry_store = JsonListStore(APP_DIR / "telemetry_store.json", max_items=100)
feedback_store = JsonListStore(APP_DIR / "feedback_store.json", max_items=500)
