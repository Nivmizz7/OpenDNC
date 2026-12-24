from __future__ import annotations

import contextlib
import io
import json
import tempfile
import tomllib
import unittest
from pathlib import Path

from opendnc.config.profile import validate_manifest
from opendnc.core.build_info import load_build_info
from opendnc.core.errors import ConfigError
from opendnc.version import __version__ as CORE_VERSION
from tests.helpers import (
    base_features,
    base_manifest,
    write_profile,
)
from tools import set_version as set_version_tool
from tools import validate_profile
from tools.build_installer import BuildError, build
from tools.build_metadata import (
    create_build_info,
    distribution_names,
    stable_app_id,
    user_data_dir_constant,
    write_build_info,
)

ROOT = Path(__file__).resolve().parents[1]


class BuildMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)

    def test_distribution_names_keep_core_and_profile_versions_distinct(self) -> None:
        manifest = validate_manifest(base_manifest())
        names = distribution_names(manifest, "1.2.0")
        self.assertEqual(names.slug, "SOMAB250")
        self.assertEqual(names.product_name, "OpenDNC-SOMAB250")
        self.assertEqual(names.exe_name, "OpenDNC-SOMAB250.exe")
        self.assertEqual(
            names.installer_name, "OpenDNC-Setup-SOMAB250-1.2.0.exe"
        )
        self.assertEqual(manifest.profile_version, "1.0.0")

    def test_stable_app_id_is_deterministic_and_distinct(self) -> None:
        first = stable_app_id("somab250")
        second = stable_app_id("somab250")
        other = stable_app_id("machine02")
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)
        self.assertEqual(len(first), 36)
        self.assertEqual(first, first.upper())

    def test_user_data_dir_constant(self) -> None:
        self.assertEqual(
            user_data_dir_constant("Documents/OpenDNC"), r"{userdocs}\OpenDNC"
        )
        self.assertEqual(
            user_data_dir_constant("Documents/Atelier/OpenDNC"),
            r"{userdocs}\Atelier\OpenDNC",
        )
        self.assertEqual(
            user_data_dir_constant("Atelier/OpenDNC"),
            r"{%USERPROFILE}\Atelier\OpenDNC",
        )

    def test_build_info_contains_exact_components(self) -> None:
        config_dir = write_profile(self.tmp / "resource")
        info = create_build_info(
            config_dir,
            core_version="1.2.0",
            core_commit="abc123",
            profile_commit="def456",
            build_number="42",
            build_date="2026-01-02T03:04:05+00:00",
        )
        self.assertEqual(info.core_version, "1.2.0")
        self.assertEqual(info.profile_version, "1.0.0")
        self.assertEqual(info.core_commit, "abc123")
        self.assertEqual(info.profile_commit, "def456")
        self.assertEqual(info.machine_id, "somab250")
        self.assertEqual(info.schema_version, 1)
        self.assertEqual(info.build_number, "42")
        self.assertEqual(info.build_date, "2026-01-02T03:04:05+00:00")

        output = self.tmp / "resource" / "build_info.json"
        write_build_info(output, info)
        loaded = load_build_info(self.tmp / "resource", validate_manifest(base_manifest()))
        self.assertEqual(loaded.to_dict(), info.to_dict())

    def test_metadata_only_build_writes_build_info(self) -> None:
        root = self.tmp / "repo"
        write_profile(root)
        result = build(
            root=root,
            config_dir=root / "config",
            build_number="7",
            core_commit="aaa",
            profile_commit="bbb",
            build_date="2026-05-06T07:08:09+00:00",
            metadata_only=True,
        )
        self.assertEqual(result["machine_id"], "somab250")
        self.assertEqual(result["core_version"], CORE_VERSION)
        self.assertEqual(result["profile_version"], "1.0.0")
        self.assertEqual(result["installer_name"], f"OpenDNC-Setup-SOMAB250-{CORE_VERSION}.exe")
        payload = json.loads((root / "build" / "build_info.json").read_text("utf-8"))
        self.assertEqual(payload["core_commit"], "aaa")
        self.assertEqual(payload["profile_commit"], "bbb")
        self.assertEqual(payload["build_number"], "7")
        self.assertEqual(payload["machine_id"], "somab250")

    def test_incompatible_profile_refuses_build(self) -> None:
        root = self.tmp / "repo"
        manifest = base_manifest()
        manifest["minimum_core_version"] = "99.0.0"
        write_profile(root, manifest=manifest)
        with self.assertRaises(ConfigError):
            build(root=root, config_dir=root / "config", metadata_only=True)

    def test_non_windows_full_build_is_refused(self) -> None:
        root = self.tmp / "repo"
        write_profile(root)
        if __import__("sys").platform != "win32":
            with self.assertRaises(BuildError):
                build(root=root, config_dir=root / "config")

    def test_validate_profile_cli(self) -> None:
        root = self.tmp / "repo"
        config_dir = write_profile(root)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = validate_profile.main(["--config-dir", str(config_dir)])
        self.assertEqual(code, 0)
        self.assertIn("Profil valide", output.getvalue())
        self.assertIn("SOMAB 250", output.getvalue())

        manifest = base_manifest()
        manifest["minimum_core_version"] = "99.0.0"
        write_profile(root, manifest=manifest)
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            code = validate_profile.main(["--config-dir", str(config_dir)])
        self.assertEqual(code, 1)
        self.assertIn("Profil invalide", errors.getvalue())

    def test_set_version_updates_version_file_and_pyproject(self) -> None:
        root = self.tmp / "versioned"
        package = root / "src" / "opendnc"
        package.mkdir(parents=True)
        version_path = package / "version.py"
        version_path.write_text(
            '__version__ = "0.1.0"\nAPP_NAME = "OpenDNC"\n', encoding="utf-8"
        )
        pyproject_path = root / "pyproject.toml"
        pyproject_path.write_text(
            '[project]\nname = "opendnc"\nversion = "0.1.0"\n\n'
            '[tool.other]\nversion = "9.9.9"\n',
            encoding="utf-8",
        )
        self.assertEqual(set_version_tool.set_version(root, "v1.2.3"), "1.2.3")
        self.assertIn('__version__ = "1.2.3"', version_path.read_text("utf-8"))
        pyproject = tomllib.loads(pyproject_path.read_text("utf-8"))
        self.assertEqual(pyproject["project"]["version"], "1.2.3")
        self.assertEqual(pyproject["tool"]["other"]["version"], "9.9.9")
        with self.assertRaises(ValueError):
            set_version_tool.set_version(root, "1.2")

    def test_project_metadata_consistency(self) -> None:
        pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
        self.assertEqual(pyproject["project"]["version"], CORE_VERSION)
        self.assertGreaterEqual(
            pyproject["project"]["requires-python"], "3.12"
        )
        self.assertTrue((ROOT / "packaging" / "OpenDNC.spec").is_file())
        self.assertTrue((ROOT / "packaging" / "installer.iss").is_file())
        self.assertTrue((ROOT / "assets" / "app.ico").is_file())
        self.assertTrue((ROOT / "assets" / "logo.svg").is_file())

    def test_installer_script_preserves_data_by_default(self) -> None:
        installer = (ROOT / "packaging" / "installer.iss").read_text("utf-8")
        self.assertIn("UserDataDir", installer)
        self.assertIn("MB_DEFBUTTON2", installer)
        self.assertIn("DelTree(DataDir", installer)
        self.assertIn("recursesubdirs", installer)
        self.assertIn("CloseApplications=yes", installer)


if __name__ == "__main__":
    unittest.main()
