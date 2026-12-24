"""Résolution des chemins applicatifs et des données utilisateur."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path


def default_resource_root() -> Path:
    override = os.environ.get("OPENDNC_RESOURCE_ROOT")
    if override:
        return Path(override).expanduser().resolve()
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class AppPaths:
    resource_root: Path
    home: Path
    data_root: Path
    programs_dir: Path
    history_dir: Path
    logs_dir: Path
    local_config_dir: Path
    temp_dir: Path
    backups_dir: Path

    @property
    def config_dir(self) -> Path:
        return self.resource_root / "config"

    @property
    def assets_dir(self) -> Path:
        return self.resource_root / "assets"

    @property
    def overrides_file(self) -> Path:
        return self.local_config_dir / "overrides.json"

    @property
    def state_file(self) -> Path:
        return self.local_config_dir / "state.json"

    @property
    def log_file(self) -> Path:
        return self.logs_dir / "opendnc.log"

    @property
    def history_file(self) -> Path:
        return self.history_dir / "history.jsonl"

    def ensure_data_dirs(self) -> None:
        for directory in (
            self.data_root,
            self.programs_dir,
            self.history_dir,
            self.logs_dir,
            self.local_config_dir,
            self.temp_dir,
            self.backups_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_home(
        cls,
        home: Path,
        storage_directory: str,
        resource_root: Path,
    ) -> "AppPaths":
        parts = storage_directory.replace("\\", "/").split("/")
        data_root = Path(home).joinpath(*parts)
        return cls(
            resource_root=Path(resource_root),
            home=Path(home),
            data_root=data_root,
            programs_dir=data_root / "Programs",
            history_dir=data_root / "History",
            logs_dir=data_root / "Logs",
            local_config_dir=data_root / "Config",
            temp_dir=data_root / "Temp",
            backups_dir=data_root / "Backups",
        )
