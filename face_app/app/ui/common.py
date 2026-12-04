from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap


def fmt_ts(ts: float, with_date: bool = True) -> str:
    lt = time.localtime(ts)
    h = lt.tm_hour % 12 or 12
    ampm = "ص" if lt.tm_hour < 12 else "م"
    t = f"{h:02d}:{lt.tm_min:02d}:{lt.tm_sec:02d} {ampm}"
    if not with_date:
        return t
    return f"{lt.tm_year}-{lt.tm_mon:02d}-{lt.tm_mday:02d}   {t}"


def fmt_date(ts: float) -> str:
    lt = time.localtime(ts)
    return f"{lt.tm_year}-{lt.tm_mon:02d}-{lt.tm_mday:02d}"


def fmt_dur(sec: float) -> str:
    sec = int(round(max(sec, 0)))
    if sec < 60:
        return f"{sec} ثانية"
    m, s = divmod(sec, 60)
    if m < 60:
        return f"{m} دقيقة {s} ثانية"
    h, m = divmod(m, 60)
    return f"{h} ساعة {m} دقيقة"


def cv_to_pixmap(img: np.ndarray) -> QPixmap:
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


def load_pixmap(path: Path, size: int | None = None) -> QPixmap | None:
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if img is None:
        return None
    pm = cv_to_pixmap(img)
    if size:
        pm = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.SmoothTransformation)
    return pm


def apply_dark_theme(app) -> None:
    from PySide6.QtGui import QColor, QPalette
    app.setStyle("Fusion")
    pal = QPalette()
    bg, base, text = QColor("#1e2228"), QColor("#23272e"), QColor("#e6e6e6")
    pal.setColor(QPalette.ColorRole.Window, bg)
    pal.setColor(QPalette.ColorRole.WindowText, text)
    pal.setColor(QPalette.ColorRole.Base, base)
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor("#272c34"))
    pal.setColor(QPalette.ColorRole.Text, text)
    pal.setColor(QPalette.ColorRole.Button, QColor("#2a2f37"))
    pal.setColor(QPalette.ColorRole.ButtonText, text)
    pal.setColor(QPalette.ColorRole.Highlight, QColor("#2f6fde"))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("white"))
    pal.setColor(QPalette.ColorRole.ToolTipBase, base)
    pal.setColor(QPalette.ColorRole.ToolTipText, text)
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor("#7d8590"))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)


STYLE = """
QWidget { font-family: 'Segoe UI', Tahoma, Arial; font-size: 10pt; }
QMainWindow, QWidget#root { background: #1e2228; color: #e6e6e6; }
QTabWidget::pane { border: 1px solid #333a44; }
QTabBar::tab { background: #2a2f37; color: #cfd3da; padding: 8px 22px; margin: 2px; border-radius: 4px; }
QTabBar::tab:selected { background: #2f6fde; color: white; }
QLabel { color: #e6e6e6; }
QPushButton { background: #2f6fde; color: white; border: none; padding: 7px 14px; border-radius: 4px; }
QPushButton:hover { background: #3f7ff0; }
QPushButton:disabled { background: #4a505a; color: #9aa0a8; }
QPushButton#danger { background: #c0392b; }
QPushButton#danger:hover { background: #d84a3b; }
QPushButton#secondary { background: #3a414c; }
QPushButton#secondary:hover { background: #48505c; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QDateTimeEdit, QPlainTextEdit {
    background: #2a2f37; color: #e6e6e6; border: 1px solid #3c434e; border-radius: 4px; padding: 4px; }
QTableWidget, QListWidget { background: #23272e; color: #e6e6e6; gridline-color: #333a44;
    alternate-background-color: #272c34; selection-background-color: #2f6fde; }
QHeaderView::section { background: #2a2f37; color: #cfd3da; padding: 5px; border: none; }
QGroupBox { border: 1px solid #3c434e; border-radius: 6px; margin-top: 12px; padding-top: 8px; color: #cfd3da; }
QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top right; padding: 0 8px; }
QCheckBox { color: #e6e6e6; }
QScrollArea { border: none; }
"""
