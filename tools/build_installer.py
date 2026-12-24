#!/usr/bin/env python3
"""Compilation locale de l'application et de l'installateur Windows OpenDNC.

Le script n'utilise que les fichiers présents dans le dépôt courant :
aucune version n'est récupérée automatiquement.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _entry in (ROOT / "src", ROOT):
    if str(_entry) not in sys.path:
        sys.path.insert(0, str(_entry))

from opendnc.config.profile import load_profile  # noqa: E402
from opendnc.version import __version__ as CORE_VERSION  # noqa: E402
from tools.build_metadata import (  # noqa: E402
    create_build_info,
    distribution_names,
    stable_app_id,
    user_data_dir_constant,
    write_build_info,
)


class BuildError(RuntimeError):
    """Erreur de compilation."""


def find_iscc(explicit: str | None = None) -> Path:
    candidates: list[str] = []
    if explicit:
        candidates.append(explicit)
    env_value = os.environ.get("ISCC")
    if env_value:
        candidates.append(env_value)
    located = shutil.which("iscc") or shutil.which("ISCC")
    if located:
        candidates.append(located)
    if sys.platform == "win32":
        for base in (
            os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"),
            os.environ.get("ProgramFiles", r"C:\Program Files"),
        ):
            candidates.append(str(Path(base) / "Inno Setup 6" / "ISCC.exe"))
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return path
    raise BuildError(
        "Inno Setup (ISCC.exe) est introuvable. Installez Inno Setup 6 ou "
        "indiquez son chemin avec --iscc ou la variable ISCC."
    )


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build(
    *,
    root: Path = ROOT,
    config_dir: Path | None = None,
    build_number: str | None = None,
    core_commit: str | None = None,
    profile_commit: str | None = None,
    build_date: str | None = None,
    metadata_only: bool = False,
    iscc: str | None = None,
) -> dict[str, str]:
    root = Path(root).resolve()
    config_dir = Path(config_dir) if config_dir else root / "config"
    profile = load_profile(config_dir, core_version=CORE_VERSION)
    manifest = profile.manifest
    names = distribution_names(manifest, CORE_VERSION)
    build_info = create_build_info(
        config_dir,
        core_version=CORE_VERSION,
        core_commit=core_commit,
        profile_commit=profile_commit,
        build_number=build_number,
        build_date=build_date,
    )

    build_dir = root / "build"
    build_info_path = build_dir / "build_info.json"
    write_build_info(build_info_path, build_info)
    plan = {
        "core_version": CORE_VERSION,
        "profile_version": manifest.profile_version,
        "machine_id": manifest.machine_id,
        "product_name": names.product_name,
        "exe_name": names.exe_name,
        "installer_name": names.installer_name,
        "build_info": str(build_info_path),
    }
    if metadata_only:
        return plan

    if sys.platform != "win32":
        raise BuildError(
            "La génération de l'exécutable et de l'installateur Windows "
            "nécessite un environnement Windows (PyInstaller + Inno Setup)."
        )

    dist_root = build_dir / "dist"
    work_dir = build_dir / "work"
    installer_dir = build_dir / "installer"
    for directory in (dist_root, work_dir):
        if directory.exists():
            shutil.rmtree(directory)
    installer_dir.mkdir(parents=True, exist_ok=True)

    spec_path = root / "packaging" / "OpenDNC.spec"
    env = os.environ.copy()
    env["OPENDNC_EXE_NAME"] = names.exe_name
    env["OPENDNC_BUILD_INFO"] = str(build_info_path)
    try:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "PyInstaller",
                "--noconfirm",
                "--clean",
                "--distpath",
                str(dist_root),
                "--workpath",
                str(work_dir),
                str(spec_path),
            ],
            cwd=root,
            env=env,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise BuildError(f"Échec de PyInstaller : {exc}") from exc

    dist_dir = dist_root / names.dist_dir_name
    if not (dist_dir / names.exe_name).is_file():
        raise BuildError(
            f"Exécutable attendu introuvable après compilation : "
            f"{dist_dir / names.exe_name}"
        )

    iscc_path = find_iscc(iscc)
    icon_path = root / "assets" / "app.ico"
    defines = {
        "AppId": stable_app_id(manifest.machine_id),
        "AppName": names.product_name,
        "AppVersion": CORE_VERSION,
        "MachineId": manifest.machine_id,
        "MachineDisplayName": manifest.display_name,
        "ExeName": names.exe_name,
        "DistDir": str(dist_dir),
        "OutputDir": str(installer_dir),
        "OutputBaseFilename": Path(names.installer_name).stem,
        "UserDataDir": user_data_dir_constant(profile.defaults.storage.directory),
        "IconFile": str(icon_path),
    }
    command = [str(iscc_path)]
    command.extend(f"/D{key}={value}" for key, value in defines.items())
    command.append(str(root / "packaging" / "installer.iss"))
    try:
        subprocess.run(command, cwd=root, env=env, check=True)
    except (OSError, subprocess.CalledProcessError) as exc:
        raise BuildError(f"Échec d'Inno Setup : {exc}") from exc

    installer_path = installer_dir / names.installer_name
    if not installer_path.is_file():
        raise BuildError(f"Installateur introuvable après compilation : {installer_path}")
    digest = _sha256_file(installer_path)
    checksum_path = installer_dir / f"{names.installer_name}.sha256"
    checksum_path.write_text(f"{digest}  {names.installer_name}\n", encoding="utf-8")
    shutil.copy2(build_info_path, installer_dir / "build_info.json")
    plan.update(
        {
            "installer": str(installer_path),
            "checksum": str(checksum_path),
            "sha256": digest,
        }
    )
    return plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compiler OpenDNC et générer l'installateur Windows."
    )
    parser.add_argument("--config-dir", type=Path, default=None)
    parser.add_argument("--build-number", default=None)
    parser.add_argument("--core-commit", default=None)
    parser.add_argument("--profile-commit", default=None)
    parser.add_argument("--build-date", default=None)
    parser.add_argument("--iscc", default=None)
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="Générer uniquement build_info.json sans compiler",
    )
    args = parser.parse_args(argv)
    try:
        result = build(
            config_dir=args.config_dir,
            build_number=args.build_number,
            core_commit=args.core_commit,
            profile_commit=args.profile_commit,
            build_date=args.build_date,
            metadata_only=args.metadata_only,
            iscc=args.iscc,
        )
    except Exception as exc:
        print(f"Erreur de compilation : {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
