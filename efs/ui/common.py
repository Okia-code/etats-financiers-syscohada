"""Éléments graphiques partagés."""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QFrame, QVBoxLayout

PRIMARY = "#1F4E79"
ACCENT = "#2E75B6"
TOTAL_BG = QColor("#DDEBF7")
MAJOR_BG = QColor("#BDD7EE")
SECTION_BG = QColor("#F2F2F2")
OVERRIDE_FG = QColor("#C55A11")
STATUS_COLORS = {"ok": QColor("#2E7D32"), "warn": QColor("#E65100"), "err": QColor("#C62828")}
STATUS_LABELS = {"ok": "✔ Conforme", "warn": "⚠ À vérifier", "err": "✖ Anomalie"}

STYLESHEET = f"""
QMainWindow, QWidget#page {{ background: #F7F9FC; }}
QListWidget#nav {{
    background: {PRIMARY}; color: white; border: none; font-size: 13px; padding-top: 6px;
}}
QListWidget#nav::item {{ padding: 10px 14px; border-left: 4px solid transparent; }}
QListWidget#nav::item:selected {{ background: #163A5B; border-left: 4px solid #9DC3E6; color: white; }}
QListWidget#nav::item:hover {{ background: #2A5F8F; }}
QLabel#title {{ font-size: 18px; font-weight: bold; color: {PRIMARY}; }}
QLabel#subtitle {{ color: #555; }}
QFrame#card {{ background: white; border: 1px solid #D6DEE8; border-radius: 8px; }}
QLabel#cardTitle {{ color: #555; font-size: 11px; }}
QLabel#cardValue {{ color: {PRIMARY}; font-size: 18px; font-weight: bold; }}
QLabel#cardSub {{ color: #777; font-size: 11px; }}
QTableView, QTableWidget {{
    background: white; gridline-color: #E1E6EE; selection-background-color: #CFE2F3;
    selection-color: black; border: 1px solid #D6DEE8;
}}
QHeaderView::section {{
    background: {PRIMARY}; color: white; padding: 5px; border: none; border-right: 1px solid #2A5F8F;
    font-weight: bold;
}}
QPushButton {{
    background: white; border: 1px solid #B7C4D4; border-radius: 4px; padding: 5px 12px;
}}
QPushButton:hover {{ background: #EAF1FA; }}
QPushButton#primary {{ background: {ACCENT}; color: white; border: 1px solid {ACCENT}; }}
QPushButton#primary:hover {{ background: {PRIMARY}; }}
QToolBar {{ background: white; border-bottom: 1px solid #D6DEE8; spacing: 4px; padding: 3px; }}
QToolButton {{ padding: 4px 8px; }}
QLineEdit, QDateEdit, QSpinBox, QComboBox {{
    background: white; border: 1px solid #B7C4D4; border-radius: 3px; padding: 4px;
}}
QGroupBox {{ font-weight: bold; color: {PRIMARY}; border: 1px solid #D6DEE8; border-radius: 6px;
    margin-top: 12px; background: white; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; }}
QStatusBar {{ background: white; border-top: 1px solid #D6DEE8; }}
"""


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = app.palette()
    pal.setColor(QPalette.Window, QColor("#F7F9FC"))
    pal.setColor(QPalette.Base, QColor("white"))
    pal.setColor(QPalette.AlternateBase, QColor("#F5F8FC"))
    pal.setColor(QPalette.Text, QColor("#111"))
    pal.setColor(QPalette.WindowText, QColor("#111"))
    pal.setColor(QPalette.Button, QColor("white"))
    pal.setColor(QPalette.ButtonText, QColor("#111"))
    pal.setColor(QPalette.Highlight, QColor("#CFE2F3"))
    pal.setColor(QPalette.HighlightedText, QColor("black"))
    app.setPalette(pal)
    f = QFont("Segoe UI", 9)
    app.setFont(f)
    app.setStyleSheet(STYLESHEET)


def fmt_amount(v, blank_zero=True) -> str:
    if v is None:
        return ""
    r = round(v)
    if r == 0 and blank_zero:
        return "-"
    s = f"{abs(r):,.0f}".replace(",", " ")
    return f"-{s}" if r < 0 else s


def parse_amount(text: str) -> float:
    t = text.strip().replace(" ", "").replace(" ", "").replace(" ", "")
    neg = t.startswith("(") and t.endswith(")")
    t = t.strip("()").replace(",", ".")
    if t in ("", "-"):
        return 0.0
    v = float(t)
    return -v if neg else v


def title_block(title: str, subtitle: str = "") -> QFrame:
    w = QFrame()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("title")
    lay.addWidget(t)
    if subtitle:
        s = QLabel(subtitle)
        s.setObjectName("subtitle")
        s.setWordWrap(True)
        lay.addWidget(s)
    return w


def card(title: str, value: str, sub: str = "", color: str | None = None) -> QFrame:
    f = QFrame()
    f.setObjectName("card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(14, 10, 14, 10)
    a = QLabel(title)
    a.setObjectName("cardTitle")
    b = QLabel(value)
    b.setObjectName("cardValue")
    if color:
        b.setStyleSheet(f"color: {color};")
    lay.addWidget(a)
    lay.addWidget(b)
    if sub:
        c = QLabel(sub)
        c.setObjectName("cardSub")
        lay.addWidget(c)
    return f
