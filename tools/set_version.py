#!/usr/bin/env python3
"""Met à jour la version du logiciel dans version.py et pyproject.toml."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from opendnc.config.models import parse_version  # noqa: E402
from opendnc.core.fs import atomic_write_text  # noqa: E402


def normalize_version(value: str) -> str:
    normalized = value.strip()
    if normalized.startswith("v"):
        normalized = normalized[1:]
    parse_version(normalized, "version")
    return normalized


def set_version(root: Path, version: str) -> str:
    normalized = normalize_version(version)
    version_path = root / "src" / "opendnc" / "version.py"
    version_text = version_path.read_text(encoding="utf-8")
    updated, count = re.subn(
        r'(?m)^__version__\s*=\s*["\'][^"\']*["\']',
        f'__version__ = "{normalized}"',
        version_text,
        count=1,
    )
    if count != 1:
        raise ValueError(f"Ligne __version__ introuvable dans {version_path}")

    pyproject_path = root / "pyproject.toml"
    pyproject_lines = pyproject_path.read_text(encoding="utf-8").splitlines(
        keepends=True
    )
    in_project = False
    replaced = False
    for index, line in enumerate(pyproject_lines):
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            in_project = stripped == "[project]"
            continue
        if in_project and re.match(r"^version\s*=", stripped):
            pyproject_lines[index] = re.sub(
                r'(=\s*")[^"]*(")',
                rf"\g<1>{normalized}\g<2>",
                line,
                count=1,
            )
            replaced = True
            break
    if not replaced:
        raise ValueError(f"Champ project.version introuvable dans {pyproject_path}")

    atomic_write_text(version_path, updated)
    atomic_write_text(pyproject_path, "".join(pyproject_lines))
    return normalized


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Mettre à jour la version OpenDNC dans le dépôt."
    )
    parser.add_argument("--version", required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args(argv)
    try:
        version = set_version(args.root, args.version)
    except (OSError, ValueError) as exc:
        print(f"Version invalide : {exc}", file=sys.stderr)
        return 1
    print(f"Version mise à jour : {version}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
