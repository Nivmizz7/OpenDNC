#!/usr/bin/env python3
"""Validation du profil machine d'un dépôt OpenDNC."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from opendnc.config.profile import load_profile  # noqa: E402
from opendnc.core.errors import ConfigError  # noqa: E402
from opendnc.version import __version__  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Valider la configuration machine OpenDNC."
    )
    parser.add_argument(
        "--config-dir",
        type=Path,
        default=ROOT / "config",
        help="Dossier contenant machine.json, defaults.json et features.json",
    )
    parser.add_argument(
        "--core-version",
        default=__version__,
        help="Version du Core avec laquelle vérifier la compatibilité",
    )
    args = parser.parse_args(argv)
    try:
        profile = load_profile(args.config_dir, core_version=args.core_version)
    except (ConfigError, OSError) as exc:
        print(f"Profil invalide : {exc}", file=sys.stderr)
        return 1

    manifest = profile.manifest
    print("Profil valide")
    print(f"  Machine        : {manifest.display_name} ({manifest.machine_id})")
    print(f"  Constructeur   : {manifest.manufacturer} {manifest.model}")
    print(
        "  Commande       : "
        f"{manifest.controller.manufacturer} {manifest.controller.model}"
    )
    print(f"  Profil         : {manifest.profile_version}")
    print(f"  Core minimum   : {manifest.minimum_core_version}")
    print(f"  Schéma         : {manifest.schema_version}")
    print(
        "  Fonctionnalités: "
        + ", ".join(
            f"{name}={'oui' if enabled else 'non'}"
            for name, enabled in sorted(profile.features.enabled.items())
        )
    )
    print(f"  Chemin NAS     : {profile.defaults.nas.program_path}")
    print(
        "  Extensions     : "
        + ", ".join(profile.defaults.programs.extensions)
    )
    print(f"  Données        : {profile.defaults.storage.directory}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
