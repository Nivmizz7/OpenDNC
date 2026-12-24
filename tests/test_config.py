from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from opendnc.config import profile as profile_module
from opendnc.config.models import CURRENT_OVERRIDES_SCHEMA_VERSION
from opendnc.config.overrides import load_overrides
from opendnc.config.profile import (
    load_profile,
    validate_defaults,
    validate_features,
    validate_manifest,
    validate_profile_documents,
)
from opendnc.config.service import ConfigService
from opendnc.core.errors import ConfigError
from tests.helpers import (
    base_defaults,
    base_features,
    base_manifest,
    make_config_service,
    write_json,
    write_profile,
)

ROOT = Path(__file__).resolve().parents[1]


class ConfigValidationTests(unittest.TestCase):
    def test_repository_profile_is_valid(self) -> None:
        profile = load_profile(ROOT / "config")
        self.assertEqual(profile.manifest.machine_id, "generic")
        self.assertFalse(profile.features.enabled["serial_transfer"])
        self.assertFalse(profile.features.enabled["drip_feed"])
        self.assertIn(".ISO", profile.defaults.programs.extensions)

    def test_manifest_rejects_incompatible_core_version(self) -> None:
        manifest = base_manifest()
        manifest["minimum_core_version"] = "9.0.0"
        with self.assertRaises(ConfigError) as context:
            validate_manifest(manifest, core_version="1.0.0")
        self.assertIn("incompatible", str(context.exception).lower())
        self.assertIn("9.0.0", str(context.exception))

    def test_manifest_rejects_future_schema(self) -> None:
        manifest = base_manifest()
        manifest["schema_version"] = 99
        with self.assertRaises(ConfigError) as context:
            validate_manifest(manifest)
        self.assertIn("trop récente", str(context.exception))

    def test_manifest_rejects_invalid_identity_and_versions(self) -> None:
        for field, value in (
            ("machine_id", "SOMAB 250"),
            ("display_name", ""),
            ("profile_version", "1.0"),
            ("minimum_core_version", "v1.0.0"),
        ):
            manifest = base_manifest()
            manifest[field] = value
            with self.subTest(field=field), self.assertRaises(ConfigError):
                validate_manifest(manifest)

    def test_manifest_unknown_key_and_bad_logo_rejected(self) -> None:
        manifest = base_manifest()
        manifest["inconnu"] = True
        with self.assertRaises(ConfigError):
            validate_manifest(manifest)
        manifest = base_manifest()
        manifest["branding"] = {"logo": "../secret.svg"}
        with self.assertRaises(ConfigError):
            validate_manifest(manifest)
        for logo in ("C:/secret.svg", "/secret.svg", "sous/../../secret.svg"):
            manifest = base_manifest()
            manifest["branding"] = {"logo": logo}
            with self.subTest(logo=logo), self.assertRaises(ConfigError):
                validate_manifest(manifest)

    def test_manifest_migration_framework(self) -> None:
        original = dict(profile_module.MANIFEST_MIGRATIONS)

        def migrate_v0(document: dict) -> dict:
            migrated = dict(document)
            migrated["schema_version"] = 1
            migrated["license"] = "Migrée"
            return migrated

        try:
            profile_module.MANIFEST_MIGRATIONS[0] = migrate_v0
            manifest = base_manifest()
            manifest["schema_version"] = 0
            result = validate_manifest(manifest)
            self.assertEqual(result.license, "Migrée")
            self.assertEqual(result.schema_version, 1)
        finally:
            profile_module.MANIFEST_MIGRATIONS.clear()
            profile_module.MANIFEST_MIGRATIONS.update(original)

    def test_manifest_missing_migration_is_explicit(self) -> None:
        manifest = base_manifest()
        manifest["schema_version"] = 0
        with self.assertRaises(ConfigError) as context:
            validate_manifest(manifest)
        self.assertIn("migration", str(context.exception).lower())

    def test_profile_rejects_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            config_dir = write_profile(Path(temp_dir))
            (config_dir / "machine.json").write_text("{invalide", encoding="utf-8")
            with self.assertRaises(ConfigError) as context:
                load_profile(config_dir)
            self.assertIn("JSON invalide", str(context.exception))

    def test_features_reserved_unknown_missing_and_dependencies(self) -> None:
        with self.assertRaises(ConfigError) as context:
            validate_features(base_features(serial_transfer=True))
        self.assertIn("pas implémentée", str(context.exception))

        with self.assertRaises(ConfigError):
            validate_features(base_features(drip_feed=True))

        features = base_features()
        features["nouvelle_fonction"] = True
        with self.assertRaises(ConfigError):
            validate_features(features)

        features = base_features()
        del features["iso_viewer"]
        with self.assertRaises(ConfigError):
            validate_features(features)

        with self.assertRaises(ConfigError):
            validate_features(base_features(local_program_storage=False))

        features = base_features()
        features["nas_support"] = "oui"
        with self.assertRaises(ConfigError):
            validate_features(features)

        valid = validate_features(
            base_features(
                program_browser=False,
                local_program_storage=False,
                iso_viewer=False,
                nas_support=False,
            )
        )
        self.assertFalse(valid.enabled["program_browser"])

    def test_defaults_validation(self) -> None:
        defaults = base_defaults()
        defaults["programs"]["extensions"] = ["NC"]
        with self.assertRaises(ConfigError):
            validate_defaults(defaults)

        defaults = base_defaults(extensions=[".NC", ".nc", ".ISO"])
        validated = validate_defaults(defaults)
        self.assertEqual(validated.programs.extensions, (".NC", ".ISO"))

        for directory in ("/tmp/OpenDNC", "../OpenDNC", "C:/OpenDNC", "Documents//OpenDNC"):
            defaults = base_defaults(directory=directory)
            with self.subTest(directory=directory), self.assertRaises(ConfigError):
                validate_defaults(defaults)

        defaults = base_defaults(font_size=40)
        with self.assertRaises(ConfigError):
            validate_defaults(defaults)

        defaults = base_defaults()
        defaults["nas"]["program_path"] = "   "
        with self.assertRaises(ConfigError):
            validate_defaults(defaults)

        defaults = base_defaults()
        defaults["supplement"] = {}
        with self.assertRaises(ConfigError):
            validate_defaults(defaults)

    def test_validate_profile_documents_combines_checks(self) -> None:
        profile = validate_profile_documents(
            base_manifest(), base_defaults(), base_features()
        )
        self.assertEqual(profile.manifest.machine_id, "somab250")


class ConfigServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)

    def test_initial_load_creates_user_tree(self) -> None:
        service = make_config_service(self.tmp)
        data_root = self.tmp / "home" / "Documents" / "OpenDNC"
        self.assertEqual(service.paths.data_root, data_root)
        for name in (
            "Programs",
            "History",
            "Logs",
            "Config",
            "Temp",
            "Backups",
        ):
            self.assertTrue((data_root / name).is_dir(), name)

    def test_local_overrides_precedence_persistence_and_reset(self) -> None:
        service = make_config_service(self.tmp)
        default_nas = str(self.tmp / "nas")
        self.assertEqual(service.settings.nas_program_path, default_nas)
        self.assertEqual(service.settings.font_size, 10)

        service.set_override("nas.program_path", r"\\NAS-LOCAL\PROG")
        service.set_override("programs.extensions", [".nc", ".ISO"])
        service.set_override("ui.font_size", 12)

        self.assertEqual(service.settings.nas_program_path, r"\\NAS-LOCAL\PROG")
        self.assertEqual(service.settings.extensions, (".NC", ".ISO"))
        self.assertEqual(service.settings.font_size, 12)
        self.assertTrue(service.is_overridden("ui.font_size"))

        payload = json.loads(service.paths.overrides_file.read_text(encoding="utf-8"))
        self.assertEqual(payload["schema_version"], CURRENT_OVERRIDES_SCHEMA_VERSION)
        self.assertEqual(payload["values"]["nas.program_path"], r"\\NAS-LOCAL\PROG")

        reloaded = ConfigService.load(
            resource_root=self.tmp / "resource", home=self.tmp / "home"
        )
        self.assertEqual(reloaded.settings.nas_program_path, r"\\NAS-LOCAL\PROG")
        self.assertEqual(reloaded.settings.extensions, (".NC", ".ISO"))

        self.assertTrue(reloaded.reset_override("nas.program_path"))
        self.assertEqual(reloaded.settings.nas_program_path, default_nas)
        self.assertEqual(reloaded.settings.extensions, (".NC", ".ISO"))
        self.assertFalse(reloaded.reset_override("nas.program_path"))

        reloaded.reset_all_overrides()
        self.assertEqual(reloaded.settings.extensions[0], ".TXT")
        self.assertEqual(reloaded.settings.font_size, 10)
        self.assertFalse(reloaded.is_overridden("nas.program_path"))

    def test_invalid_override_is_rejected_without_writing(self) -> None:
        service = make_config_service(self.tmp)
        for key, value in (
            ("nas.program_path", "   "),
            ("programs.extensions", ["NC"]),
            ("ui.font_size", 99),
            ("cle.inconnue", "valeur"),
        ):
            with self.subTest(key=key), self.assertRaises(ConfigError):
                service.set_override(key, value)
        self.assertEqual(service.overrides, {})
        self.assertFalse(service.paths.overrides_file.exists())

    def test_update_preserves_overrides_and_user_data(self) -> None:
        service = make_config_service(
            self.tmp,
            defaults=base_defaults(
                nas_path=r"\\NAS-V1\PROG", extensions=[".NC"], font_size=10
            ),
        )
        service.set_override("nas.program_path", r"\\NAS-POSTE\PROG")
        user_program = service.paths.programs_dir / "piece.NC"
        user_program.write_text("programme local", encoding="utf-8")
        history_file = service.paths.history_file
        history_file.write_text('{"event": "ancien"}\n', encoding="utf-8")
        log_file = service.paths.log_file
        log_file.write_text("ancien journal\n", encoding="utf-8")

        write_profile(
            self.tmp / "resource",
            defaults=base_defaults(
                nas_path=r"\\NAS-V2\PROG", extensions=[".ISO"], font_size=13
            ),
        )
        updated = ConfigService.load(
            resource_root=self.tmp / "resource", home=self.tmp / "home"
        )
        self.assertEqual(updated.settings.nas_program_path, r"\\NAS-POSTE\PROG")
        self.assertEqual(updated.settings.extensions, (".ISO",))
        self.assertEqual(updated.settings.font_size, 13)
        self.assertEqual(user_program.read_text(encoding="utf-8"), "programme local")
        self.assertIn("ancien", history_file.read_text(encoding="utf-8"))
        self.assertIn("ancien journal", log_file.read_text(encoding="utf-8"))

        updated.reset_override("nas.program_path")
        self.assertEqual(updated.settings.nas_program_path, r"\\NAS-V2\PROG")

    def test_legacy_overrides_are_migrated_with_backup(self) -> None:
        data_root = self.tmp / "home" / "Documents" / "OpenDNC"
        config_dir = data_root / "Config"
        backup_dir = data_root / "Backups"
        config_dir.mkdir(parents=True)
        overrides_file = config_dir / "overrides.json"
        legacy = {
            "nas.program_path": r"\\NAS-LEGACY\PROG",
            "ui.font_size": 11,
        }
        write_json(overrides_file, legacy)

        loaded = load_overrides(overrides_file, backup_dir)
        self.assertEqual(loaded.schema_version, CURRENT_OVERRIDES_SCHEMA_VERSION)
        self.assertEqual(loaded.values["nas.program_path"], r"\\NAS-LEGACY\PROG")
        self.assertEqual(loaded.values["ui.font_size"], 11)

        migrated_payload = json.loads(overrides_file.read_text(encoding="utf-8"))
        self.assertEqual(migrated_payload["schema_version"], 1)
        self.assertEqual(migrated_payload["values"], legacy)

        backups = sorted(backup_dir.glob("overrides-schema-v0-*.json"))
        self.assertEqual(len(backups), 1)
        self.assertEqual(
            json.loads(backups[0].read_text(encoding="utf-8")), legacy
        )

    def test_overrides_too_recent_or_corrupted_fail_explicitly(self) -> None:
        service = make_config_service(self.tmp)
        service.paths.overrides_file.write_text(
            '{"schema_version": 999, "values": {}}', encoding="utf-8"
        )
        with self.assertRaises(ConfigError):
            ConfigService.load(
                resource_root=self.tmp / "resource", home=self.tmp / "home"
            )
        service.paths.overrides_file.write_text(
            '{"schema_version": 1, "values": {"cle.inconnue": 1}}',
            encoding="utf-8",
        )
        with self.assertRaises(ConfigError):
            ConfigService.load(
                resource_root=self.tmp / "resource", home=self.tmp / "home"
            )

    def test_missing_config_file_raises_clean_error(self) -> None:
        write_profile(self.tmp / "resource")
        (self.tmp / "resource" / "config" / "features.json").unlink()
        with self.assertRaises(ConfigError) as context:
            ConfigService.load(
                resource_root=self.tmp / "resource", home=self.tmp / "home"
            )
        self.assertIn("features.json", str(context.exception))

    def test_update_with_storage_change_keeps_old_data_directory(self) -> None:
        service = make_config_service(self.tmp)
        old_root = service.paths.data_root
        marker = old_root / "Programs" / "marqueur.NC"
        marker.write_text("ok", encoding="utf-8")
        service.set_override("nas.program_path", r"\\NAS\POSTE")

        write_profile(
            self.tmp / "resource",
            defaults=base_defaults(directory="Documents/OpenDNC"),
        )
        updated = ConfigService.load(
            resource_root=self.tmp / "resource", home=self.tmp / "home"
        )
        self.assertEqual(updated.paths.data_root, old_root)
        self.assertTrue(marker.is_file())
        self.assertEqual(updated.overrides["nas.program_path"], r"\\NAS\POSTE")


if __name__ == "__main__":
    unittest.main()
