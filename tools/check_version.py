#!/usr/bin/env python3
"""Vérification du tag de release par rapport à la version du dépôt."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from opendnc.config.profile import load_profile  # noqa: E402
from opendnc.core.errors import ConfigError  # noqa: E402
from opendnc.version import __version__  # noqa: E402

_TAG_RE = re.compile(r"^v(\d+\.\d+\.\d+)$")


def version_from_tag(tag: str) -> str | None:
    match = _TAG_RE.match(tag.strip())
    return match.group(1) if match else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", required=True, help="Tag Git, par exemple v1.0.0")
    parser.add_argument("--config-dir", type=Path, default=ROOT / "config")
    args = parser.parse_args(argv)

    tag_version = version_from_tag(args.tag)
    if tag_version is None:
        print(
            f"Tag invalide : {args.tag!r} (format attendu : vMAJEUR.MINEUR.CORRECTIF)",
            file=sys.stderr,
        )
        return 1
    if tag_version != __version__:
        print(
            f"Le tag {args.tag} ne correspond pas à la version du logiciel "
            f"{__version__}",
            file=sys.stderr,
        )
        return 1
    try:
        profile = load_profile(args.config_dir, core_version=__version__)
    except (ConfigError, OSError) as exc:
        print(f"Profil invalide : {exc}", file=sys.stderr)
        return 1
    print(
        f"Tag {args.tag} valide — Core {__version__}, "
        f"profil machine {profile.manifest.profile_version}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
