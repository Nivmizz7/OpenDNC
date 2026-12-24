"""Paramètres locaux et réinitialisation explicite des surcharges."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..config.overrides import validate_override_value
from ..config.service import ConfigService
from ..core.errors import ConfigError


class SettingsDialog(QDialog):
    def __init__(self, service: ConfigService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self.changed = False
        self.setWindowTitle("Paramètres locaux")
        self.setMinimumWidth(580)

        layout = QVBoxLayout(self)
        intro = QLabel(
            "Ces paramètres sont enregistrés localement dans le dossier de "
            "données OpenDNC. Ils sont prioritaires sur la configuration "
            "livrée avec la machine et conservés lors des mises à jour."
        )
        intro.setWordWrap(True)
        intro.setObjectName("SectionHint")
        layout.addWidget(intro)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)

        defaults = service.profile.defaults
        settings = service.settings

        nas_row = QHBoxLayout()
        self.nas_edit = QLineEdit(settings.nas_program_path)
        self.nas_edit.setPlaceholderText(r"\\NAS\PROGRAMMES\MACHINE")
        self.reset_nas_button = QPushButton("Réinitialiser")
        self.reset_nas_button.clicked.connect(self._reset_nas)
        self.reset_nas_button.setEnabled(service.is_overridden("nas.program_path"))
        nas_row.addWidget(self.nas_edit, 1)
        nas_row.addWidget(self.reset_nas_button)
        nas_container = QWidget()
        nas_container.setLayout(nas_row)
        form.addRow("Chemin NAS", nas_container)

        nas_default = QLabel(f"Valeur machine : {defaults.nas.program_path}")
        nas_default.setObjectName("SectionHint")
        nas_default.setWordWrap(True)
        nas_default.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow("", nas_default)

        extensions_row = QHBoxLayout()
        self.extensions_edit = QLineEdit(", ".join(settings.extensions))
        self.extensions_edit.setPlaceholderText(".TXT, .ISO, .NC, .MPF...")
        self.reset_extensions_button = QPushButton("Réinitialiser")
        self.reset_extensions_button.clicked.connect(self._reset_extensions)
        self.reset_extensions_button.setEnabled(
            service.is_overridden("programs.extensions")
        )
        extensions_row.addWidget(self.extensions_edit, 1)
        extensions_row.addWidget(self.reset_extensions_button)
        extensions_container = QWidget()
        extensions_container.setLayout(extensions_row)
        form.addRow("Extensions de programmes", extensions_container)

        extensions_default = QLabel(
            "Valeur machine : " + ", ".join(defaults.programs.extensions)
        )
        extensions_default.setObjectName("SectionHint")
        extensions_default.setWordWrap(True)
        extensions_default.setTextInteractionFlags(Qt.TextSelectableByMouse)
        form.addRow("", extensions_default)

        font_row = QHBoxLayout()
        self.font_spin = QSpinBox()
        self.font_spin.setRange(8, 24)
        self.font_spin.setValue(settings.font_size)
        self.font_spin.setSuffix(" pt")
        self.reset_font_button = QPushButton("Réinitialiser")
        self.reset_font_button.clicked.connect(self._reset_font)
        self.reset_font_button.setEnabled(service.is_overridden("ui.font_size"))
        font_row.addWidget(self.font_spin)
        font_row.addWidget(self.reset_font_button)
        font_row.addStretch(1)
        font_container = QWidget()
        font_container.setLayout(font_row)
        form.addRow("Taille de police", font_container)

        font_default = QLabel(f"Valeur machine : {defaults.ui.font_size} pt")
        font_default.setObjectName("SectionHint")
        form.addRow("", font_default)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        self.reset_all_button = QPushButton("Réinitialiser tous les paramètres...")
        self.reset_all_button.clicked.connect(self._reset_all)
        self.reset_all_button.setEnabled(bool(service.overrides))
        buttons.addWidget(self.reset_all_button)
        buttons.addStretch(1)
        cancel_button = QPushButton("Annuler")
        cancel_button.clicked.connect(self.reject)
        save_button = QPushButton("Enregistrer")
        save_button.setProperty("accent", True)
        save_button.clicked.connect(self._save)
        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)
        layout.addLayout(buttons)

    def _confirm_reset(self, message: str) -> bool:
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle("Réinitialisation d'un paramètre local")
        box.setText(message)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        return box.exec() == QMessageBox.Yes

    def _sync_reset_buttons(self) -> None:
        service = self.service
        self.reset_nas_button.setEnabled(service.is_overridden("nas.program_path"))
        self.reset_extensions_button.setEnabled(
            service.is_overridden("programs.extensions")
        )
        self.reset_font_button.setEnabled(service.is_overridden("ui.font_size"))
        self.reset_all_button.setEnabled(bool(service.overrides))

    def _reset_nas(self) -> None:
        if not self.service.is_overridden("nas.program_path"):
            return
        confirmed = self._confirm_reset(
            "Réinitialiser le chemin NAS sur la valeur livrée par la "
            "configuration machine ?\n\n"
            f"Valeur machine : {self.service.profile.defaults.nas.program_path}"
        )
        if not confirmed:
            return
        try:
            self.service.reset_override("nas.program_path")
        except ConfigError as exc:
            QMessageBox.warning(self, "Réinitialisation impossible", str(exc))
            return
        self.nas_edit.setText(self.service.profile.defaults.nas.program_path)
        self.changed = True
        self._sync_reset_buttons()

    def _reset_extensions(self) -> None:
        if not self.service.is_overridden("programs.extensions"):
            return
        confirmed = self._confirm_reset(
            "Réinitialiser la liste des extensions sur la valeur livrée par la "
            "configuration machine ?\n\n"
            "Valeur machine : "
            + ", ".join(self.service.profile.defaults.programs.extensions)
        )
        if not confirmed:
            return
        try:
            self.service.reset_override("programs.extensions")
        except ConfigError as exc:
            QMessageBox.warning(self, "Réinitialisation impossible", str(exc))
            return
        self.extensions_edit.setText(
            ", ".join(self.service.profile.defaults.programs.extensions)
        )
        self.changed = True
        self._sync_reset_buttons()

    def _reset_font(self) -> None:
        if not self.service.is_overridden("ui.font_size"):
            return
        confirmed = self._confirm_reset(
            "Réinitialiser la taille de police sur la valeur de la "
            "configuration machine ?"
        )
        if not confirmed:
            return
        try:
            self.service.reset_override("ui.font_size")
        except ConfigError as exc:
            QMessageBox.warning(self, "Réinitialisation impossible", str(exc))
            return
        default_font = self.service.profile.defaults.ui.font_size
        self.font_spin.setValue(default_font)
        self.changed = True
        self._sync_reset_buttons()

    def _reset_all(self) -> None:
        if not self.service.overrides:
            return
        confirmed = self._confirm_reset(
            "Réinitialiser tous les paramètres locaux sur les valeurs livrées "
            "par la configuration machine ?\n\n"
            "Le chemin NAS, les extensions et la taille de police locaux "
            "seront supprimés. Les programmes et l'historique ne sont pas "
            "concernés."
        )
        if not confirmed:
            return
        try:
            self.service.reset_all_overrides()
        except ConfigError as exc:
            QMessageBox.warning(self, "Réinitialisation impossible", str(exc))
            return
        defaults = self.service.profile.defaults
        self.nas_edit.setText(defaults.nas.program_path)
        self.extensions_edit.setText(", ".join(defaults.programs.extensions))
        self.font_spin.setValue(defaults.ui.font_size)
        self.changed = True
        self._sync_reset_buttons()

    def _save(self) -> None:
        defaults = self.service.profile.defaults
        nas_raw = self.nas_edit.text().strip()
        extensions_raw = [
            item
            for item in re.split(
                r"[,;\s]+", self.extensions_edit.text().strip()
            )
            if item
        ]
        font_raw = self.font_spin.value()
        try:
            nas_value = validate_override_value("nas.program_path", nas_raw)
            extensions_value = validate_override_value(
                "programs.extensions", extensions_raw
            )
            font_value = validate_override_value("ui.font_size", font_raw)
        except ConfigError as exc:
            QMessageBox.warning(self, "Paramètres invalides", str(exc))
            return

        operations: list[tuple[str, str, object]] = []
        if nas_value == defaults.nas.program_path:
            if self.service.is_overridden("nas.program_path"):
                operations.append(("reset", "nas.program_path", None))
        elif self.service.overrides.get("nas.program_path") != nas_value:
            operations.append(("set", "nas.program_path", nas_value))

        if extensions_value == list(defaults.programs.extensions):
            if self.service.is_overridden("programs.extensions"):
                operations.append(("reset", "programs.extensions", None))
        elif self.service.overrides.get("programs.extensions") != extensions_value:
            operations.append(("set", "programs.extensions", extensions_value))

        if font_value == defaults.ui.font_size:
            if self.service.is_overridden("ui.font_size"):
                operations.append(("reset", "ui.font_size", None))
        elif self.service.overrides.get("ui.font_size") != font_value:
            operations.append(("set", "ui.font_size", font_value))

        try:
            for action, key, value in operations:
                if action == "reset":
                    self.service.reset_override(key)
                else:
                    self.service.set_override(key, value)
        except ConfigError as exc:
            QMessageBox.warning(self, "Paramètres invalides", str(exc))
            return
        self.changed = True
        self.accept()
