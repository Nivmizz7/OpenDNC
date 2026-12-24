"""Modèles de données de configuration OpenDNC."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

CURRENT_SCHEMA_VERSION = 1
CURRENT_OVERRIDES_SCHEMA_VERSION = 1

IMPLEMENTED_FEATURES: frozenset[str] = frozenset(
    {
        "program_browser",
        "local_program_storage",
        "iso_viewer",
        "nas_support",
    }
)
RESERVED_FEATURES: frozenset[str] = frozenset({"serial_transfer", "drip_feed"})
KNOWN_FEATURES: frozenset[str] = IMPLEMENTED_FEATURES | RESERVED_FEATURES

FEATURE_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "program_browser": ("nas_support",),
    "iso_viewer": ("local_program_storage",),
}

_SEMVER_RE = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
_MACHINE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")


def parse_version(value: Any, field_name: str = "version") -> tuple[int, int, int]:
    if not isinstance(value, str) or not _SEMVER_RE.match(value):
        raise ValueError(
            f"{field_name} doit être une version de la forme MAJEUR.MINEUR.CORRECTIF"
        )
    major, minor, patch = value.split(".")
    return int(major), int(minor), int(patch)


def is_version_at_least(current: str, minimum: str) -> bool:
    return parse_version(current) >= parse_version(minimum)


def distribution_slug(machine_id: str) -> str:
    return machine_id.upper().replace("_", "-")


@dataclass(frozen=True)
class ControllerInfo:
    manufacturer: str
    model: str


@dataclass(frozen=True)
class MachineManifest:
    schema_version: int
    machine_id: str
    display_name: str
    manufacturer: str
    model: str
    controller: ControllerInfo
    profile_version: str
    minimum_core_version: str
    license: str = "Non spécifiée"
    branding_logo: str | None = None
    modules: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class NasSettings:
    program_path: str


@dataclass(frozen=True)
class ProgramsSettings:
    extensions: tuple[str, ...]


@dataclass(frozen=True)
class StorageSettings:
    directory: str


@dataclass(frozen=True)
class UiSettings:
    font_size: int = 10


@dataclass(frozen=True)
class DefaultsConfig:
    nas: NasSettings
    programs: ProgramsSettings
    storage: StorageSettings
    ui: UiSettings = field(default_factory=UiSettings)


@dataclass(frozen=True)
class FeaturesConfig:
    enabled: dict[str, bool]

    def is_enabled(self, name: str) -> bool:
        return bool(self.enabled.get(name, False))


@dataclass(frozen=True)
class MachineProfile:
    manifest: MachineManifest
    defaults: DefaultsConfig
    features: FeaturesConfig


@dataclass(frozen=True)
class EffectiveSettings:
    nas_program_path: str
    extensions: tuple[str, ...]
    storage_directory: str
    font_size: int


@dataclass(frozen=True)
class BuildInfo:
    core_version: str
    core_commit: str
    machine_id: str
    profile_version: str
    profile_commit: str
    schema_version: int
    build_date: str
    build_number: str
    modules: tuple[str, ...] = field(default_factory=tuple)
    license: str = "Non spécifiée"

    def to_dict(self) -> dict[str, Any]:
        return {
            "core_version": self.core_version,
            "core_commit": self.core_commit,
            "machine_id": self.machine_id,
            "profile_version": self.profile_version,
            "profile_commit": self.profile_commit,
            "schema_version": self.schema_version,
            "build_date": self.build_date,
            "build_number": self.build_number,
            "modules": list(self.modules),
            "license": self.license,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BuildInfo":
        modules = data.get("modules", [])
        if not isinstance(modules, list) or not all(
            isinstance(item, str) for item in modules
        ):
            modules = []
        return cls(
            core_version=str(data.get("core_version", "inconnue")),
            core_commit=str(data.get("core_commit", "inconnu")),
            machine_id=str(data.get("machine_id", "inconnu")),
            profile_version=str(data.get("profile_version", "inconnue")),
            profile_commit=str(data.get("profile_commit", "inconnu")),
            schema_version=int(data.get("schema_version", 0)),
            build_date=str(data.get("build_date", "inconnue")),
            build_number=str(data.get("build_number", "dev")),
            modules=tuple(modules),
            license=str(data.get("license", "Non spécifiée")),
        )
