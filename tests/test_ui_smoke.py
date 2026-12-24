from __future__ import annotations

import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QApplication

    from opendnc.config.service import ConfigService
    from opendnc.core.build_info import load_build_info
    from opendnc.ui.iso_viewer_dialog import IsoViewerDialog
    from opendnc.ui.main_window import MainWindow
    from opendnc.ui.settings_dialog import SettingsDialog
    from opendnc.ui.theme import apply_theme
    from tests.helpers import base_defaults, base_features, base_manifest, write_profile

    HAS_QT = True
except ImportError:
    HAS_QT = False


def _wait_until(
    app: "QApplication", predicate, timeout_seconds: float = 4.0
) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        app.processEvents()
        if predicate():
            return True
        loop = QEventLoop()
        QTimer.singleShot(20, loop.quit)
        loop.exec()
    app.processEvents()
    return bool(predicate())


@unittest.skipUnless(HAS_QT, "PySide6 n'est pas installé")
class UiSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        try:
            cls.app = QApplication.instance() or QApplication([])
        except Exception as exc:
            raise unittest.SkipTest(f"Qt indisponible : {exc}") from exc

    def test_main_window_load_viewer_and_settings(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp = Path(temp_dir)
            nas = tmp / "nas"
            nas.mkdir()
            source = nas / "PIECE.NC"
            source.write_text("G0 X0\nG1 X10 ; Fin\nM30\n", encoding="utf-8")
            resource = tmp / "resource"
            assets = resource / "assets"
            assets.mkdir(parents=True)
            (assets / "logo.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64">'
                '<rect width="64" height="64" fill="#1b668f"/></svg>',
                encoding="utf-8",
            )
            home = tmp / "home"
            home.mkdir()
            write_profile(
                resource,
                manifest=base_manifest(),
                defaults=base_defaults(nas_path=str(nas)),
                features=base_features(),
            )
            service = ConfigService.load(resource_root=resource, home=home)
            build_info = load_build_info(resource, service.manifest)
            apply_theme(self.app, service.settings.font_size)

            window = MainWindow(service, build_info)
            window.show()
            try:
                self.assertTrue(
                    _wait_until(self.app, lambda: window.table.rowCount() == 1)
                )
                self.assertEqual(window.nas_status_label.text(), "NAS : accessible")
                window.table.selectRow(0)
                self.app.processEvents()
                self.assertIsNotNone(window._selected)
                self.assertTrue(window.load_button.isEnabled())

                window.load_selected()
                self.assertTrue(
                    _wait_until(
                        self.app,
                        lambda: window._active is not None
                        and not window._loading_program,
                    )
                )
                self.assertEqual(window._active.name, "PIECE.NC")
                self.assertTrue(window.view_button.isEnabled())

                viewer = IsoViewerDialog(Path(window._active.local_path), window)
                viewer.show()
                try:
                    self.assertTrue(
                        _wait_until(
                            self.app,
                            lambda: viewer._total_lines == 3
                            and not viewer._page_loading
                            and "G0 X0" in viewer.code_view.toPlainText(),
                        )
                    )
                    self.assertIn("Lignes 1 à 3 sur 3", viewer.page_label.text())
                    self.assertIn("G0 X0", viewer.code_view.toPlainText())
                    viewer.search_edit.setText("FIN")
                    viewer._search()
                    self.assertTrue(
                        _wait_until(
                            self.app,
                            lambda: "ligne 2" in viewer.search_status.text(),
                        )
                    )
                finally:
                    viewer.close()
                self.app.processEvents()

                settings = SettingsDialog(service, window)
                settings.extensions_edit.setText(".nc, .iso")
                settings.nas_edit.setText(str(nas))
                settings.font_spin.setValue(12)
                settings._save()
                self.assertEqual(service.settings.extensions, (".NC", ".ISO"))
                self.assertEqual(service.settings.font_size, 12)
                self.assertTrue(service.is_overridden("programs.extensions"))

                settings._confirm_reset = lambda _message: True
                settings._reset_all()
                self.assertFalse(service.is_overridden("programs.extensions"))
                self.assertEqual(service.settings.font_size, 10)
                settings.close()
            finally:
                window.close()
                self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
