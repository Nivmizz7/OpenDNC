"""Chargement et validation des fichiers de configuration machine."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable

from ..core.errors import ConfigError
from ..version import __version__ as CORE_VERSION
from .models import (
    CURRENT_SCHEMA_VERSION,
    FEATURE_DEPENDENCIES,
    KNOWN_FEATURES,
    RESERVED_FEATURES,
    ControllerInfo,
    DefaultsConfig,
    FeaturesConfig,
    MachineManifest,
    MachineProfile,
    NasSettings,
    ProgramsSettings,
    StorageSettings,
    UiSettings,
    parse_version,
)

_EXTENSION_RE = re.compile(r"^\.[A-Za-z0-9][A-Za-z0-9_+-]*$")
_MACHINE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
_WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")

_MANIFEST_KEYS = {
    "schema_version",
    "machine_id",
    "display_name",
    "manufacturer",
    "model",
    "controller",
    "profile_version",
    "minimum_core_version",
    "license",
    "branding",
    "modules",
}
_CONTROLLER_KEYS = {"manufacturer", "model"}
_BRANDING_KEYS = {"logo"}
_DEFAULTS_KEYS = {"nas", "programs", "storage", "ui"}
_NAS_KEYS = {"program_path"}
_PROGRAMS_KEYS = {"extensions"}
_STORAGE_KEYS = {"directory"}
_UI_KEYS = {"font_size"}

ManifestMigration = Callable[[dict[str, Any]], dict[str, Any]]
MANIFEST_MIGRATIONS: dict[int, ManifestMigration] = {}


def _reject_unknown_keys(
    mapping: dict[str, Any], allowed: set[str], label: str
) -> None:
    unknown = sorted(set(mapping) - allowed)
    if unknown:
        raise ConfigError(
            f"{label} contient des clés inconnues : {', '.join(unknown)}"
        )


def _require_mapping(value: Any, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{label} doit être un objet JSON")
    return value


def _require_string(
    value: Any, label: str, *, allow_unknown: bool = True
) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} doit être une chaîne non vide")
    if "\x00" in value:
        raise ConfigError(f"{label} contient un caractère interdit")
    if not allow_unknown and value.strip().upper() == "UNKNOWN":
        raise ConfigError(f"{label} doit être renseigné")
    return value.strip()


def read_json_object(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigError(f"Fichier {label} introuvable : {path}")
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigError(f"Impossible de lire {label} ({path}) : {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"JSON invalide dans {label} ({path}), ligne {exc.lineno} : {exc.msg}"
        ) from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{label} doit contenir un objet JSON")
    return data


def normalize_extensions(value: Any, label: str = "programs.extensions") -> tuple[str, ...]:
    if not isinstance(value, list) or not value:
        raise ConfigError(f"{label} doit être une liste non vide d'extensions")
    normalized: list[str] = []
    for item in value:
        if not isinstance(item, str) or not _EXTENSION_RE.match(item):
            raise ConfigError(
                f"{label} contient une extension invalide : {item!r} "
                "(format attendu : .TXT, .ISO, .NC...)"
            )
        extension = item.upper()
        if extension not in normalized:
            normalized.append(extension)
    return tuple(normalized)


def validate_nas_path(value: Any, label: str = "nas.program_path") -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} doit être un chemin non vide")
    if "\x00" in value:
        raise ConfigError(f"{label} contient un caractère interdit")
    return value.strip()


def validate_storage_directory(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError("storage.directory doit être un chemin relatif non vide")
    raw = value.strip().replace("\\", "/")
    if raw.startswith("/") or _WINDOWS_DRIVE_RE.match(raw):
        raise ConfigError(
            "storage.directory doit être relatif au profil utilisateur "
            "(par exemple Documents/OpenDNC)"
        )
    parts = raw.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ConfigError(
            "storage.directory ne doit contenir ni segment vide, ni '.', ni '..'"
        )
    return "/".join(parts)


def validate_font_size(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError("ui.font_size doit être un entier")
    if not 8 <= value <= 24:
        raise ConfigError("ui.font_size doit être compris entre 8 et 24")
    return value


def migrate_manifest_document(document: dict[str, Any]) -> dict[str, Any]:
    if "schema_version" not in document:
        raise ConfigError("machine.json : schema_version est obligatoire")
    version = document.get("schema_version")
    if isinstance(version, bool) or not isinstance(version, int):
        raise ConfigError("machine.json : schema_version doit être un entier")
    if version > CURRENT_SCHEMA_VERSION:
        raise ConfigError(
            f"Configuration machine trop récente : schéma {version}, "
            f"schéma maximal pris en charge {CURRENT_SCHEMA_VERSION}. "
            "Mettez à jour OpenDNC."
        )
    migrated = dict(document)
    while version < CURRENT_SCHEMA_VERSION:
        migration = MANIFEST_MIGRATIONS.get(version)
        if migration is None:
            raise ConfigError(
                f"Aucune migration disponible pour le schéma de configuration "
                f"{version} vers {CURRENT_SCHEMA_VERSION}"
            )
        migrated = migration(migrated)
        version = migrated.get("schema_version")
        if isinstance(version, bool) or not isinstance(version, int):
            raise ConfigError("Migration de configuration invalide")
    return migrated


def validate_manifest(
    data: dict[str, Any], core_version: str = CORE_VERSION
) -> MachineManifest:
    document = migrate_manifest_document(_require_mapping(data, "machine.json"))
    _reject_unknown_keys(document, _MANIFEST_KEYS, "machine.json")

    machine_id = _require_string(document.get("machine_id"), "machine_id")
    if not _MACHINE_ID_RE.match(machine_id):
        raise ConfigError(
            "machine_id doit contenir uniquement des minuscules, chiffres "
            "et tirets (exemple : somab250)"
        )

    display_name = _require_string(document.get("display_name"), "display_name")
    manufacturer = _require_string(document.get("manufacturer"), "manufacturer")
    model = _require_string(document.get("model"), "model")

    controller = _require_mapping(document.get("controller"), "controller")
    _reject_unknown_keys(controller, _CONTROLLER_KEYS, "controller")
    controller_manufacturer = _require_string(
        controller.get("manufacturer"), "controller.manufacturer"
    )
    controller_model = _require_string(
        controller.get("model"), "controller.model"
    )

    profile_version = _require_string(
        document.get("profile_version"), "profile_version"
    )
    minimum_core_version = _require_string(
        document.get("minimum_core_version"), "minimum_core_version"
    )
    try:
        parse_version(profile_version, "profile_version")
        parse_version(minimum_core_version, "minimum_core_version")
        core_tuple = parse_version(core_version, "version du Core")
        minimum_tuple = parse_version(minimum_core_version, "minimum_core_version")
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    if core_tuple < minimum_tuple:
        raise ConfigError(
            f"Configuration incompatible : elle exige OpenDNC >= "
            f"{minimum_core_version}, version installée {core_version}"
        )

    license_name = document.get("license", "Non spécifiée")
    if not isinstance(license_name, str) or not license_name.strip():
        raise ConfigError("license doit être une chaîne non vide")
    license_name = license_name.strip()

    branding_logo: str | None = None
    if "branding" in document:
        branding = _require_mapping(document["branding"], "branding")
        _reject_unknown_keys(branding, _BRANDING_KEYS, "branding")
        if "logo" in branding:
            raw_logo = _require_string(branding["logo"], "branding.logo")
            logo = raw_logo.replace("\\", "/")
            parts = logo.split("/")
            if (
                logo.startswith("/")
                or _WINDOWS_DRIVE_RE.match(logo)
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise ConfigError(
                    "branding.logo doit être un chemin relatif au dossier assets"
                )
            branding_logo = "/".join(parts)

    modules_raw = document.get("modules", [])
    if not isinstance(modules_raw, list):
        raise ConfigError("modules doit être une liste de noms de modules")
    modules: list[str] = []
    for item in modules_raw:
        name = _require_string(item, "modules[]")
        if name not in modules:
            modules.append(name)

    return MachineManifest(
        schema_version=document["schema_version"],
        machine_id=machine_id,
        display_name=display_name,
        manufacturer=manufacturer,
        model=model,
        controller=ControllerInfo(
            manufacturer=controller_manufacturer, model=controller_model
        ),
        profile_version=profile_version,
        minimum_core_version=minimum_core_version,
        license=license_name,
        branding_logo=branding_logo,
        modules=tuple(modules),
    )


def validate_defaults(data: dict[str, Any]) -> DefaultsConfig:
    document = _require_mapping(data, "defaults.json")
    _reject_unknown_keys(document, _DEFAULTS_KEYS, "defaults.json")

    nas = _require_mapping(document.get("nas"), "nas")
    _reject_unknown_keys(nas, _NAS_KEYS, "nas")
    nas_settings = NasSettings(
        program_path=validate_nas_path(nas.get("program_path"))
    )

    programs = _require_mapping(document.get("programs"), "programs")
    _reject_unknown_keys(programs, _PROGRAMS_KEYS, "programs")
    programs_settings = ProgramsSettings(
        extensions=normalize_extensions(programs.get("extensions"))
    )

    storage = _require_mapping(document.get("storage"), "storage")
    _reject_unknown_keys(storage, _STORAGE_KEYS, "storage")
    storage_settings = StorageSettings(
        directory=validate_storage_directory(storage.get("directory"))
    )

    ui_settings = UiSettings()
    if "ui" in document:
        ui = _require_mapping(document["ui"], "ui")
        _reject_unknown_keys(ui, _UI_KEYS, "ui")
        if "font_size" in ui:
            ui_settings = UiSettings(font_size=validate_font_size(ui["font_size"]))

    return DefaultsConfig(
        nas=nas_settings,
        programs=programs_settings,
        storage=storage_settings,
        ui=ui_settings,
    )


def validate_features(data: dict[str, Any]) -> FeaturesConfig:
    document = _require_mapping(data, "features.json")
    unknown = sorted(set(document) - KNOWN_FEATURES)
    if unknown:
        raise ConfigError(
            f"features.json contient des fonctionnalités inconnues : "
            f"{', '.join(unknown)}"
        )
    missing = sorted(KNOWN_FEATURES - set(document))
    if missing:
        raise ConfigError(
            f"features.json doit déclarer explicitement toutes les fonctionnalités "
            f"connues ; absentes : {', '.join(missing)}"
        )
    enabled: dict[str, bool] = {}
    for name in sorted(KNOWN_FEATURES):
        value = document[name]
        if type(value) is not bool:
            raise ConfigError(f"features.json : {name} doit être un booléen")
        enabled[name] = value

    for name in sorted(RESERVED_FEATURES):
        if enabled[name]:
            raise ConfigError(
                f"La fonctionnalité {name} n'est pas implémentée dans cette "
                "version d'OpenDNC et ne peut pas être activée"
            )

    for feature, dependencies in FEATURE_DEPENDENCIES.items():
        if not enabled.get(feature, False):
            continue
        for dependency in dependencies:
            if not enabled.get(dependency, False):
                raise ConfigError(
                    f"La fonctionnalité {feature} exige la fonctionnalité "
                    f"{dependency}"
                )
    return FeaturesConfig(enabled=enabled)


def validate_profile_documents(
    manifest: dict[str, Any],
    defaults: dict[str, Any],
    features: dict[str, Any],
    core_version: str = CORE_VERSION,
) -> MachineProfile:
    return MachineProfile(
        manifest=validate_manifest(manifest, core_version),
        defaults=validate_defaults(defaults),
        features=validate_features(features),
    )


def load_profile(
    config_dir: Path, core_version: str = CORE_VERSION
) -> MachineProfile:
    manifest = read_json_object(config_dir / "machine.json", "machine.json")
    defaults = read_json_object(config_dir / "defaults.json", "defaults.json")
    features = read_json_object(config_dir / "features.json", "features.json")
    return validate_profile_documents(
        manifest, defaults, features, core_version=core_version
    )
