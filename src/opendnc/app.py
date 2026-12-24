"""Point d'entrée graphique d'OpenDNC."""

from __future__ import annotations

import logging
import sys

from .config.service import ConfigService
from .core.build_info import load_build_info
from .core.logging_setup import setup_logging

LOGGER = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    try:
        from PySide6.QtGui import QIcon
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError as exc:
        sys.stderr.write(
            f"PySide6 est requis pour lancer l'interface graphique : {exc}\n"
        )
        return 2

    from .ui.main_window import MainWindow
    from .ui.theme import apply_theme

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("OpenDNC")
    app.setOrganizationName("OpenDNC")

    try:
        service = ConfigService.load()
    except Exception as exc:
        QMessageBox.critical(
            None,
            "OpenDNC — Configuration invalide",
            "OpenDNC ne peut pas démarrer avec la configuration actuelle.\n\n"
            f"{exc}",
        )
        return 1

    setup_logging(service.paths.log_file)
    build_info = load_build_info(service.paths.resource_root, service.manifest)
    app.setApplicationVersion(build_info.core_version)
    for icon_path in (
        service.paths.assets_dir / "OpenDNC.jpeg",
        service.paths.resource_root / "OpenDNC.jpeg",
        service.paths.assets_dir / "app.ico",
    ):
        if icon_path.is_file():
            app.setWindowIcon(QIcon(str(icon_path)))
            break
    apply_theme(app, service.settings.font_size)
    LOGGER.info(
        "Démarrage d'OpenDNC %s pour la machine %s",
        build_info.core_version,
        service.manifest.machine_id,
    )

    try:
        window = MainWindow(service, build_info)
    except Exception as exc:
        LOGGER.exception("Échec du démarrage de l'interface")
        QMessageBox.critical(
            None,
            "OpenDNC — Erreur de démarrage",
            f"Impossible d'initialiser l'interface graphique.\n\n{exc}",
        )
        return 1

    window.show()
    return app.exec()
