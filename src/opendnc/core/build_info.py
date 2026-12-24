"""Informations de build intégrées à l'application."""

from __future__ import annotations

import json
from pathlib import Path

from ..config.models import BuildInfo, MachineManifest
from ..version import __version__


def load_build_info(
    resource_root: Path, manifest: MachineManifest | None = None
) -> BuildInfo:
    path = Path(resource_root) / "build_info.json"
    if path.is_file():
        try:
            raw = json.loads(path.read_text(encoding="utf-8-sig"))
            if isinstance(raw, dict):
                return BuildInfo.from_dict(raw)
        except (OSError, ValueError, TypeError, json.JSONDecodeError):
            pass
    return BuildInfo(
        core_version=__version__,
        core_commit="développement",
        machine_id=manifest.machine_id if manifest else "inconnu",
        profile_version=manifest.profile_version if manifest else "inconnue",
        profile_commit="développement",
        schema_version=manifest.schema_version if manifest else 0,
        build_date="développement",
        build_number="dev",
        modules=manifest.modules if manifest else (),
        license=manifest.license if manifest else "Non spécifiée",
    )
