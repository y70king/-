"""شاشة البث المباشر: 8 كامرات مع مربعات الوجوه وأرقامها + آخر المشاهدات."""
from __future__ import annotations

import time

import cv2
import numpy as np
from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from .common import cv_to_pixmap, fmt_ts, load_pixmap


class CameraTile(QFrame):
    double_clicked = Signal(int)

    def __init__(self, index: int, name: str):
        super().__init__()
        self.index = index
        self.setStyleSheet("QFrame { background: #111418; border: 1px solid #333a44; border-radius: 4px; }")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 2, 2, 2)
        lay.setSpacing(2)
        self.title = QLabel(name)
        self.title.setStyleSheet("border: none; font-weight: bold; padding: 2px 6px;")
        self.view = QLabel("لا يوجد بث")
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.view.setStyleSheet("border: none; color: #7d8590;")
        self.view.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.view.setMinimumSize(160, 90)
        lay.addWidget(self.title)
        lay.addWidget(self.view, 1)

    def set_name(self, name: str, status: str = "") -> None:
        self.title.setText(f"{name}   —   {status}" if status else name)

    def mouseDoubleClickEvent(self, e):  # noqa: N802
        self.double_clicked.emit(self.index)


class LiveView(QWidget):
    start_stop = Signal()
    open_person = Signal(int)

    def __init__(self):
        super().__init__()
        root = QHBoxLayout(self)

        left = QVBoxLayout()
        bar = QHBoxLayout()
        self.btn = QPushButton("▶  تشغيل المراقبة")
        self.btn.setMinimumWidth(170)
        self.btn.clicked.connect(self.start_stop.emit)
        self.stats = QLabel("")
        self.stats.setStyleSheet("font-size: 11pt;")
        bar.addWidget(self.btn)
        bar.addSpacing(20)
        bar.addWidget(self.stats, 1)
        left.addLayout(bar)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(4)
        self.grid.setContentsMargins(0, 0, 0, 0)
        left.addWidget(self.grid_host, 1)
        hint = QLabel("دبل كلك على أي كامرة لتكبيرها، ودبل كلك مرة ثانية للرجوع.")
        hint.setStyleSheet("color: #7d8590;")
        left.addWidget(hint)
        root.addLayout(left, 4)

        right = QVBoxLayout()
        lbl = QLabel("آخر المشاهدات")
        lbl.setStyleSheet("font-size: 12pt; font-weight: bold;")
        right.addWidget(lbl)
        self.events = QListWidget()
        self.events.setIconSize(QSize(56, 56))
        self.events.setMinimumWidth(270)
        self.events.itemDoubleClicked.connect(
            lambda it: self.open_person.emit(int(it.data(Qt.ItemDataRole.UserRole))))
        right.addWidget(self.events, 1)
        root.addLayout(right, 1)

        self.tiles: list[CameraTile] = []
        self._focused: int | None = None
        self._recent: dict[int, float] = {}

    def set_cameras(self, names: list[tuple[int, str]]) -> None:
        for t in self.tiles:
            t.setParent(None)
            t.deleteLater()
        self.tiles = []
        self._focused = None
        cols = 4 if len(names) > 4 else max(len(names), 1)
        for i, (idx, name) in enumerate(names):
            t = CameraTile(idx, name)
            t.double_clicked.connect(self._toggle_focus)
            self.grid.addWidget(t, i // cols, i % cols)
            self.tiles.append(t)

    def _toggle_focus(self, index: int) -> None:
        if self._focused is None:
            self._focused = index
            for t in self.tiles:
                t.setVisible(t.index == index)
        else:
            self._focused = None
            for t in self.tiles:
                t.setVisible(True)

    def set_running(self, running: bool) -> None:
        self.btn.setText("■  إيقاف المراقبة" if running else "▶  تشغيل المراقبة")
        self.btn.setObjectName("danger" if running else "")
        self.btn.style().unpolish(self.btn)
        self.btn.style().polish(self.btn)

    def update_frames(self, readers, overlays) -> None:
        by_idx = {r.index: r for r in readers}
        now = time.time()
        for t in self.tiles:
            if not t.isVisible():
                continue
            r = by_idx.get(t.index)
            if r is None:
                t.set_name(t.title.text().split("   —")[0], "متوقف")
                continue
            t.set_name(r.cam_name, r.status)
            frame, ts, _ = r.latest()
            if frame is None:
                continue
            tw, th = max(t.view.width(), 2), max(t.view.height(), 2)
            h, w = frame.shape[:2]
            scale = min(tw / w, th / h)
            img = cv2.resize(frame, (max(int(w * scale), 1), max(int(h * scale), 1)),
                             interpolation=cv2.INTER_AREA)
            ov = overlays.get(t.index)
            if ov is not None and now - ov.ts < 1.5:
                for bbox, label, is_new in ov.boxes:
                    x1, y1, x2, y2 = (np.asarray(bbox) * scale).astype(int)
                    color = (0, 165, 255) if is_new else ((0, 200, 0) if label != "?" else (160, 160, 160))
                    cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
                    if label != "?":
                        (tw2, th2), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.55, 2)
                        cv2.rectangle(img, (x1, max(y1 - th2 - 8, 0)), (x1 + tw2 + 6, y1), color, -1)
                        cv2.putText(img, label, (x1 + 3, max(y1 - 5, th2)), cv2.FONT_HERSHEY_SIMPLEX,
                                    0.55, (0, 0, 0), 2, cv2.LINE_AA)
            if now - ts > 5:
                cv2.putText(img, "NO SIGNAL", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
            t.view.setPixmap(cv_to_pixmap(img))

    def should_show(self, pid: int) -> bool:
        return time.time() - self._recent.get(pid, 0) >= 30

    def add_event(self, pid: int, name: str, cam: str, face_path, is_new: bool) -> None:
        now = time.time()
        # ما نكرر نفس الشخص بالقائمة أكثر من مرة كل 30 ثانية
        if not is_new and now - self._recent.get(pid, 0) < 30:
            return
        self._recent[pid] = now
        title = f"#{pid}" + (f"  {name}" if name else "")
        text = f"{title}{'   (جديد)' if is_new else ''}\n{cam}\n{fmt_ts(now, with_date=False)}"
        it = QListWidgetItem(text)
        pm = load_pixmap(face_path, 56)
        if pm is not None:
            it.setIcon(QIcon(pm))
        it.setData(Qt.ItemDataRole.UserRole, pid)
        if is_new:
            it.setForeground(Qt.GlobalColor.yellow)
        self.events.insertItem(0, it)
        while self.events.count() > 200:
            self.events.takeItem(self.events.count() - 1)
