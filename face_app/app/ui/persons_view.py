"""شاشة الأشخاص: كل وجه محفوظ برقم، وأوقات ظهوره بالضبط، مع فلترة بالوقت والكامرة."""
from __future__ import annotations

import csv
import time

from PySide6.QtCore import QDateTime, QSize, Qt, QTime, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDateTimeEdit,
                               QFileDialog, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
                               QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSplitter,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..store import Store
from .common import fmt_dur, fmt_ts, load_pixmap


def _item(text: str, data=None, sort_key=None) -> QTableWidgetItem:
    it = QTableWidgetItem(text)
    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
    if data is not None:
        it.setData(Qt.ItemDataRole.UserRole, data)
    return it


class PersonsView(QWidget):
    search_by_image = Signal()

    def __init__(self, store: Store):
        super().__init__()
        self.store = store
        self.current_pid: int | None = None
        self._icon_cache: dict[int, tuple[float, QIcon]] = {}
        self._camera_names: list[tuple[int, str]] = []

        root = QVBoxLayout(self)

        # ---------- شريط البحث والفلترة
        f1 = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("ابحث برقم الشخص أو الاسم...")
        self.search.returnPressed.connect(self.refresh)
        self.cam_combo = QComboBox()
        self.use_time = QCheckBox("فلترة بالوقت:")
        now = QDateTime.currentDateTime()
        self.t_from = QDateTimeEdit(now.addSecs(-3600))
        self.t_to = QDateTimeEdit(now)
        for w in (self.t_from, self.t_to):
            # Qt يقلب ترتيب أجزاء التاريخ لما الواجهة عربية، فنعطيه الصيغة مقلوبة حتى تطلع صحيحة
            rtl = QApplication.isRightToLeft()
            w.setDisplayFormat("mm:HH  dd-MM-yyyy" if rtl else "yyyy-MM-dd  HH:mm")
            w.setCalendarPopup(True)
            w.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        btn_search = QPushButton("بحث")
        btn_search.clicked.connect(self.refresh)
        btn_today = QPushButton("اليوم")
        btn_today.setObjectName("secondary")
        btn_today.clicked.connect(self._set_today)
        btn_img = QPushButton("بحث بصورة")
        btn_img.setObjectName("secondary")
        btn_img.clicked.connect(self.search_by_image.emit)
        f1.addWidget(self.search, 2)
        f1.addWidget(QLabel("الكامرة:"))
        f1.addWidget(self.cam_combo)
        f1.addWidget(self.use_time)
        f1.addWidget(QLabel("من"))
        f1.addWidget(self.t_from)
        f1.addWidget(QLabel("إلى"))
        f1.addWidget(self.t_to)
        f1.addWidget(btn_today)
        f1.addWidget(btn_search)
        f1.addWidget(btn_img)
        root.addLayout(f1)
        hint = QLabel("حتى تعرف منو ظهر بمقطع معيّن بتسجيل الـ DVR: فعّل «فلترة بالوقت» وحدد وقت المقطع والكامرة، "
                      "يطلعلك كل الأشخاص اللي ظهروا بهذاك الوقت.")
        hint.setStyleSheet("color: #7d8590;")
        hint.setWordWrap(True)
        root.addWidget(hint)

        split = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(split, 1)

        # ---------- قائمة الأشخاص
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        self.count_lbl = QLabel("")
        ll.addWidget(self.count_lbl)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["الصورة / الرقم", "الاسم", "أول ظهور", "آخر ظهور", "مرات الظهور"])
        self.table.setIconSize(QSize(64, 64))
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(70)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self._on_select)
        ll.addWidget(self.table, 1)
        split.addWidget(left)

        # ---------- تفاصيل الشخص
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        self.photo = QLabel()
        self.photo.setFixedSize(170, 170)
        self.photo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.photo.setStyleSheet("background: #111418; border: 1px solid #333a44;")
        info = QVBoxLayout()
        self.pid_lbl = QLabel("اختر شخص من القائمة")
        self.pid_lbl.setStyleSheet("font-size: 18pt; font-weight: bold; color: #5aa0ff;")
        self.seen_lbl = QLabel("")
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("اكتب اسم الشخص هنا ثم اضغط «حفظ» — بعدها تكدر تبحث عنه بالاسم")
        self.name_edit.returnPressed.connect(self._save_person)
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setPlaceholderText("ملاحظات")
        self.notes_edit.setMaximumHeight(60)
        self.notify_chk = QCheckBox("🔔 أرسل تنبيه تلكرام لما يدخل هذا الشخص")
        btns = QHBoxLayout()
        self.btn_save = QPushButton("حفظ")
        self.btn_save.clicked.connect(self._save_person)
        self.btn_merge = QPushButton("دمج مع رقم آخر")
        self.btn_merge.setObjectName("secondary")
        self.btn_merge.clicked.connect(self._merge)
        self.btn_export = QPushButton("تصدير الأوقات")
        self.btn_export.setObjectName("secondary")
        self.btn_export.clicked.connect(self._export)
        self.btn_del = QPushButton("حذف")
        self.btn_del.setObjectName("danger")
        self.btn_del.clicked.connect(self._delete)
        for b in (self.btn_save, self.btn_merge, self.btn_export, self.btn_del):
            btns.addWidget(b)
        info.addWidget(self.pid_lbl)
        info.addWidget(self.seen_lbl)
        info.addWidget(self.name_edit)
        info.addWidget(self.notes_edit)
        info.addWidget(self.notify_chk)
        info.addLayout(btns)
        top.addWidget(self.photo)
        top.addLayout(info, 1)
        rl.addLayout(top)

        lbl = QLabel("أوقات الظهور")
        lbl.setStyleSheet("font-size: 12pt; font-weight: bold; margin-top: 6px;")
        rl.addWidget(lbl)
        bottom = QHBoxLayout()
        self.sight = QTableWidget(0, 5)
        self.sight.setHorizontalHeaderLabels(["التاريخ", "من الساعة", "إلى الساعة", "المدة", "الكامرة"])
        self.sight.verticalHeader().setVisible(False)
        self.sight.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.sight.setAlternatingRowColors(True)
        sh = self.sight.horizontalHeader()
        sh.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.sight.itemSelectionChanged.connect(self._on_sight_select)
        self.snap = QLabel()
        self.snap.setFixedSize(170, 170)
        self.snap.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.snap.setStyleSheet("background: #111418; border: 1px solid #333a44;")
        bottom.addWidget(self.sight, 1)
        bottom.addWidget(self.snap, 0, Qt.AlignmentFlag.AlignTop)
        rl.addLayout(bottom, 1)
        split.addWidget(right)
        split.setSizes([520, 680])

        self._set_detail_enabled(False)
        self.auto_timer = QTimer(self)
        self.auto_timer.timeout.connect(self._auto_refresh)
        self.auto_timer.start(15000)

    # ------------------------------------------------------------------
    def set_cameras(self, cams: list[tuple[int, str]]) -> None:
        self._camera_names = cams
        cur = self.cam_combo.currentData()
        self.cam_combo.clear()
        self.cam_combo.addItem("كل الكامرات", None)
        for idx, name in cams:
            self.cam_combo.addItem(name, idx)
        i = self.cam_combo.findData(cur)
        self.cam_combo.setCurrentIndex(max(i, 0))

    def _filters(self):
        t_from = t_to = None
        if self.use_time.isChecked():
            t_from = self.t_from.dateTime().toSecsSinceEpoch()
            t_to = self.t_to.dateTime().toSecsSinceEpoch()
        return t_from, t_to, self.cam_combo.currentData()

    def _set_today(self) -> None:
        now = QDateTime.currentDateTime()
        start = QDateTime(now.date(), QTime(0, 0))
        self.t_from.setDateTime(start)
        self.t_to.setDateTime(now.addSecs(60))
        self.use_time.setChecked(True)
        self.refresh()

    def _icon(self, pid: int) -> QIcon | None:
        p = self.store.face_image_path(pid)
        try:
            mtime = p.stat().st_mtime
        except OSError:
            return None
        c = self._icon_cache.get(pid)
        if c and c[0] == mtime:
            return c[1]
        pm = load_pixmap(p, 64)
        if pm is None:
            return None
        icon = QIcon(pm)
        self._icon_cache[pid] = (mtime, icon)
        return icon

    def _auto_refresh(self) -> None:
        if self.isVisible() and not self.table.verticalScrollBar().isSliderDown():
            self.refresh(keep_scroll=True)

    def refresh(self, keep_scroll: bool = False) -> None:
        t_from, t_to, cam = self._filters()
        rows = self.store.list_persons(self.search.text(), t_from, t_to, cam)
        scroll = self.table.verticalScrollBar().value()
        sel = self.current_pid
        self.table.blockSignals(True)
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(rows))
        select_row = -1
        for i, (pid, name, first, last, cnt, _notes, notify) in enumerate(rows):
            it = _item(f"#{pid}", pid)
            icon = self._icon(pid)
            if icon is not None:
                it.setIcon(icon)
            self.table.setItem(i, 0, it)
            self.table.setItem(i, 1, _item((name or "—") + ("   🔔" if notify else "")))
            self.table.setItem(i, 2, _item(fmt_ts(first)))
            self.table.setItem(i, 3, _item(fmt_ts(last)))
            self.table.setItem(i, 4, _item(str(cnt)))
            if pid == sel:
                select_row = i
        self.table.blockSignals(False)
        total, today_p, _ = self.store.stats()
        self.count_lbl.setText(f"النتائج: {len(rows)}     |     مجموع الأشخاص المحفوظين: {total}     |     ظهروا اليوم: {today_p}")
        if select_row >= 0:
            self.table.blockSignals(True)
            self.table.selectRow(select_row)
            self.table.blockSignals(False)
            self._load_sightings()
        if keep_scroll:
            self.table.verticalScrollBar().setValue(scroll)

    def show_person(self, pid: int) -> None:
        self.search.setText(str(pid))
        self.use_time.setChecked(False)
        self.cam_combo.setCurrentIndex(0)
        self.current_pid = pid
        self.refresh()
        self._show_details(pid)

    # ------------------------------------------------------------------
    def _set_detail_enabled(self, on: bool) -> None:
        for w in (self.name_edit, self.notes_edit, self.notify_chk, self.btn_save, self.btn_merge, self.btn_del, self.btn_export):
            w.setEnabled(on)

    def _on_select(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        pid = self.table.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        self._show_details(int(pid))

    def _show_details(self, pid: int) -> None:
        p = self.store.get_person(pid)
        if p is None:
            self.current_pid = None
            self.pid_lbl.setText("اختر شخص من القائمة")
            self._set_detail_enabled(False)
            return
        self.current_pid = pid
        _, name, first, last, notes, notify = p
        self.pid_lbl.setText(f"#{pid}   {name}" if name else f"شخص رقم #{pid}")
        self.notify_chk.setChecked(bool(notify))
        self.seen_lbl.setText(f"أول ظهور: {fmt_ts(first)}\nآخر ظهور: {fmt_ts(last)}")
        self.name_edit.setText(name)
        self.notes_edit.setPlainText(notes)
        pm = load_pixmap(self.store.face_image_path(pid), 166)
        self.photo.setPixmap(pm) if pm else self.photo.setText("لا توجد صورة")
        self._set_detail_enabled(True)
        self._load_sightings()

    def _load_sightings(self) -> None:
        if self.current_pid is None:
            return
        t_from, t_to, cam = self._filters()
        rows = self.store.get_sightings(self.current_pid, t_from, t_to, cam)
        self.sight.setRowCount(len(rows))
        for i, (sid, cam_name, start, end, snap, _ci) in enumerate(rows):
            lt = time.localtime(start)
            self.sight.setItem(i, 0, _item(f"{lt.tm_year}-{lt.tm_mon:02d}-{lt.tm_mday:02d}", snap))
            self.sight.setItem(i, 1, _item(fmt_ts(start, with_date=False)))
            self.sight.setItem(i, 2, _item(fmt_ts(end, with_date=False)))
            self.sight.setItem(i, 3, _item(fmt_dur(end - start)))
            self.sight.setItem(i, 4, _item(cam_name))
        self.snap.clear()

    def _on_sight_select(self) -> None:
        rows = self.sight.selectionModel().selectedRows()
        if not rows:
            return
        rel = self.sight.item(rows[0].row(), 0).data(Qt.ItemDataRole.UserRole)
        pm = load_pixmap(self.store.snapshot_path(rel), 166) if rel else None
        if pm:
            self.snap.setPixmap(pm)
        else:
            self.snap.setText("لا توجد صورة")

    def _save_person(self) -> None:
        if self.current_pid is None:
            return
        self.store.update_person(self.current_pid, self.name_edit.text(), self.notes_edit.toPlainText(),
                                 self.notify_chk.isChecked())
        name = self.name_edit.text().strip()
        self.pid_lbl.setText(f"#{self.current_pid}   {name}" if name else f"شخص رقم #{self.current_pid}")
        self.refresh(keep_scroll=True)

    def _merge(self) -> None:
        if self.current_pid is None:
            return
        src = self.current_pid
        dst, ok = QInputDialog.getInt(
            self, "دمج", f"إذا الشخص #{src} هو نفسه شخص ثاني تكرر،\nاكتب رقم الشخص الأصلي حتى ينضم له:",
            1, 1, 10 ** 9)
        if not ok or dst == src:
            return
        if self.store.get_person(dst) is None:
            QMessageBox.warning(self, "دمج", f"ماكو شخص بالرقم #{dst}")
            return
        if QMessageBox.question(self, "تأكيد", f"دمج #{src} داخل #{dst}؟ كل أوقات ظهور #{src} تنتقل إلى #{dst}.") \
                != QMessageBox.StandardButton.Yes:
            return
        self.store.merge(src, dst)
        self._icon_cache.pop(dst, None)
        self.show_person(dst)

    def _delete(self) -> None:
        if self.current_pid is None:
            return
        pid = self.current_pid
        if QMessageBox.question(self, "تأكيد الحذف", f"حذف الشخص #{pid} وكل أوقات ظهوره؟") \
                != QMessageBox.StandardButton.Yes:
            return
        self.store.delete_person(pid)
        self.current_pid = None
        self.sight.setRowCount(0)
        self.photo.clear()
        self.pid_lbl.setText("اختر شخص من القائمة")
        self.seen_lbl.setText("")
        self._set_detail_enabled(False)
        self.refresh(keep_scroll=True)

    def _export(self) -> None:
        if self.current_pid is None:
            return
        path, _ = QFileDialog.getSaveFileName(self, "تصدير", f"person_{self.current_pid}.csv", "CSV (*.csv)")
        if not path:
            return
        t_from, t_to, cam = self._filters()
        rows = self.store.get_sightings(self.current_pid, t_from, t_to, cam)
        with open(path, "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["رقم الشخص", "الكامرة", "من", "إلى", "المدة"])
            for _sid, cam_name, start, end, _snap, _ci in rows:
                w.writerow([self.current_pid, cam_name, fmt_ts(start), fmt_ts(end), fmt_dur(end - start)])
        QMessageBox.information(self, "تصدير", "تم الحفظ.")
