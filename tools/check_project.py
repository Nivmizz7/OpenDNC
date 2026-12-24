#!/usr/bin/env python3
"""Vérifications de cohérence du dépôt OpenDNC."""

from __future__ import annotations

import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from opendnc.config.models import parse_version  # noqa: E402
from opendnc.config.profile import load_profile  # noqa: E402
from opendnc.core.errors import ConfigError  # noqa: E402
from opendnc.version import __version__  # noqa: E402

REQUIRED_FILES = (
    "README.md",
    "pyproject.toml",
    "requirements.txt",
    "requirements-dev.txt",
    "config/machine.json",
    "config/defaults.json",
    "config/features.json",
    "assets/logo.svg",
    "assets/app.ico",
    "packaging/OpenDNC.spec",
    "packaging/installer.iss",
    "packaging/entrypoint.py",
    "tools/validate_profile.py",
    "tools/build_installer.py",
    "docs/ARCHITECTURE.md",
    "docs/DEVELOPER.md",
    "docs/MACHINE.md",
    "docs/COMMUNICATION.md",
    "docs/RELEASE.md",
    ".github/workflows/tests.yml",
    ".github/workflows/build-windows.yml",
    ".github/workflows/release.yml",
)


def main() -> int:
    errors: list[str] = []

    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pyproject_version = pyproject["project"]["version"]
    if pyproject_version != __version__:
        errors.append(
            f"Version incohérente : pyproject.toml={pyproject_version}, "
            f"src/opendnc/version.py={__version__}"
        )

    try:
        profile = load_profile(ROOT / "config", core_version=__version__)
    except ConfigError as exc:
        errors.append(f"Profil machine invalide : {exc}")
    else:
        if parse_version(profile.manifest.minimum_core_version) > parse_version(
            __version__
        ):
            errors.append("minimum_core_version dépasse la version du Core")
        if profile.features.is_enabled("serial_transfer"):
            errors.append("serial_transfer ne doit pas être activé")
        if profile.features.is_enabled("drip_feed"):
            errors.append("drip_feed ne doit pas être activé")

    for relative in REQUIRED_FILES:
        if not (ROOT / relative).is_file():
            errors.append(f"Fichier manquant : {relative}")

    if errors:
        for error in errors:
            print(f"ERREUR : {error}", file=sys.stderr)
        return 1
    print(f"Projet cohérent — OpenDNC {__version__}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
