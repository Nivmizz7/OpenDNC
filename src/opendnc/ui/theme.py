"""Thème graphique rétro Windows 98 / années 2000 d'OpenDNC."""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

STYLESHEET = """
QWidget {
    background-color: #c0c0c0;
    color: #000000;
}
QMainWindow, QDialog, QMessageBox {
    background-color: #c0c0c0;
}
QFrame#Header {
    background: qlineargradient(
        x1: 0, y1: 0, x2: 1, y2: 0,
        stop: 0 #000080,
        stop: 1 #1084d0
    );
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
}
QFrame#Header QLabel {
    background: transparent;
}
QLabel#TitleLabel {
    font-size: 14pt;
    font-weight: bold;
    color: #000080;
}
QFrame#Header QLabel#TitleLabel {
    font-size: 14pt;
    font-weight: bold;
    color: #ffffff;
}
QLabel#SubtitleLabel {
    color: #202020;
}
QFrame#Header QLabel#SubtitleLabel {
    color: #e8eef8;
}
QLabel#SectionHint {
    color: #404040;
}
QLabel[status="ok"] {
    color: #006600;
    font-weight: bold;
    background-color: #e6ffe6;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 3px 8px;
}
QLabel[status="warn"] {
    color: #805000;
    font-weight: bold;
    background-color: #ffffd0;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 3px 8px;
}
QLabel[status="off"] {
    color: #404040;
    font-weight: bold;
    background-color: #d4d0c8;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 3px 8px;
}
QLabel[status="error"] {
    color: #a80000;
    font-weight: bold;
    background-color: #ffe0e0;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 3px 8px;
}
QGroupBox {
    background-color: #c0c0c0;
    border: 2px groove #dfdfdf;
    margin-top: 10px;
    padding: 10px 6px 6px 6px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 8px;
    padding: 0 4px;
    background-color: #c0c0c0;
    color: #000000;
    font-weight: normal;
}
QPushButton {
    background-color: #c0c0c0;
    color: #000000;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
    padding: 4px 12px;
    min-height: 20px;
}
QPushButton:hover {
    background-color: #c8c8c8;
}
QPushButton:pressed {
    background-color: #b8b8b8;
    border-top: 2px solid #404040;
    border-left: 2px solid #404040;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 5px 11px 3px 13px;
}
QPushButton:disabled {
    background-color: #c0c0c0;
    color: #808080;
    border-top: 2px solid #dfdfdf;
    border-left: 2px solid #dfdfdf;
    border-right: 2px solid #808080;
    border-bottom: 2px solid #808080;
}
QPushButton[accent="true"] {
    background-color: #c0c0c0;
    color: #000080;
    font-weight: bold;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #000000;
    border-bottom: 2px solid #000000;
}
QPushButton[accent="true"]:hover {
    background-color: #ccccdc;
}
QPushButton[accent="true"]:pressed {
    background-color: #b4b4c4;
    border-top: 2px solid #000000;
    border-left: 2px solid #000000;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 5px 11px 3px 13px;
}
QPushButton[accent="true"]:disabled {
    background-color: #c0c0c0;
    color: #808080;
    font-weight: bold;
    border-top: 2px solid #dfdfdf;
    border-left: 2px solid #dfdfdf;
    border-right: 2px solid #808080;
    border-bottom: 2px solid #808080;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #ffffff;
    color: #000000;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    padding: 3px 5px;
    selection-background-color: #000080;
    selection-color: #ffffff;
}
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background-color: #dfdfdf;
    color: #808080;
}
QTableWidget {
    background-color: #ffffff;
    alternate-background-color: #f4f4f4;
    color: #000000;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    gridline-color: #d4d0c8;
    selection-background-color: #000080;
    selection-color: #ffffff;
}
QTableWidget::item:selected {
    background-color: #000080;
    color: #ffffff;
}
QHeaderView::section {
    background-color: #c0c0c0;
    color: #000000;
    padding: 4px 6px;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #808080;
    border-bottom: 2px solid #808080;
    font-weight: normal;
}
QPlainTextEdit, QTextEdit {
    background-color: #ffffff;
    color: #000000;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
    selection-background-color: #000080;
    selection-color: #ffffff;
}
QTabWidget::pane {
    background-color: #c0c0c0;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
    top: -2px;
}
QTabBar::tab {
    background-color: #c0c0c0;
    color: #000000;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 1px solid #ffffff;
    padding: 4px 12px;
    margin-top: 2px;
    margin-right: 1px;
}
QTabBar::tab:selected {
    background-color: #c0c0c0;
    color: #000000;
    font-weight: bold;
    margin-top: 0px;
    padding: 5px 14px 6px 14px;
    border-bottom: 2px solid #c0c0c0;
}
QStatusBar {
    background-color: #c0c0c0;
    color: #000000;
    border-top: 2px solid #808080;
}
QStatusBar::item {
    border-top: 1px solid #808080;
    border-left: 1px solid #808080;
    border-right: 1px solid #ffffff;
    border-bottom: 1px solid #ffffff;
}
QSplitter::handle {
    background-color: #c0c0c0;
    border-left: 1px solid #ffffff;
    border-right: 1px solid #808080;
    width: 5px;
}
QScrollBar:vertical {
    background: #dfdfdf;
    width: 16px;
    margin: 16px 0 16px 0;
    border-left: 1px solid #808080;
}
QScrollBar::handle:vertical {
    background: #c0c0c0;
    min-height: 20px;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    background: #c0c0c0;
    height: 16px;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
    subcontrol-origin: margin;
}
QScrollBar::add-line:vertical {
    subcontrol-position: bottom;
}
QScrollBar::sub-line:vertical {
    subcontrol-position: top;
}
QScrollBar:horizontal {
    background: #dfdfdf;
    height: 16px;
    margin: 0 16px 0 16px;
    border-top: 1px solid #808080;
}
QScrollBar::handle:horizontal {
    background: #c0c0c0;
    min-width: 20px;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    background: #c0c0c0;
    width: 16px;
    border-top: 2px solid #ffffff;
    border-left: 2px solid #ffffff;
    border-right: 2px solid #404040;
    border-bottom: 2px solid #404040;
    subcontrol-origin: margin;
}
QScrollBar::add-line:horizontal {
    subcontrol-position: right;
}
QScrollBar::sub-line:horizontal {
    subcontrol-position: left;
}
QToolTip {
    background-color: #ffffe1;
    color: #000000;
    border: 1px solid #000000;
    padding: 3px 5px;
}
QCheckBox {
    color: #000000;
    spacing: 6px;
}
QCheckBox::indicator {
    width: 13px;
    height: 13px;
    background-color: #ffffff;
    border-top: 2px solid #808080;
    border-left: 2px solid #808080;
    border-right: 2px solid #ffffff;
    border-bottom: 2px solid #ffffff;
}
QCheckBox::indicator:checked {
    background-color: #000080;
    border: 2px solid #808080;
}
"""


def _build_retro_palette() -> QPalette:
    palette = QPalette()
    face = QColor("#c0c0c0")
    white = QColor("#ffffff")
    black = QColor("#000000")
    shadow = QColor("#808080")
    navy = QColor("#000080")

    palette.setColor(QPalette.Window, face)
    palette.setColor(QPalette.WindowText, black)
    palette.setColor(QPalette.Base, white)
    palette.setColor(QPalette.AlternateBase, QColor("#f4f4f4"))
    palette.setColor(QPalette.ToolTipBase, QColor("#ffffe1"))
    palette.setColor(QPalette.ToolTipText, black)
    palette.setColor(QPalette.Text, black)
    palette.setColor(QPalette.Button, face)
    palette.setColor(QPalette.ButtonText, black)
    palette.setColor(QPalette.BrightText, white)
    palette.setColor(QPalette.Light, white)
    palette.setColor(QPalette.Midlight, QColor("#dfdfdf"))
    palette.setColor(QPalette.Dark, shadow)
    palette.setColor(QPalette.Mid, QColor("#a0a0a0"))
    palette.setColor(QPalette.Shadow, black)
    palette.setColor(QPalette.Highlight, navy)
    palette.setColor(QPalette.HighlightedText, white)
    return palette


def apply_theme(app: QApplication, font_size: int = 10) -> None:
    available = {name.casefold(): name for name in QStyleFactory.keys()}
    if "windows" in available:
        app.setStyle(available["windows"])
    else:
        app.setStyle("Fusion")
    app.setPalette(_build_retro_palette())
    font = QFont()
    font.setFamilies(["Tahoma", "MS Sans Serif", "Microsoft Sans Serif", "DejaVu Sans", "Arial"])
    font.setPointSize(font_size)
    app.setFont(font)
    app.setStyleSheet(STYLESHEET)
