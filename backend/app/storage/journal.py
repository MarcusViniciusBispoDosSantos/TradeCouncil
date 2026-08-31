from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any


class Journal:
    def __init__(self) -> None:
        self.path = Path(__file__).resolve().parents[2] / "data" / "journal.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = Lock()

    def append(self, record: dict[str, Any]) -> None:
        with self.lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def recent(self, limit: int = 30) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        with self.lock:
            lines = self.path.read_text(encoding="utf-8").splitlines()[-limit:]
        out = []
        for line in reversed(lines):
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
        return out


journal = Journal()
