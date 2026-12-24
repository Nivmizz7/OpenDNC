from __future__ import annotations

import hashlib
import shutil
import tempfile
import unittest
from pathlib import Path

from opendnc.config.service import ConfigService
from tests.helpers import base_defaults, base_features, write_profile


def snapshot_tree(root: Path) -> dict[str, str]:
    snapshot: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            snapshot[path.relative_to(root).as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    return snapshot


class InstallUpdateUninstallTests(unittest.TestCase):
    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._temp.name)
        self.addCleanup(self._temp.cleanup)

    def test_install_update_and_uninstall_preserve_user_data(self) -> None:
        install_root = self.tmp / "install" / "OpenDNC-SOMAB250"
        home = self.tmp / "home"
        home.mkdir()
        write_profile(
            install_root,
            defaults=base_defaults(
                nas_path=r"\\NAS-V1\PROG", extensions=[".NC"], font_size=10
            ),
            features=base_features(),
        )

        service = ConfigService.load(resource_root=install_root, home=home)
        data_root = home / "Documents" / "OpenDNC"
        self.assertEqual(service.paths.data_root, data_root)
        self.assertTrue((data_root / "Programs").is_dir())

        service.set_override("nas.program_path", r"\\NAS-POSTE\PROG")
        local_program = data_root / "Programs" / "piece.NC"
        local_program.write_text("G0 X0\nM30\n", encoding="utf-8")
        (data_root / "History" / "history.jsonl").write_text(
            '{"event": "load_success", "program": "piece.NC"}\n',
            encoding="utf-8",
        )
        (data_root / "Logs" / "opendnc.log").write_text(
            "journal local\n", encoding="utf-8"
        )
        (data_root / "Backups" / "sauvegarde.txt").write_text(
            "à conserver", encoding="utf-8"
        )
        before_snapshot = snapshot_tree(data_root)
        # Le dossier Temp peut contenir des fichiers temporaires éventuels.
        before_snapshot = {
            name: digest
            for name, digest in before_snapshot.items()
            if not name.startswith("Temp/")
        }

        write_profile(
            install_root,
            defaults=base_defaults(
                nas_path=r"\\NAS-V2\PROG", extensions=[".ISO"], font_size=13
            ),
            features=base_features(),
        )
        updated = ConfigService.load(resource_root=install_root, home=home)
        self.assertEqual(updated.settings.nas_program_path, r"\\NAS-POSTE\PROG")
        self.assertEqual(updated.settings.extensions, (".ISO",))
        self.assertEqual(updated.settings.font_size, 13)

        after_snapshot = snapshot_tree(data_root)
        after_snapshot = {
            name: digest
            for name, digest in after_snapshot.items()
            if not name.startswith("Temp/")
        }
        self.assertEqual(after_snapshot, before_snapshot)
        self.assertEqual(
            local_program.read_text(encoding="utf-8"), "G0 X0\nM30\n"
        )

        updated.reset_override("nas.program_path")
        self.assertEqual(updated.settings.nas_program_path, r"\\NAS-V2\PROG")

        shutil.rmtree(install_root)
        self.assertFalse(install_root.exists())
        self.assertTrue(data_root.is_dir())
        self.assertTrue(local_program.is_file())
        self.assertTrue((data_root / "Config" / "overrides.json").is_file())

        shutil.rmtree(data_root)
        self.assertFalse(data_root.exists())

    def test_storage_directory_is_separate_from_install_folder(self) -> None:
        install_root = self.tmp / "install" / "app"
        home = self.tmp / "home"
        home.mkdir()
        write_profile(
            install_root,
            defaults=base_defaults(directory="Documents/OpenDNC-SOMAB250"),
        )
        service = ConfigService.load(resource_root=install_root, home=home)
        self.assertEqual(
            service.paths.data_root,
            home / "Documents" / "OpenDNC-SOMAB250",
        )
        self.assertNotIn(install_root, service.paths.data_root.parents)
        self.assertFalse(service.paths.data_root.is_relative_to(install_root))


if __name__ == "__main__":
    unittest.main()
