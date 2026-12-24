"""Génération des métadonnées de build OpenDNC."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from opendnc.config.models import (  # noqa: E402
    BuildInfo,
    MachineManifest,
    distribution_slug,
)
from opendnc.config.profile import load_profile  # noqa: E402
from opendnc.core.fs import atomic_write_json  # noqa: E402
from opendnc.version import __version__ as CORE_VERSION  # noqa: E402


@dataclass(frozen=True)
class DistributionNames:
    slug: str
    product_name: str
    exe_name: str
    dist_dir_name: str
    installer_name: str


def distribution_names(manifest: MachineManifest, core_version: str) -> DistributionNames:
    slug = distribution_slug(manifest.machine_id)
    product_name = f"OpenDNC-{slug}"
    return DistributionNames(
        slug=slug,
        product_name=product_name,
        exe_name=f"{product_name}.exe",
        dist_dir_name=product_name,
        installer_name=f"OpenDNC-Setup-{slug}-{core_version}.exe",
    )


def stable_app_id(machine_id: str) -> str:
    return str(
        uuid.uuid5(uuid.NAMESPACE_URL, f"https://opendnc.local/install/{machine_id}")
    ).upper()


def user_data_dir_constant(storage_directory: str) -> str:
    parts = storage_directory.replace("\\", "/").split("/")
    if parts[0].casefold() == "documents":
        suffix = "\\".join(parts[1:])
        return "{userdocs}\\" + suffix if suffix else "{userdocs}"
    return "{%USERPROFILE}\\" + "\\".join(parts)


def current_git_commit(repo_root: Path = ROOT) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=repo_root,
            capture_output=True,
            text=True,
            check=True,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return "inconnu"
    commit = result.stdout.strip()
    return commit or "inconnu"


def create_build_info(
    config_dir: Path,
    *,
    core_version: str = CORE_VERSION,
    core_commit: str | None = None,
    profile_commit: str | None = None,
    build_number: str | None = None,
    build_date: str | None = None,
) -> BuildInfo:
    profile = load_profile(config_dir, core_version=core_version)
    manifest = profile.manifest
    now = datetime.now(timezone.utc)
    commit = core_commit or os.environ.get("GITHUB_SHA") or current_git_commit()
    profile_commit_value = profile_commit or os.environ.get("GITHUB_SHA") or commit
    return BuildInfo(
        core_version=core_version,
        core_commit=commit,
        machine_id=manifest.machine_id,
        profile_version=manifest.profile_version,
        profile_commit=profile_commit_value,
        schema_version=manifest.schema_version,
        build_date=build_date or now.isoformat(timespec="seconds"),
        build_number=build_number
        or os.environ.get("GITHUB_RUN_NUMBER")
        or "dev",
        modules=manifest.modules,
        license=manifest.license,
    )


def write_build_info(path: Path, info: BuildInfo) -> None:
    atomic_write_json(path, info.to_dict())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Générer build_info.json")
    parser.add_argument("--config-dir", type=Path, default=ROOT / "config")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "build_info.json")
    parser.add_argument("--core-version", default=CORE_VERSION)
    parser.add_argument("--core-commit", default=None)
    parser.add_argument("--profile-commit", default=None)
    parser.add_argument("--build-number", default=None)
    parser.add_argument("--build-date", default=None)
    args = parser.parse_args(argv)
    info = create_build_info(
        args.config_dir,
        core_version=args.core_version,
        core_commit=args.core_commit,
        profile_commit=args.profile_commit,
        build_number=args.build_number,
        build_date=args.build_date,
    )
    write_build_info(args.output, info)
    print(json.dumps(info.to_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
