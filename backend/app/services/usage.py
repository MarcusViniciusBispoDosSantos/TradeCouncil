from __future__ import annotations

from dataclasses import dataclass, asdict
from threading import Lock


@dataclass
class UsageSnapshot:
    calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class UsageTracker:
    def __init__(self) -> None:
        self._lock = Lock()
        self._usage = UsageSnapshot()

    def add(self, prompt_tokens: int = 0, completion_tokens: int = 0) -> None:
        with self._lock:
            self._usage.calls += 1
            self._usage.prompt_tokens += int(prompt_tokens or 0)
            self._usage.completion_tokens += int(completion_tokens or 0)
            self._usage.total_tokens += int(prompt_tokens or 0) + int(completion_tokens or 0)

    def snapshot(self) -> dict:
        with self._lock:
            return asdict(self._usage)

    def reset(self) -> None:
        with self._lock:
            self._usage = UsageSnapshot()


usage_tracker = UsageTracker()
