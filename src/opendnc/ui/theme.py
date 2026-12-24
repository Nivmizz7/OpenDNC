"""Thème graphique sombre et industriel d'OpenDNC."""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

STYLESHEET = """
QWidget {
    background-color: #10161d;
    color: #d8e1ea;
}
QMainWindow, QDialog {
    background-color: #10161d;
}
QFrame#Header {
    background-color: #141c25;
    border: 1px solid #2b3948;
}
QLabel#TitleLabel {
    font-size: 16pt;
    font-weight: 600;
    color: #eef4f9;
}
QLabel#SubtitleLabel {
    color: #8fa1b3;
}
QLabel#SectionHint {
    color: #8090a0;
}
QLabel[status="ok"] {
    color: #6fd08c;
    border: 1px solid #2c5d3d;
    background-color: #14261b;
    padding: 4px 8px;
}
QLabel[status="warn"] {
    color: #e4b35a;
    border: 1px solid #6b5226;
    background-color: #2a2113;
    padding: 4px 8px;
}
QLabel[status="off"] {
    color: #9aa8b6;
    border: 1px solid #354354;
    background-color: #18212b;
    padding: 4px 8px;
}
QLabel[status="error"] {
    color: #e07b7b;
    border: 1px solid #6d2f2f;
    background-color: #2b1515;
    padding: 4px 8px;
}
QGroupBox {
    border: 1px solid #2b3948;
    margin-top: 12px;
    padding-top: 8px;
    background-color: #131b24;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: #a9bacb;
    font-weight: 600;
}
QPushButton {
    background-color: #1c2834;
    border: 1px solid #35485b;
    padding: 6px 12px;
    color: #dce6ef;
}
QPushButton:hover {
    background-color: #253647;
    border-color: #4b6782;
}
QPushButton:pressed {
    background-color: #16212c;
}
QPushButton:disabled {
    background-color: #141b22;
    border-color: #232e3a;
    color: #5d6b79;
}
QPushButton[accent="true"] {
    background-color: #1b668f;
    border-color: #3b98c8;
    font-weight: 600;
}
QPushButton[accent="true"]:hover {
    background-color: #2179a7;
}
QPushButton[accent="true"]:disabled {
    background-color: #1a2a34;
    border-color: #2a3d4a;
    color: #5d6b79;
}
QLineEdit, QSpinBox, QComboBox {
    background-color: #0c1218;
    border: 1px solid #334658;
    padding: 5px 7px;
    color: #e2eaf2;
    selection-background-color: #1f5878;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
    border-color: #3f95c5;
}
QTableWidget {
    background-color: #0d141b;
    alternate-background-color: #111a22;
    border: 1px solid #2b3948;
    gridline-color: #1d2833;
    selection-background-color: #1d4c68;
    selection-color: #f2f7fb;
}
QHeaderView::section {
    background-color: #18232e;
    color: #b9c8d6;
    padding: 6px;
    border: 1px solid #2b3948;
    font-weight: 600;
}
QPlainTextEdit, QTextEdit {
    background-color: #0b1016;
    border: 1px solid #2b3948;
    color: #d6e1ea;
    selection-background-color: #1f5878;
}
QTabWidget::pane {
    border: 1px solid #2b3948;
    background-color: #111921;
}
QTabBar::tab {
    background-color: #17212b;
    border: 1px solid #2b3948;
    padding: 6px 14px;
    color: #9fb0c0;
}
QTabBar::tab:selected {
    background-color: #1d2a37;
    color: #eef4f9;
    border-bottom-color: #1d2a37;
}
QStatusBar {
    background-color: #0d1319;
    border-top: 1px solid #2b3948;
    color: #9fb0c0;
}
QSplitter::handle {
    background-color: #1a242f;
}
QToolTip {
    background-color: #18232e;
    color: #e2eaf2;
    border: 1px solid #3b5063;
    padding: 4px;
}
QCheckBox {
    color: #d0dae4;
}
"""


def apply_theme(app: QApplication, font_size: int = 10) -> None:
    app.setStyle("Fusion")
    font = QFont()
    font.setFamilies(["Segoe UI", "DejaVu Sans", "Arial"])
    font.setPointSize(font_size)
    app.setFont(font)
    app.setStyleSheet(STYLESHEET)
