"""Visualiseur ISO en lecture seule avec chargement progressif."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..core.text_program import DEFAULT_PAGE_SIZE, TextProgram
from .widgets import CodeView
from .workers import Worker, bind_worker


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} octets"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} Ko"
    return f"{size / (1024 * 1024):.2f} Mo"


class IsoViewerDialog(QDialog):
    def __init__(self, path: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.path = Path(path)
        self.reader = TextProgram(self.path, page_size=DEFAULT_PAGE_SIZE)
        self._total_lines: int | None = None
        self._current_page = 0
        self._page_lines: list[str] = []
        self._page_loading = False
        self._search_running = False
        self._pending_search_line: int | None = None
        self._last_match_line: int | None = None
        self._workers: set[Worker] = set()
        self._closed = False

        self.setWindowTitle(f"Visualisation — {self.reader.name}")
        self.resize(980, 720)

        layout = QVBoxLayout(self)
        title = QLabel(self.reader.name)
        title.setObjectName("TitleLabel")
        layout.addWidget(title)

        self.info_label = QLabel(
            f"Taille : {format_size(self.reader.size)} · "
            f"Encodage : {self.reader.encoding} · Lignes : comptage en cours..."
        )
        self.info_label.setObjectName("SectionHint")
        layout.addWidget(self.info_label)

        self.code_view = CodeView()
        layout.addWidget(self.code_view, 1)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Rechercher dans le programme (lecture seule)..."
        )
        self.search_edit.returnPressed.connect(self._search)
        self.search_edit.textChanged.connect(self._on_search_text_changed)
        self.case_checkbox = QCheckBox("Ignorer la casse")
        self.case_checkbox.setChecked(True)
        self.case_checkbox.toggled.connect(self._on_search_text_changed)
        self.search_button = QPushButton("Rechercher")
        self.search_button.clicked.connect(self._search)
        search_row.addWidget(self.search_edit, 1)
        search_row.addWidget(self.case_checkbox)
        search_row.addWidget(self.search_button)
        layout.addLayout(search_row)

        self.search_status = QLabel("")
        self.search_status.setObjectName("SectionHint")
        layout.addWidget(self.search_status)

        page_row = QHBoxLayout()
        self.prev_button = QPushButton("Page précédente")
        self.prev_button.clicked.connect(self._go_previous)
        self.next_button = QPushButton("Page suivante")
        self.next_button.clicked.connect(self._go_next)
        self.page_label = QLabel("")
        self.page_label.setObjectName("SectionHint")
        close_button = QPushButton("Fermer")
        close_button.clicked.connect(self.accept)
        page_row.addWidget(self.prev_button)
        page_row.addWidget(self.next_button)
        page_row.addWidget(self.page_label, 1)
        page_row.addWidget(close_button)
        layout.addLayout(page_row)

        self._update_navigation()
        self._submit(self.reader.count_lines, self._on_count_ready, self._on_count_error)
        self._load_page(0)

    def _submit(self, function, on_success, on_failure) -> None:
        worker = Worker(function)
        self._workers.add(worker)

        def success(result, current=worker):
            self._workers.discard(current)
            if not self._closed:
                on_success(result)

        def failure(message, current=worker):
            self._workers.discard(current)
            if not self._closed:
                on_failure(message)

        bind_worker(worker, success, failure)
        QThreadPool.globalInstance().start(worker)

    def _on_count_ready(self, total_lines: int) -> None:
        self._total_lines = total_lines
        self.code_view.set_total_lines(total_lines)
        self.info_label.setText(
            f"Taille : {format_size(self.reader.size)} · "
            f"Encodage : {self.reader.encoding} · "
            f"Lignes : {self._format_number(total_lines)}"
        )
        self._update_navigation()

    def _on_count_error(self, message: str) -> None:
        self.info_label.setText(
            f"Taille : {format_size(self.reader.size)} · "
            f"Encodage : {self.reader.encoding} · Lignes : inconnu"
        )
        self.search_status.setText(f"Comptage impossible : {message}")

    def _load_page(self, page_index: int) -> None:
        if self._page_loading:
            return
        if self._total_lines is not None:
            max_page = max(0, (self._total_lines - 1) // self.reader.page_size)
            page_index = max(0, min(page_index, max_page))
        self._page_loading = True
        start_line = max(0, page_index) * self.reader.page_size
        self._update_navigation()

        def on_success(lines, page=page_index, start=start_line):
            self._on_page_loaded(page, start, lines)

        def on_failure(message):
            self._page_loading = False
            self._update_navigation()
            QMessageBox.warning(self, "Lecture impossible", message)

        self._submit(
            lambda: self.reader.read_lines(start_line, self.reader.page_size),
            on_success,
            on_failure,
        )

    def _on_page_loaded(self, page_index: int, start_line: int, lines: list[str]) -> None:
        self._page_loading = False
        self._current_page = page_index
        self._page_lines = lines
        self.code_view.set_content(lines, start_line=start_line)
        self._update_navigation()
        if self._pending_search_line is not None:
            pending = self._pending_search_line
            if start_line <= pending < start_line + len(lines):
                self.code_view.highlight_line(pending + 1)
                self._pending_search_line = None
            else:
                self._load_page(pending // self.reader.page_size)

    def _on_search_text_changed(self, _value=None) -> None:
        self._last_match_line = None

    def _update_navigation(self) -> None:
        start = self._current_page * self.reader.page_size
        loaded_end = start + len(self._page_lines)
        if self._total_lines == 0:
            self.page_label.setText("Programme vide")
            self.next_button.setEnabled(False)
        elif self._total_lines is not None:
            end = min(start + self.reader.page_size, self._total_lines)
            if loaded_end > end:
                end = loaded_end
            self.page_label.setText(
                f"Lignes {self._format_number(start + 1)} à "
                f"{self._format_number(end)} sur "
                f"{self._format_number(self._total_lines)}"
            )
            self.next_button.setEnabled(
                not self._page_loading
                and (self._current_page + 1) * self.reader.page_size < self._total_lines
            )
        else:
            if self._page_lines:
                self.page_label.setText(
                    f"Lignes {self._format_number(start + 1)} à "
                    f"{self._format_number(loaded_end)}"
                )
            else:
                self.page_label.setText("Chargement...")
            self.next_button.setEnabled(False)
        self.prev_button.setEnabled(not self._page_loading and self._current_page > 0)
        self.search_button.setEnabled(not self._search_running)

    def _go_previous(self) -> None:
        if self._current_page > 0:
            self._load_page(self._current_page - 1)

    def _go_next(self) -> None:
        if self._total_lines is None:
            return
        if (self._current_page + 1) * self.reader.page_size < self._total_lines:
            self._load_page(self._current_page + 1)

    def _search(self) -> None:
        query = self.search_edit.text()
        if not query:
            return
        if self._search_running:
            return
        self._search_running = True
        self.search_edit.setEnabled(False)
        self.case_checkbox.setEnabled(False)
        self.search_button.setEnabled(False)
        self.search_status.setText("Recherche en cours...")
        start_line = 0
        if self._last_match_line is not None:
            start_line = self._last_match_line + 1
        ignore_case = self.case_checkbox.isChecked()

        def on_success(line_number):
            self._search_running = False
            self.search_edit.setEnabled(True)
            self.case_checkbox.setEnabled(True)
            self.search_button.setEnabled(True)
            self._on_search_result(line_number, query)

        def on_failure(message):
            self._search_running = False
            self.search_edit.setEnabled(True)
            self.case_checkbox.setEnabled(True)
            self.search_button.setEnabled(True)
            self.search_status.setText(f"Recherche impossible : {message}")

        self._submit(
            lambda: self.reader.find_next_line(
                query,
                start_line=start_line,
                wrap=True,
                ignore_case=ignore_case,
            ),
            on_success,
            on_failure,
        )

    def _on_search_result(self, line_number: int | None, query: str) -> None:
        if line_number is None:
            self._last_match_line = None
            self.search_status.setText("Aucune occurrence trouvée")
            return
        self._last_match_line = line_number
        self.search_status.setText(
            f"Occurrence trouvée à la ligne {self._format_number(line_number + 1)}"
        )
        page_start = self._current_page * self.reader.page_size
        if (
            not self._page_loading
            and page_start <= line_number < page_start + len(self._page_lines)
        ):
            self._pending_search_line = None
            self.code_view.highlight_line(line_number + 1)
        else:
            self._pending_search_line = line_number
            if (
                not self._page_loading
                and line_number // self.reader.page_size != self._current_page
            ):
                self._load_page(line_number // self.reader.page_size)

    @staticmethod
    def _format_number(value: int) -> str:
        return f"{value:,}".replace(",", " ")

    def done(self, result: int) -> None:
        self._closed = True
        super().done(result)

    def closeEvent(self, event) -> None:
        self._closed = True
        super().closeEvent(event)
