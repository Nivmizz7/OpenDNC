"""Surcharges locales, validation et migrations."""

from __future__ import annotations

import copy
import logging
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from ..core.errors import ConfigError
from ..core.fs import atomic_write_json
from .models import (
    CURRENT_OVERRIDES_SCHEMA_VERSION,
    DefaultsConfig,
    EffectiveSettings,
)
from .profile import (
    normalize_extensions,
    read_json_object,
    validate_font_size,
    validate_nas_path,
)

LOGGER = logging.getLogger(__name__)

OVERRIDABLE_KEYS: frozenset[str] = frozenset(
    {"nas.program_path", "programs.extensions", "ui.font_size"}
)

OverridesMigration = Callable[[dict[str, Any]], dict[str, Any]]


@dataclass(frozen=True)
class OverridesData:
    schema_version: int = CURRENT_OVERRIDES_SCHEMA_VERSION
    values: dict[str, Any] = field(default_factory=dict)


def validate_override_value(key: str, value: Any) -> Any:
    if key == "nas.program_path":
        return validate_nas_path(value, key)
    if key == "programs.extensions":
        return list(normalize_extensions(value, key))
    if key == "ui.font_size":
        return validate_font_size(value)
    raise ConfigError(
        f"Paramètre local non modifiable ou inconnu : {key!r}"
    )


def _migrate_overrides_v0_to_v1(document: dict[str, Any]) -> dict[str, Any]:
    values = document.get("values", {})
    if not isinstance(values, dict):
        raise ConfigError("Surcharges locales : valeurs invalides")
    return {"schema_version": 1, "values": dict(values)}


OVERRIDES_MIGRATIONS: dict[int, OverridesMigration] = {
    0: _migrate_overrides_v0_to_v1,
}


def _backup_source(source_path: Path, backup_dir: Path, from_version: int) -> None:
    if not source_path.is_file():
        return
    try:
        backup_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        backup_path = backup_dir / f"overrides-schema-v{from_version}-{timestamp}.json"
        shutil.copy2(source_path, backup_path)
    except OSError as exc:
        raise ConfigError(
            f"Impossible de sauvegarder les surcharges locales avant migration : {exc}"
        ) from exc
    LOGGER.info("Sauvegarde des surcharges locales avant migration : %s", backup_path)


def migrate_overrides_document(
    document: dict[str, Any],
    *,
    source_path: Path | None = None,
    backup_dir: Path | None = None,
) -> tuple[dict[str, Any], bool]:
    raw = copy.deepcopy(document)
    migrated = False
    if "schema_version" not in raw:
        raw = {"schema_version": 0, "values": raw}
        migrated = True
    version = raw.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ConfigError(
            "Surcharges locales : schema_version doit être un entier"
        )
    if version > CURRENT_OVERRIDES_SCHEMA_VERSION:
        raise ConfigError(
            f"Surcharges locales trop récentes (schéma {version}, "
            f"schéma maximal {CURRENT_OVERRIDES_SCHEMA_VERSION}). "
            "Mettez à jour OpenDNC."
        )
    if version < CURRENT_OVERRIDES_SCHEMA_VERSION and source_path is not None:
        if backup_dir is not None:
            _backup_source(source_path, backup_dir, version)
    while version < CURRENT_OVERRIDES_SCHEMA_VERSION:
        migration = OVERRIDES_MIGRATIONS.get(version)
        if migration is None:
            raise ConfigError(
                f"Aucune migration disponible pour les surcharges locales "
                f"de schéma {version} vers {CURRENT_OVERRIDES_SCHEMA_VERSION}"
            )
        raw = migration(raw)
        version = raw.get("schema_version")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ConfigError("Migration des surcharges locales invalide")
        migrated = True
    return raw, migrated


def validate_overrides_document(document: dict[str, Any]) -> OverridesData:
    if not isinstance(document, dict):
        raise ConfigError("Surcharges locales : objet JSON attendu")
    unknown = sorted(set(document) - {"schema_version", "values"})
    if unknown:
        raise ConfigError(
            f"Surcharges locales : clés inconnues {', '.join(unknown)}"
        )
    schema_version = document.get("schema_version")
    if isinstance(schema_version, bool) or schema_version != CURRENT_OVERRIDES_SCHEMA_VERSION:
        raise ConfigError("Surcharges locales : version de schéma invalide")
    values_raw = document.get("values")
    if not isinstance(values_raw, dict):
        raise ConfigError("Surcharges locales : values doit être un objet JSON")
    values: dict[str, Any] = {}
    for key, value in values_raw.items():
        if not isinstance(key, str):
            raise ConfigError("Surcharges locales : clé invalide")
        values[key] = validate_override_value(key, value)
    return OverridesData(
        schema_version=CURRENT_OVERRIDES_SCHEMA_VERSION, values=values
    )


def load_overrides(
    path: Path, backup_dir: Path | None = None
) -> OverridesData:
    if not path.exists():
        return OverridesData()
    document = read_json_object(path, "surcharges locales")
    try:
        migrated_document, migrated = migrate_overrides_document(
            document, source_path=path, backup_dir=backup_dir
        )
        overrides = validate_overrides_document(migrated_document)
    except ConfigError as exc:
        raise ConfigError(f"{exc} ({path})") from exc
    if migrated:
        try:
            atomic_write_json(
                path,
                {
                    "schema_version": overrides.schema_version,
                    "values": overrides.values,
                },
            )
        except OSError as exc:
            raise ConfigError(
                f"Impossible d'enregistrer les surcharges migrées : {exc} ({path})"
            ) from exc
    return overrides


def save_overrides(path: Path, values: dict[str, Any]) -> None:
    normalized = {key: validate_override_value(key, value) for key, value in values.items()}
    atomic_write_json(
        path,
        {
            "schema_version": CURRENT_OVERRIDES_SCHEMA_VERSION,
            "values": normalized,
        },
    )


def apply_overrides(
    defaults: DefaultsConfig, values: dict[str, Any]
) -> EffectiveSettings:
    return EffectiveSettings(
        nas_program_path=values.get("nas.program_path", defaults.nas.program_path),
        extensions=tuple(
            values.get("programs.extensions", defaults.programs.extensions)
        ),
        storage_directory=defaults.storage.directory,
        font_size=values.get("ui.font_size", defaults.ui.font_size),
    )
