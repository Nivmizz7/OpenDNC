"""Utilitaires communs aux tests OpenDNC."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from opendnc.config.service import ConfigService


def base_manifest() -> dict[str, Any]:
    return {
        "schema_version": 1,
        "machine_id": "somab250",
        "display_name": "SOMAB 250",
        "manufacturer": "SOMAB",
        "model": "250",
        "controller": {"manufacturer": "NUM", "model": "UNKNOWN"},
        "profile_version": "1.0.0",
        "minimum_core_version": "0.1.0",
        "license": "Test",
        "branding": {"logo": "logo.svg"},
        "modules": [],
    }


def base_defaults(
    nas_path: str = r"\\NAS-TEST\PROGRAMMES\SOMAB",
    *,
    extensions: list[str] | None = None,
    directory: str = "Documents/OpenDNC",
    font_size: int = 10,
) -> dict[str, Any]:
    return {
        "nas": {"program_path": nas_path},
        "programs": {
            "extensions": extensions
            or [".TXT", ".ISO", ".NC", ".MPF", ".SPF", ".TAP"]
        },
        "storage": {"directory": directory},
        "ui": {"font_size": font_size},
    }


def base_features(**overrides: bool) -> dict[str, Any]:
    features = {
        "program_browser": True,
        "local_program_storage": True,
        "iso_viewer": True,
        "nas_support": True,
        "serial_transfer": False,
        "drip_feed": False,
    }
    features.update(overrides)
    return features


def write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def write_profile(
    root: Path,
    *,
    manifest: dict[str, Any] | None = None,
    defaults: dict[str, Any] | None = None,
    features: dict[str, Any] | None = None,
) -> Path:
    config_dir = root / "config"
    write_json(config_dir / "machine.json", manifest or base_manifest())
    write_json(config_dir / "defaults.json", defaults or base_defaults())
    write_json(config_dir / "features.json", features or base_features())
    return config_dir


def make_config_service(
    tmp_path: Path,
    *,
    nas_path: str | None = None,
    manifest: dict[str, Any] | None = None,
    defaults: dict[str, Any] | None = None,
    features: dict[str, Any] | None = None,
) -> ConfigService:
    resource_root = tmp_path / "resource"
    home = tmp_path / "home"
    home.mkdir(parents=True, exist_ok=True)
    if defaults is None:
        defaults = base_defaults(
            nas_path
            if nas_path is not None
            else str(tmp_path / "nas")
        )
    write_profile(
        resource_root,
        manifest=manifest,
        defaults=defaults,
        features=features,
    )
    return ConfigService.load(resource_root=resource_root, home=home)
