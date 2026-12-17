"""Apparence du Studio : gris neutres, sans teinte, pour ne pas fausser la perception des couleurs du thème."""
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication, QStyleFactory

BG, PANEL, FIELD, LINE = "#232323", "#2c2c2c", "#1b1b1b", "#3c3c3c"
TEXT, SOFT, FAINT = "#e8e8e8", "#a2a2a2", "#6f6f6f"
WARN, ERR, OK = "#c9a35a", "#d16b62", "#86ad86"         # peu saturées, réservées aux contrôles

QSS = f"""
QMainWindow, QWidget#left, QWidget#right {{ background: {BG}; }}
QWidget#leftInner {{ background: {BG}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea#screenArea {{ background: #161616; border: 1px solid {LINE}; border-radius: 8px; }}
QScrollArea#screenArea > QWidget > QWidget {{ background: #161616; }}
QLabel {{ color: {TEXT}; }}
QLabel#section {{ color: {SOFT}; font-size: 11px; font-weight: 600; letter-spacing: 1.5px; padding-top: 6px; }}
QLabel#rowTitle {{ font-size: 15px; font-weight: 600; }}
QLabel#fieldTitle {{ color: {SOFT}; }}
QLabel#hint, QLabel#barLabel {{ color: {SOFT}; }}
QLabel#ident {{ color: {FAINT}; font-family: "Consolas", "DejaVu Sans Mono", monospace; }}
QLabel#issue {{ color: {TEXT}; }}
QLabel#dot_warn {{ color: {WARN}; }}
QLabel#dot_err {{ color: {ERR}; }}
QLabel#dot_ok {{ color: {OK}; }}
QLabel#badge {{ font-size: 14px; font-weight: 600; }}
QLabel#status {{ color: {SOFT}; }}
QFrame#sep {{ background: {LINE}; max-height: 1px; min-height: 1px; border: none; }}
QLineEdit, QPlainTextEdit, QComboBox {{
    background: {FIELD}; color: {TEXT}; border: 1px solid {LINE}; border-radius: 6px;
    padding: 6px 8px; selection-background-color: #555; selection-color: #fff; }}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus {{ border-color: #777; }}
QLineEdit#big {{ font-size: 16px; padding: 8px 10px; }}
QLineEdit#hex {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 14px; }}
QPlainTextEdit {{ font-family: "Consolas", "DejaVu Sans Mono", monospace; font-size: 12px; color: #cfcfcf; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; color: {TEXT}; selection-background-color: #4a4a4a; border: 1px solid {LINE}; }}
QPushButton, QToolButton {{
    background: #383838; color: {TEXT}; border: 1px solid #474747; border-radius: 6px; padding: 7px 14px; }}
QPushButton:hover, QToolButton:hover {{ background: #424242; border-color: #5a5a5a; }}
QPushButton:pressed, QToolButton:pressed {{ background: #303030; }}
QPushButton#small {{ padding: 3px 10px; font-size: 12px; }}
QPushButton#seg {{ padding: 6px 4px; }}
QPushButton#seg:checked, QToolButton#tex:checked {{ background: #555; border-color: #8a8a8a; }}
QToolButton#tex {{ padding: 4px; font-size: 11px; }}
QSlider::groove:horizontal {{ height: 4px; background: #3a3a3a; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #bdbdbd; width: 14px; margin: -6px 0; border-radius: 7px; }}
QPushButton#flat {{ background: transparent; border: none; color: {SOFT}; text-align: left; padding: 4px 0; }}
QPushButton#flat:hover {{ color: {TEXT}; }}
QMenuBar {{ background: {BG}; color: {TEXT}; }}
QMenuBar::item:selected {{ background: #3a3a3a; }}
QMenu {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE}; }}
QMenu::item:selected {{ background: #454545; }}
QSplitter::handle {{ background: {BG}; width: 8px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #444; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; }}
QScrollBar::handle:horizontal {{ background: #444; border-radius: 4px; min-width: 30px; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE}; }}
"""


def apply(app: QApplication):
    app.setStyle(QStyleFactory.create("Fusion"))
    p = QPalette()
    for role, c in ((QPalette.ColorRole.Window, BG), (QPalette.ColorRole.WindowText, TEXT),
                    (QPalette.ColorRole.Base, FIELD), (QPalette.ColorRole.AlternateBase, PANEL),
                    (QPalette.ColorRole.Text, TEXT), (QPalette.ColorRole.Button, "#383838"),
                    (QPalette.ColorRole.ButtonText, TEXT), (QPalette.ColorRole.Highlight, "#5a5a5a"),
                    (QPalette.ColorRole.HighlightedText, "#ffffff"), (QPalette.ColorRole.ToolTipBase, PANEL),
                    (QPalette.ColorRole.ToolTipText, TEXT), (QPalette.ColorRole.PlaceholderText, FAINT)):
        p.setColor(role, QColor(c))
    app.setPalette(p)
    app.setStyleSheet(QSS)
