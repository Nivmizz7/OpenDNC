"""Historique persistant des opérations sur les programmes."""

from __future__ import annotations

import json
import logging
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .errors import OpenDNCError

LOGGER = logging.getLogger(__name__)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass(frozen=True)
class HistoryEvent:
    timestamp: str
    event: str
    program: str | None = None
    source_path: str | None = None
    sha256: str | None = None
    size: int | None = None
    message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HistoryEvent":
        return cls(
            timestamp=str(data.get("timestamp", "")),
            event=str(data.get("event", "")),
            program=data.get("program"),
            source_path=data.get("source_path"),
            sha256=data.get("sha256"),
            size=data.get("size"),
            message=data.get("message"),
        )


class HistoryStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._logger = logging.getLogger(__name__)

    def append(self, event: HistoryEvent) -> bool:
        line = json.dumps(event.to_dict(), ensure_ascii=False)
        with self._lock:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
                return True
            except OSError:
                self._logger.exception("Impossible d'écrire l'historique")
                return False

    def record(
        self,
        event: str,
        *,
        program: str | None = None,
        source_path: str | None = None,
        sha256: str | None = None,
        size: int | None = None,
        message: str | None = None,
        timestamp: str | None = None,
    ) -> HistoryEvent:
        entry = HistoryEvent(
            timestamp=timestamp or utc_now_iso(),
            event=event,
            program=program,
            source_path=source_path,
            sha256=sha256,
            size=size,
            message=message,
        )
        self.append(entry)
        return entry

    def recent(self, limit: int = 100) -> list[HistoryEvent]:
        if limit <= 0 or not self.path.is_file():
            return []
        with self._lock:
            try:
                lines = self.path.read_text(
                    encoding="utf-8", errors="replace"
                ).splitlines()
            except OSError:
                self._logger.exception("Impossible de lire l'historique")
                return []
        events: list[HistoryEvent] = []
        for line in reversed(lines):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict):
                events.append(HistoryEvent.from_dict(data))
                if len(events) >= limit:
                    break
        events.reverse()
        return events


def read_log_tail(path: Path, max_lines: int = 200) -> str:
    if max_lines <= 0 or not path.is_file():
        return ""
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
    except OSError as exc:
        raise OpenDNCError(f"Impossible de lire le journal : {exc}") from exc
    return "".join(lines[-max_lines:])
