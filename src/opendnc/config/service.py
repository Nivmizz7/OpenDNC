"""Service de configuration : valeurs livrées, surcharges locales et chemins."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from ..core.errors import ConfigError
from .models import EffectiveSettings, MachineProfile
from .overrides import (
    OverridesData,
    apply_overrides,
    load_overrides,
    save_overrides,
    validate_override_value,
)
from .paths import AppPaths, default_resource_root
from .profile import load_profile

LOGGER = logging.getLogger(__name__)


class ConfigService:
    def __init__(
        self,
        profile: MachineProfile,
        paths: AppPaths,
        overrides: OverridesData | None = None,
    ) -> None:
        self.profile = profile
        self.paths = paths
        self._overrides = overrides or OverridesData()
        self.paths.ensure_data_dirs()

    @classmethod
    def load(
        cls,
        *,
        resource_root: Path | None = None,
        home: Path | None = None,
    ) -> "ConfigService":
        root = Path(resource_root) if resource_root else default_resource_root()
        profile = load_profile(root / "config")
        paths = AppPaths.from_home(
            home if home is not None else Path.home(),
            profile.defaults.storage.directory,
            root,
        )
        paths.ensure_data_dirs()
        overrides = load_overrides(paths.overrides_file, paths.backups_dir)
        return cls(profile=profile, paths=paths, overrides=overrides)

    @property
    def manifest(self):
        return self.profile.manifest

    @property
    def settings(self) -> EffectiveSettings:
        return apply_overrides(self.profile.defaults, self._overrides.values)

    @property
    def overrides(self) -> dict[str, Any]:
        return dict(self._overrides.values)

    def is_overridden(self, key: str) -> bool:
        return key in self._overrides.values

    def is_feature_enabled(self, name: str) -> bool:
        return self.profile.features.is_enabled(name)

    def set_override(self, key: str, value: Any) -> None:
        normalized = validate_override_value(key, value)
        values = dict(self._overrides.values)
        values[key] = normalized
        try:
            save_overrides(self.paths.overrides_file, values)
        except OSError as exc:
            raise ConfigError(
                f"Impossible d'enregistrer les paramètres locaux : {exc}"
            ) from exc
        self._overrides = OverridesData(values=values)
        LOGGER.info("Surcharge locale enregistrée : %s", key)

    def reset_override(self, key: str) -> bool:
        if key not in self._overrides.values:
            return False
        values = dict(self._overrides.values)
        values.pop(key)
        try:
            save_overrides(self.paths.overrides_file, values)
        except OSError as exc:
            raise ConfigError(
                f"Impossible de réinitialiser le paramètre local : {exc}"
            ) from exc
        self._overrides = OverridesData(values=values)
        LOGGER.info("Surcharge locale réinitialisée : %s", key)
        return True

    def reset_all_overrides(self) -> None:
        try:
            save_overrides(self.paths.overrides_file, {})
        except OSError as exc:
            raise ConfigError(
                f"Impossible de réinitialiser les paramètres locaux : {exc}"
            ) from exc
        self._overrides = OverridesData()
        LOGGER.info("Toutes les surcharges locales ont été réinitialisées")

    def reload_overrides(self) -> None:
        self._overrides = load_overrides(
            self.paths.overrides_file, self.paths.backups_dir
        )
