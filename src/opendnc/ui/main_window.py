"""Fenêtre principale industrielle d'OpenDNC."""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, QThreadPool, QUrl
from PySide6.QtGui import QDesktopServices, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..communication import create_driver
from ..config.models import BuildInfo, MachineProfile
from ..config.service import ConfigService
from ..core.errors import InvalidProgramError, OpenDNCError, ProgramError
from ..core.history import HistoryEvent, read_log_tail
from ..core.programs import NasStatus, ProgramEntry, ProgramManager
from ..core.state import ActiveProgram
from .about_dialog import AboutDialog
from .iso_viewer_dialog import IsoViewerDialog, format_size
from .settings_dialog import SettingsDialog
from .theme import apply_theme
from .widgets import monospace_font
from .workers import Worker, bind_worker

LOGGER = logging.getLogger(__name__)

_EVENT_LABELS = {
    "load_success": "CHARGEMENT OK",
    "load_failed": "ÉCHEC",
}


def _set_status_label(label: QLabel, text: str, status: str) -> None:
    label.setText(text)
    label.setProperty("status", status)
    label.style().unpolish(label)
    label.style().polish(label)


class MainWindow(QMainWindow):
    def __init__(
        self, service: ConfigService, build_info: BuildInfo
    ) -> None:
        super().__init__()
        self.service = service
        self.build_info = build_info
        self.profile: MachineProfile = service.profile
        self.manifest = service.manifest
        settings = service.settings
        self.manager = ProgramManager(
            service.paths,
            settings.nas_program_path,
            settings.extensions,
        )
        self.driver = create_driver(self.manifest, self.profile.features)
        self._workers: set[Worker] = set()
        self._programs: list[ProgramEntry] = []
        self._selected: ProgramEntry | None = None
        self._active: ActiveProgram | None = self.manager.active_program()
        self._loading_programs = False
        self._loading_program = False

        self._nas_enabled = self.profile.features.is_enabled(
            "program_browser"
        ) and self.profile.features.is_enabled("nas_support")
        self._local_enabled = self.profile.features.is_enabled(
            "local_program_storage"
        )
        self._viewer_enabled = (
            self.profile.features.is_enabled("iso_viewer") and self._local_enabled
        )

        self.setWindowTitle(f"OpenDNC — {self.manifest.display_name}")
        self.resize(1320, 840)
        self._build_ui()
        self._apply_feature_restrictions()
        self._refresh_active_panel()
        self._refresh_history()
        self._refresh_logs()
        self._refresh_rs232_status()
        self.refresh_programs()

    def _build_ui(self) -> None:
        central = QWidget()
        root_layout = QVBoxLayout(central)
        root_layout.setContentsMargins(6, 6, 6, 6)
        root_layout.setSpacing(6)

        header = QFrame()
        header.setObjectName("Header")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(8, 6, 8, 6)
        header_layout.setSpacing(8)

        logo_label = QLabel()
        logo_label.setObjectName("LogoLabel")
        logo = self._load_logo_pixmap()
        if logo is not None:
            logo_label.setPixmap(logo)
            header_layout.addWidget(logo_label)

        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)
        title_label = QLabel(self.manifest.display_name)
        title_label.setObjectName("TitleLabel")
        controller = self.manifest.controller
        machine_parts = [
            part
            for part in (self.manifest.manufacturer, self.manifest.model)
            if part and part.casefold() not in {"à définir", "unknown"}
        ]
        controller_parts = [
            part
            for part in (controller.manufacturer, controller.model)
            if part and part.casefold() not in {"à définir", "unknown"}
        ]
        subtitle_parts = ["OpenDNC"]
        if machine_parts:
            subtitle_parts.append(" ".join(machine_parts))
        if controller_parts:
            subtitle_parts.append(f"CN {' '.join(controller_parts)}")
        subtitle_label = QLabel(" · ".join(subtitle_parts))
        subtitle_label.setObjectName("SubtitleLabel")
        title_layout.addWidget(title_label)
        title_layout.addWidget(subtitle_label)
        header_layout.addLayout(title_layout)
        header_layout.addStretch(1)

        self.nas_status_label = QLabel("NAS : vérification...")
        self.rs232_status_label = QLabel("RS232 : désactivé")
        _set_status_label(self.nas_status_label, "NAS : vérification...", "off")
        _set_status_label(self.rs232_status_label, "RS232 : désactivé", "off")
        header_layout.addWidget(self.nas_status_label)
        header_layout.addWidget(self.rs232_status_label)

        self.settings_button = QPushButton("Paramètres")
        self.settings_button.clicked.connect(self.open_settings)
        self.about_button = QPushButton("À propos")
        self.about_button.clicked.connect(self.open_about)
        header_layout.addWidget(self.settings_button)
        header_layout.addWidget(self.about_button)
        root_layout.addWidget(header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._build_explorer_panel())
        splitter.addWidget(self._build_active_panel())
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)
        splitter.setChildrenCollapsible(False)
        root_layout.addWidget(splitter, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Prêt")

    def _build_explorer_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        group = QGroupBox("Programmes du NAS")
        group_layout = QVBoxLayout(group)
        group_layout.setSpacing(8)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Rechercher un programme...")
        self.search_edit.textChanged.connect(self._apply_filter)
        self.refresh_button = QPushButton("Actualiser")
        self.refresh_button.clicked.connect(self.refresh_programs)
        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(self.refresh_button)
        group_layout.addLayout(search_row)

        self.count_label = QLabel("")
        self.count_label.setObjectName("SectionHint")
        group_layout.addWidget(self.count_label)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["Programme", "Taille", "Modifié", "Type"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.Stretch
        )
        for column in (1, 2, 3):
            self.table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeToContents
            )
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        group_layout.addWidget(self.table, 1)

        self.file_info_label = QLabel("Aucun programme sélectionné")
        self.file_info_label.setWordWrap(True)
        self.file_info_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.file_info_label.setMinimumHeight(72)
        group_layout.addWidget(self.file_info_label)

        actions = QHBoxLayout()
        self.load_button = QPushButton("Charger localement")
        self.load_button.setProperty("accent", True)
        self.load_button.clicked.connect(self.load_selected)
        self.open_folder_button = QPushButton("Ouvrir dossier local")
        self.open_folder_button.clicked.connect(self.open_local_folder)
        actions.addWidget(self.load_button)
        actions.addWidget(self.open_folder_button)
        actions.addStretch(1)
        group_layout.addLayout(actions)

        layout.addWidget(group, 1)
        return panel

    def _build_active_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        active_group = QGroupBox("Programme actif")
        active_layout = QVBoxLayout(active_group)
        self.active_label = QLabel("Aucun programme actif.")
        self.active_label.setWordWrap(True)
        self.active_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        active_layout.addWidget(self.active_label)
        self.view_button = QPushButton("Visualiser le programme actif")
        self.view_button.clicked.connect(self.view_active)
        active_layout.addWidget(self.view_button, alignment=Qt.AlignLeft)
        layout.addWidget(active_group)

        self.tabs = QTabWidget()
        history_widget = QWidget()
        history_layout = QVBoxLayout(history_widget)
        history_layout.setContentsMargins(6, 6, 6, 6)
        self.history_view = QPlainTextEdit()
        self.history_view.setReadOnly(True)
        self.history_view.setFont(monospace_font())
        history_layout.addWidget(self.history_view)
        self.tabs.addTab(history_widget, "Historique")

        logs_widget = QWidget()
        logs_layout = QVBoxLayout(logs_widget)
        logs_layout.setContentsMargins(6, 6, 6, 6)
        logs_header = QHBoxLayout()
        logs_header.addStretch(1)
        refresh_logs_button = QPushButton("Actualiser le journal")
        refresh_logs_button.clicked.connect(self._refresh_logs)
        logs_header.addWidget(refresh_logs_button)
        logs_layout.addLayout(logs_header)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setFont(monospace_font())
        logs_layout.addWidget(self.log_view)
        self.tabs.addTab(logs_widget, "Journal")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self.tabs, 1)

        return panel

    def _load_logo_pixmap(self) -> QPixmap | None:
        name = self.manifest.branding_logo or "OpenDNC.jpeg"
        assets_dir = self.service.paths.assets_dir
        resource_root = self.service.paths.resource_root
        candidate: Path | None = None
        for base_dir in (assets_dir, resource_root):
            try:
                base_resolved = base_dir.resolve()
                path = (base_dir / name).resolve()
            except OSError:
                continue
            if not path.is_relative_to(base_resolved):
                LOGGER.warning("Logo machine hors du dossier autorisé ignoré : %s", name)
                continue
            if path.is_file():
                candidate = path
                break
        if candidate is None:
            return None
        if candidate.suffix.casefold() == ".svg":
            renderer = QSvgRenderer(str(candidate))
            if not renderer.isValid():
                LOGGER.warning("Logo SVG invalide ignoré : %s", candidate)
                return None
            source_size = renderer.defaultSize()
            if source_size.isEmpty():
                source_size.setWidth(52)
                source_size.setHeight(52)
            target_size = source_size.scaled(52, 52, Qt.KeepAspectRatio)
            pixmap = QPixmap(target_size)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing, True)
            try:
                renderer.render(
                    painter,
                    QRectF(0, 0, target_size.width(), target_size.height()),
                )
            finally:
                painter.end()
            return pixmap
        pixmap = QPixmap(str(candidate))
        if pixmap.isNull():
            return None
        return pixmap.scaled(
            52, 52, Qt.KeepAspectRatio, Qt.SmoothTransformation
        )

    def _apply_feature_restrictions(self) -> None:
        if not self._nas_enabled:
            self.search_edit.setEnabled(False)
            self.refresh_button.setEnabled(False)
            self.table.setEnabled(False)
            _set_status_label(self.nas_status_label, "NAS : désactivé", "off")
        if not self._local_enabled:
            self.open_folder_button.setEnabled(False)
        if not self._viewer_enabled:
            self.view_button.setToolTip(
                "Visualiseur désactivé par la configuration machine"
            )
        self._update_action_buttons()

    def _update_settings_enabled(self) -> None:
        self.settings_button.setEnabled(
            not self._loading_programs and not self._loading_program
        )

    def _submit(self, function, on_success, on_failure) -> None:
        worker = Worker(function)
        self._workers.add(worker)

        def success(result, current=worker):
            self._workers.discard(current)
            on_success(result)

        def failure(message, current=worker):
            self._workers.discard(current)
            on_failure(message)

        bind_worker(worker, success, failure)
        QThreadPool.globalInstance().start(worker)

    def refresh_programs(self) -> None:
        if not self._nas_enabled:
            return
        if self._loading_programs:
            return
        self._loading_programs = True
        self.refresh_button.setEnabled(False)
        self._update_settings_enabled()
        self.count_label.setText("Chargement des programmes...")
        _set_status_label(self.nas_status_label, "NAS : vérification...", "off")
        self.statusBar().showMessage("Lecture du NAS en cours...")
        self._submit(self._fetch_programs, self._on_programs_loaded, self._on_programs_failed)

    def _fetch_programs(self) -> tuple[NasStatus, list[ProgramEntry]]:
        status = self.manager.check_nas()
        if not status.available:
            return status, []
        try:
            entries = self.manager.list_programs()
        except ProgramError as exc:
            return NasStatus(False, str(exc), self.manager.nas_root), []
        return status, entries

    def _on_programs_loaded(
        self, result: tuple[NasStatus, list[ProgramEntry]]
    ) -> None:
        self._loading_programs = False
        self.refresh_button.setEnabled(self._nas_enabled)
        self._update_settings_enabled()
        status, entries = result
        self._programs = entries
        self.nas_status_label.setToolTip(status.message)
        if status.available:
            _set_status_label(self.nas_status_label, "NAS : accessible", "ok")
            self.statusBar().showMessage(
                f"{len(entries)} programme(s) disponible(s) sur le NAS", 5000
            )
        else:
            _set_status_label(self.nas_status_label, "NAS : indisponible", "error")
            self.statusBar().showMessage(status.message, 8000)
        self._populate_table()

    def _on_programs_failed(self, message: str) -> None:
        self._loading_programs = False
        self.refresh_button.setEnabled(self._nas_enabled)
        self._update_settings_enabled()
        self._programs = []
        self._populate_table()
        _set_status_label(self.nas_status_label, "NAS : erreur", "error")
        self.count_label.setText("Lecture du NAS impossible")
        self.statusBar().showMessage(message, 10000)
        QMessageBox.warning(self, "Lecture du NAS impossible", message)

    def _populate_table(self) -> None:
        previous_relative = self._selected.relative_path if self._selected else None
        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for entry in self._programs:
            row = self.table.rowCount()
            self.table.insertRow(row)
            name_item = QTableWidgetItem(entry.relative_path)
            name_item.setData(Qt.UserRole, entry.relative_path)
            self.table.setItem(row, 0, name_item)

            size_item = QTableWidgetItem(format_size(entry.size))
            size_item.setData(Qt.UserRole, entry.size)
            size_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 1, size_item)

            try:
                modified = datetime.fromtimestamp(entry.modified_timestamp).strftime(
                    "%d/%m/%Y %H:%M:%S"
                )
            except (OSError, OverflowError, ValueError):
                modified = "inconnue"
            self.table.setItem(row, 2, QTableWidgetItem(modified))

            extension = Path(entry.name).suffix.upper().lstrip(".")
            self.table.setItem(row, 3, QTableWidgetItem(extension or "—"))
        self.table.blockSignals(False)

        self._selected = None
        if previous_relative:
            for entry in self._programs:
                if entry.relative_path == previous_relative:
                    self._selected = entry
                    break
        self._apply_filter()
        self._restore_selection(previous_relative)
        if self._selected is None:
            self.file_info_label.setText("Aucun programme sélectionné")
            self._update_action_buttons()

    def _restore_selection(self, relative_path: str | None) -> None:
        if not relative_path:
            return
        for row in range(self.table.rowCount()):
            if self.table.isRowHidden(row):
                continue
            item = self.table.item(row, 0)
            if item and item.data(Qt.UserRole) == relative_path:
                self.table.blockSignals(True)
                self.table.selectRow(row)
                self.table.blockSignals(False)
                self._on_selection_changed()
                return

    def _apply_filter(self) -> None:
        query = self.search_edit.text().strip().casefold()
        visible = 0
        for row, entry in enumerate(self._programs):
            hidden = bool(query) and query not in entry.relative_path.casefold()
            self.table.setRowHidden(row, hidden)
            if not hidden:
                visible += 1
        if query:
            self.count_label.setText(
                f"{visible} / {len(self._programs)} programme(s)"
            )
        else:
            self.count_label.setText(f"{len(self._programs)} programme(s)")
        if self._selected is not None:
            selected_row = next(
                (
                    row
                    for row, entry in enumerate(self._programs)
                    if entry.relative_path == self._selected.relative_path
                ),
                None,
            )
            if selected_row is None or self.table.isRowHidden(selected_row):
                self.table.clearSelection()
                self._selected = None
                self.file_info_label.setText(
                    "Programme sélectionné masqué par le filtre."
                )
                self._update_action_buttons()

    def _on_selection_changed(self) -> None:
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            self._selected = None
            self.file_info_label.setText("Aucun programme sélectionné")
            self._update_action_buttons()
            return
        row = selected[0].row()
        item = self.table.item(row, 0)
        if item is None:
            self._selected = None
            self._update_action_buttons()
            return
        relative = item.data(Qt.UserRole)
        self._selected = next(
            (entry for entry in self._programs if entry.relative_path == relative),
            None,
        )
        self._show_file_info()
        self._update_action_buttons()

    def _show_file_info(self) -> None:
        entry = self._selected
        if entry is None:
            self.file_info_label.setText("Aucun programme sélectionné")
            return
        try:
            modified = datetime.fromtimestamp(entry.modified_timestamp).strftime(
                "%d/%m/%Y à %H:%M:%S"
            )
        except (OSError, OverflowError, ValueError):
            modified = "inconnue"
        extension = Path(entry.name).suffix.upper() or "aucune"
        lines = [
            f"Nom : {entry.name}",
            f"Chemin NAS : {entry.relative_path}",
            f"Taille : {format_size(entry.size)} ({entry.size} octets)",
            f"Modifié : {modified}",
            f"Extension : {extension}",
        ]
        if self._active and self._active.relative_path == entry.relative_path:
            lines.append("État : programme actif")
        self.file_info_label.setText("\n".join(lines))

    def _update_action_buttons(self) -> None:
        can_load = (
            self._nas_enabled
            and self._local_enabled
            and self._selected is not None
            and not self._loading_program
        )
        self.load_button.setEnabled(can_load)
        local_exists = False
        if self._active is not None:
            try:
                local_exists = Path(self._active.local_path).is_file()
            except OSError:
                local_exists = False
        can_view = (
            self._viewer_enabled
            and self._active is not None
            and local_exists
            and not self._loading_program
        )
        self.view_button.setEnabled(can_view)
        self.open_folder_button.setEnabled(self._local_enabled)

    def load_selected(self) -> None:
        if self._selected is None or self._loading_program:
            return
        if not (self._local_enabled and self._nas_enabled):
            return
        relative = self._selected.relative_path
        self._loading_program = True
        self.load_button.setText("Chargement en cours...")
        self._update_settings_enabled()
        self._update_action_buttons()
        self.statusBar().showMessage(
            f"Copie et vérification SHA-256 de {relative}..."
        )

        def on_success(active: ActiveProgram, source_relative=relative) -> None:
            self._loading_program = False
            self.load_button.setText("Charger localement")
            self._update_settings_enabled()
            self._active = active
            self._refresh_active_panel()
            self._refresh_history()
            self._refresh_logs()
            self._show_file_info()
            self._update_action_buttons()
            self.statusBar().showMessage(
                f"Programme chargé et vérifié SHA-256 : {source_relative}",
                10000,
            )

        def on_failure(message: str, source_relative=relative) -> None:
            self._loading_program = False
            self.load_button.setText("Charger localement")
            self._update_settings_enabled()
            self._refresh_active_panel()
            self._refresh_history()
            self._refresh_logs()
            self._update_action_buttons()
            self.statusBar().showMessage(
                f"Échec du chargement de {source_relative}", 10000
            )
            QMessageBox.warning(
                self,
                "Échec du chargement du programme",
                f"Le programme « {source_relative} » n'a pas été chargé.\n"
                "Le programme actif précédent est conservé.\n\n"
                f"Détail : {message}",
            )

        self._submit(
            lambda: self.manager.load_program(relative), on_success, on_failure
        )

    def _refresh_active_panel(self) -> None:
        if self._active is None:
            self.active_label.setText(
                "Aucun programme actif.\n"
                "Sélectionnez un programme sur le NAS puis cliquez sur "
                "« Charger localement »."
            )
            return
        active = self._active
        local_path = Path(active.local_path)
        exists = local_path.is_file()
        loaded_at = active.loaded_at.replace("T", " ")
        lines = [
            f"Nom : {active.name}",
            f"Chemin local : {active.local_path}",
            f"Source NAS : {active.source_path}",
            f"Taille : {format_size(active.size)} ({active.size} octets)",
            f"SHA-256 : {active.sha256}",
            f"Chargé le : {loaded_at}",
        ]
        if not exists:
            lines.append("Attention : fichier local introuvable.")
        self.active_label.setText("\n".join(lines))

    def _refresh_history(self) -> None:
        try:
            events = self.manager.history.recent(100)
        except OpenDNCError as exc:
            self.history_view.setPlainText(f"Historique indisponible : {exc}")
            return
        if not events:
            self.history_view.setPlainText("Aucun événement.")
            return
        lines = [self._format_history_event(event) for event in reversed(events)]
        self.history_view.setPlainText("\n".join(lines))

    @staticmethod
    def _format_history_event(event: HistoryEvent) -> str:
        label = _EVENT_LABELS.get(event.event, event.event.upper())
        program = event.program or "—"
        line = f"{event.timestamp}  {label:<13}  {program}"
        if event.message:
            line += f" — {event.message}"
        elif event.sha256:
            line += f" — SHA-256 {event.sha256[:16]}…"
        return line

    def _refresh_logs(self) -> None:
        try:
            content = read_log_tail(self.service.paths.log_file, 300)
        except OpenDNCError as exc:
            content = f"Journal indisponible : {exc}"
        self.log_view.setPlainText(content or "Journal vide.")
        scrollbar = self.log_view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _on_tab_changed(self, index: int) -> None:
        if index == 0:
            self._refresh_history()
        else:
            self._refresh_logs()

    def _refresh_rs232_status(self) -> None:
        status = self.driver.status()
        _set_status_label(self.rs232_status_label, "RS232 : désactivé", "off")
        self.rs232_status_label.setToolTip(status.detail)

    def view_active(self) -> None:
        if self._active is None:
            return
        path = Path(self._active.local_path)
        if not path.is_file():
            QMessageBox.warning(
                self,
                "Programme introuvable",
                f"Le fichier local est introuvable :\n{path}",
            )
            self._refresh_active_panel()
            self._update_action_buttons()
            return
        try:
            dialog = IsoViewerDialog(path, self)
        except InvalidProgramError as exc:
            QMessageBox.warning(self, "Visualisation impossible", str(exc))
            return
        dialog.exec()

    def open_local_folder(self) -> None:
        folder = self.service.paths.programs_dir
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            QMessageBox.warning(
                self, "Dossier local indisponible", str(exc)
            )
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            QMessageBox.warning(
                self,
                "Ouverture impossible",
                f"Impossible d'ouvrir le dossier :\n{folder}",
            )

    def open_settings(self) -> None:
        if self._loading_programs or self._loading_program:
            return
        dialog = SettingsDialog(self.service, self)
        dialog.exec()
        if not dialog.changed:
            return
        settings = self.service.settings
        apply_theme(QApplication.instance(), settings.font_size)
        mono_font = monospace_font(settings.font_size)
        self.history_view.setFont(mono_font)
        self.log_view.setFont(mono_font)
        self.manager.update_settings(
            settings.nas_program_path, settings.extensions
        )
        self._refresh_active_panel()
        self._update_action_buttons()
        self.refresh_programs()

    def open_about(self) -> None:
        info = self.build_info
        controller = self.manifest.controller
        dialog = AboutDialog(
            display_name=self.manifest.display_name,
            manufacturer=self.manifest.manufacturer,
            model=self.manifest.model,
            controller_manufacturer=controller.manufacturer,
            controller_model=controller.model,
            core_version=info.core_version,
            profile_version=info.profile_version,
            build_number=info.build_number,
            build_date=info.build_date,
            core_commit=info.core_commit,
            profile_commit=info.profile_commit,
            schema_version=info.schema_version,
            license_name=info.license,
            modules=info.modules or self.manifest.modules,
            parent=self,
        )
        dialog.exec()
