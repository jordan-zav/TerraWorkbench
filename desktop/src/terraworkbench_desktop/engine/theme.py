"""Graphite/cyan and clean editorial Qt6 appearances."""

from dataclasses import dataclass

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True)
class Theme:
    base: str
    panel: str
    raised: str
    hover: str
    border: str
    text: str
    muted: str
    accent: str
    accent_text: str
    selection: str
    success: str
    warning: str
    error: str


THEMES = {
    "dark": Theme("#161c23", "#1d252e", "#27333f", "#334756", "#3b4b5b",
                  "#edf4fa", "#b1c3d4", "#5ce1e6", "#10242e", "#2a5364",
                  "#9ee6b8", "#ffce79", "#ff9b9f"),
    "light": Theme("#fbfcfe", "#edf2f7", "#ffffff", "#e0edf3", "#b9c9d8",
                   "#192c3b", "#465d71", "#006971", "#ffffff", "#cce9ef",
                   "#1d6545", "#774b00", "#a5222b"),
}


def stylesheet(name: str = "dark") -> str:
    c = THEMES[name]
    return f"""
QWidget {{ color: {c.text}; font-size: 10pt; }}
QMainWindow, QDialog, QMenuBar, QStatusBar {{ background: {c.panel}; }}
QToolBar {{ background: {c.panel}; border: none; spacing: 4px; padding: 3px; }}
QMenu {{ background: {c.raised}; border: 1px solid {c.border}; padding: 4px; }}
QMenu::item {{ padding: 5px 22px; }}
QMenu::item:selected, QMenuBar::item:selected {{ background: {c.selection}; }}
QToolTip {{ color: {c.text}; background: {c.raised}; border: 1px solid {c.border}; }}
QMainWindow::separator {{ background: {c.border}; width: 3px; height: 3px; }}
QMainWindow::separator:hover {{ background: {c.accent}; }}
QDockWidget::title {{ background: {c.raised}; padding: 6px; font-weight: 600; }}
QTabWidget::pane {{ border: 1px solid {c.border}; }}
QTabBar::tab {{ background: {c.panel}; padding: 5px 11px; }}
QTabBar::tab:selected {{ background: {c.raised}; border-bottom: 2px solid {c.accent}; }}
QPushButton, QToolButton, QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{
  background: {c.raised}; border: 1px solid {c.border}; border-radius: 4px;
  padding: 4px 7px; min-height: 16px; selection-background-color: {c.selection};
}}
QPushButton:hover, QToolButton:hover {{ background: {c.hover}; }}
QPushButton:default, QToolButton:checked {{ background: {c.accent}; color: {c.accent_text}; }}
QPushButton:disabled, QToolButton:disabled, QLabel:disabled {{ color: {c.muted}; }}
QLineEdit:focus, QComboBox:focus, QPushButton:focus, QToolButton:focus,
QSpinBox:focus, QDoubleSpinBox:focus, QTableView:focus {{ border: 1px solid {c.accent}; }}
QTableView, QTreeView, QListView, QPlainTextEdit, QTextEdit {{
  background: {c.base}; alternate-background-color: {c.panel};
  border: 1px solid {c.border}; gridline-color: {c.border};
  selection-background-color: {c.selection}; selection-color: {c.text};
}}
QHeaderView::section {{
  background: {c.raised}; padding: 3px 7px;
  border: none; border-bottom: 1px solid {c.border}; border-right: 1px solid {c.border};
}}
QScrollBar:vertical, QScrollBar:horizontal {{ background: {c.panel}; margin: 0; }}
QScrollBar:vertical {{ width: 10px; }}
QScrollBar:horizontal {{ height: 10px; }}
QScrollBar::handle {{ background: {c.border}; border-radius: 4px; min-height: 24px; min-width: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QProgressBar {{
  border: 1px solid {c.border}; border-radius: 4px;
  text-align: center; background: {c.base};
}}
QProgressBar::chunk {{ background: {c.selection}; }}
QLabel[badge="crs"], QLabel[badge="unit"], QLabel[badge="status"] {{
  border: 1px solid {c.border}; background: {c.raised};
  border-radius: 4px; padding: 2px 6px; color: {c.muted};
}}
QLabel[severity="ok"] {{ color: {c.success}; }}
QLabel[severity="warning"] {{ color: {c.warning}; }}
QLabel[severity="error"] {{ color: {c.error}; }}
"""


def apply_theme(app: QApplication, name: str = "dark") -> None:
    """Apply native widget colors as well as the application stylesheet."""
    c = THEMES[name]
    app.setStyle("Fusion")
    palette = QPalette()
    for role, color in {
        QPalette.ColorRole.Window: c.panel,
        QPalette.ColorRole.WindowText: c.text,
        QPalette.ColorRole.Base: c.base,
        QPalette.ColorRole.AlternateBase: c.panel,
        QPalette.ColorRole.Text: c.text,
        QPalette.ColorRole.Button: c.raised,
        QPalette.ColorRole.ButtonText: c.text,
        QPalette.ColorRole.Highlight: c.selection,
        QPalette.ColorRole.HighlightedText: c.text,
        QPalette.ColorRole.Link: c.accent,
    }.items():
        palette.setColor(role, QColor(color))
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text, QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor(c.muted))
    app.setPalette(palette)
    font = QFont(app.font())
    font.setPointSize(10)
    app.setFont(font)
    app.setStyleSheet(stylesheet(name))
