"""État local du programme actif."""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .errors import ProgramError
from .fs import atomic_write_json

LOGGER = logging.getLogger(__name__)

STATE_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class ActiveProgram:
    name: str
    relative_path: str
    source_path: str
    local_path: str
    sha256: str
    size: int
    loaded_at: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> "ActiveProgram | None":
        if not isinstance(data, dict):
            return None
        required = (
            "name",
            "relative_path",
            "source_path",
            "local_path",
            "sha256",
            "size",
            "loaded_at",
        )
        if any(key not in data for key in required):
            return None
        if not isinstance(data["size"], int) or isinstance(data["size"], bool):
            return None
        if any(
            not isinstance(data[key], str)
            for key in ("name", "relative_path", "source_path", "local_path", "sha256", "loaded_at")
        ):
            return None
        return cls(
            name=data["name"],
            relative_path=data["relative_path"],
            source_path=data["source_path"],
            local_path=data["local_path"],
            sha256=data["sha256"],
            size=data["size"],
            loaded_at=data["loaded_at"],
        )


class StateStore:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load_active(self) -> ActiveProgram | None:
        if not self.path.is_file():
            return None
        try:
            payload = json.loads(self.path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            LOGGER.warning("État local illisible (%s) : %s", self.path, exc)
            return None
        if not isinstance(payload, dict):
            return None
        return ActiveProgram.from_dict(payload.get("active_program"))

    def save_active(self, program: ActiveProgram) -> None:
        try:
            atomic_write_json(
                self.path,
                {
                    "schema_version": STATE_SCHEMA_VERSION,
                    "active_program": program.to_dict(),
                },
            )
        except OSError as exc:
            raise ProgramError(
                f"Impossible d'enregistrer le programme actif : {exc}"
            ) from exc
