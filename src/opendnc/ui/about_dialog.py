"""Page À propos d'OpenDNC."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class AboutDialog(QDialog):
    def __init__(
        self,
        *,
        display_name: str,
        manufacturer: str,
        model: str,
        controller_manufacturer: str,
        controller_model: str,
        core_version: str,
        profile_version: str,
        build_number: str,
        build_date: str,
        core_commit: str,
        profile_commit: str,
        schema_version: int,
        license_name: str,
        modules: tuple[str, ...],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("À propos d'OpenDNC")
        self.setMinimumWidth(520)

        layout = QVBoxLayout(self)
        title = QLabel("OpenDNC")
        title.setObjectName("TitleLabel")
        layout.addWidget(title)

        subtitle = QLabel(
            f"{display_name} — {manufacturer} {model}\n"
            f"Commande numérique : {controller_manufacturer} {controller_model}"
        )
        subtitle.setObjectName("SubtitleLabel")
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignRight)
        rows = (
            ("Version du Core", core_version),
            ("Version du profil machine", profile_version),
            ("Numéro de build", build_number),
            ("Date de compilation", build_date),
            ("Commit Core", self._short_commit(core_commit)),
            ("Commit profil machine", self._short_commit(profile_commit)),
            ("Schéma de configuration", str(schema_version)),
            ("Licence", license_name),
            ("Modules intégrés", ", ".join(modules) if modules else "Aucun"),
        )
        for label, value in rows:
            value_label = QLabel(value)
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            value_label.setWordWrap(True)
            form.addRow(QLabel(label), value_label)
        layout.addLayout(form)

        note = QLabel(
            "Cette page identifie uniquement la version installée. "
            "OpenDNC n'effectue aucune recherche automatique de mise à jour."
        )
        note.setObjectName("SectionHint")
        note.setWordWrap(True)
        layout.addWidget(note)

        close_button = QPushButton("Fermer")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button, alignment=Qt.AlignRight)

    @staticmethod
    def _short_commit(commit: str) -> str:
        if not commit or commit in {"développement", "inconnu"}:
            return commit or "inconnu"
        return commit[:12]
