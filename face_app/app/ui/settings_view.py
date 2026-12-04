"""شاشة الإعدادات: بيانات الـ DVR، الكامرات، ودقة التعرف."""
from __future__ import annotations

import os
import subprocess
import sys
import threading

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QScrollArea, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..config import CameraConfig, Settings, data_dir


class SettingsView(QWidget):
    saved = Signal()
    _test_done = Signal(str)

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        root = QVBoxLayout(body)

        # ---------- DVR
        g1 = QGroupBox("جهاز التسجيل (DVR دهوا)")
        f1 = QFormLayout(g1)
        self.ip = QLineEdit()
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.user = QLineEdit()
        self.pwd = QLineEdit()
        self.pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.subtype = QComboBox()
        self.subtype.addItem("البث الرئيسي — أوضح للوجوه (مستحسن)", 0)
        self.subtype.addItem("البث الفرعي — أخف على الحاسبة", 1)
        f1.addRow("IP جهاز الـ DVR:", self.ip)
        f1.addRow("منفذ RTSP:", self.port)
        f1.addRow("اسم المستخدم:", self.user)
        f1.addRow("كلمة المرور:", self.pwd)
        f1.addRow("نوع البث:", self.subtype)
        root.addWidget(g1)

        # ---------- الكامرات
        g2 = QGroupBox("الكامرات")
        v2 = QVBoxLayout(g2)
        self.cams = QTableWidget(8, 4)
        self.cams.setHorizontalHeaderLabels(["تشغيل", "اسم الكامرة", "رقم القناة", "رابط مخصص (اختياري)"])
        self.cams.verticalHeader().setVisible(False)
        self.cams.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.cams.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.cams.setMinimumHeight(300)
        v2.addWidget(self.cams)
        test_row = QHBoxLayout()
        self.btn_test = QPushButton("اختبار الاتصال بالكامرات")
        self.btn_test.setObjectName("secondary")
        self.btn_test.clicked.connect(self._test)
        self.test_lbl = QLabel("")
        self.test_lbl.setWordWrap(True)
        test_row.addWidget(self.btn_test)
        test_row.addWidget(self.test_lbl, 1)
        v2.addLayout(test_row)
        root.addWidget(g2)

        # ---------- التعرف
        g3 = QGroupBox("دقة التعرف")
        f3 = QFormLayout(g3)
        self.fps = QDoubleSpinBox()
        self.fps.setRange(0.2, 10)
        self.fps.setSingleStep(0.5)
        self.det_size = QComboBox()
        for v in (480, 640, 800):
            self.det_size.addItem(str(v), v)
        self.det_thr = QDoubleSpinBox()
        self.det_thr.setRange(0.3, 0.95)
        self.det_thr.setSingleStep(0.05)
        self.min_face = QSpinBox()
        self.min_face.setRange(16, 300)
        self.match_thr = QDoubleSpinBox()
        self.match_thr.setRange(0.25, 0.8)
        self.match_thr.setSingleStep(0.01)
        self.new_thr = QDoubleSpinBox()
        self.new_thr.setRange(0.1, 0.6)
        self.new_thr.setSingleStep(0.01)
        self.min_q = QDoubleSpinBox()
        self.min_q.setRange(0.1, 0.95)
        self.min_q.setSingleStep(0.05)
        self.gap = QSpinBox()
        self.gap.setRange(5, 3600)
        self.gap.setSuffix(" ثانية")
        self.gpu = QCheckBox("استخدام كارت الشاشة (إذا موجود)")
        self.autostart = QCheckBox("تشغيل المراقبة تلقائياً عند فتح البرنامج")
        f3.addRow("صور بالثانية لكل كامرة:", self.fps)
        f3.addRow("حجم صورة الكشف:", self.det_size)
        f3.addRow("ثقة كشف الوجه:", self.det_thr)
        f3.addRow("أصغر وجه (بكسل):", self.min_face)
        f3.addRow("حد التطابق (نفس الشخص):", self.match_thr)
        f3.addRow("حد الشخص الجديد:", self.new_thr)
        f3.addRow("أقل جودة لتسجيل شخص جديد:", self.min_q)
        f3.addRow("فاصل الظهور الجديد:", self.gap)
        f3.addRow("", self.gpu)
        f3.addRow("", self.autostart)
        note = QLabel(
            "• إذا نفس الشخص ينحفظ بأكثر من رقم: نزّل «حد التطابق» شوية (مثلاً 0.38) أو ارفع «أقل جودة».\n"
            "• إذا شخصين مختلفين ينحسبون نفس الرقم: ارفع «حد التطابق» (مثلاً 0.48).\n"
            "• «فاصل الظهور الجديد»: إذا الشخص غاب عن الكامرة أكثر من هالمدة ورجع، ينحسب ظهور جديد بوقته.")
        note.setStyleSheet("color: #9aa0a8;")
        note.setWordWrap(True)
        f3.addRow(note)
        root.addWidget(g3)

        bar = QHBoxLayout()
        btn_save = QPushButton("حفظ الإعدادات")
        btn_save.clicked.connect(self._save)
        btn_folder = QPushButton("فتح مجلد البيانات")
        btn_folder.setObjectName("secondary")
        btn_folder.clicked.connect(self._open_folder)
        bar.addWidget(btn_save)
        bar.addWidget(btn_folder)
        bar.addStretch(1)
        root.addLayout(bar)
        root.addStretch(1)

        self._test_done.connect(self._on_test_done)
        self.load()

    def load(self) -> None:
        s = self.settings
        self.ip.setText(s.dvr_ip)
        self.port.setValue(s.rtsp_port)
        self.user.setText(s.username)
        self.pwd.setText(s.password)
        self.subtype.setCurrentIndex(max(self.subtype.findData(s.subtype), 0))
        self.cams.setRowCount(len(s.cameras))
        for i, c in enumerate(s.cameras):
            chk = QTableWidgetItem()
            chk.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
            chk.setCheckState(Qt.CheckState.Checked if c.enabled else Qt.CheckState.Unchecked)
            self.cams.setItem(i, 0, chk)
            self.cams.setItem(i, 1, QTableWidgetItem(c.name))
            self.cams.setItem(i, 2, QTableWidgetItem(str(c.channel)))
            self.cams.setItem(i, 3, QTableWidgetItem(c.custom_url))
        self.fps.setValue(s.process_fps)
        self.det_size.setCurrentIndex(max(self.det_size.findData(s.det_size), 0))
        self.det_thr.setValue(s.det_threshold)
        self.min_face.setValue(s.min_face_size)
        self.match_thr.setValue(s.match_threshold)
        self.new_thr.setValue(s.new_person_threshold)
        self.min_q.setValue(s.min_new_quality)
        self.gap.setValue(s.session_gap_sec)
        self.gpu.setChecked(s.use_gpu)
        self.autostart.setChecked(s.autostart)

    def _collect(self, target: Settings) -> None:
        target.dvr_ip = self.ip.text().strip()
        target.rtsp_port = self.port.value()
        target.username = self.user.text().strip()
        target.password = self.pwd.text()
        target.subtype = int(self.subtype.currentData())
        cams = []
        for i in range(self.cams.rowCount()):
            try:
                ch = int((self.cams.item(i, 2).text() or "").strip())
            except ValueError:
                ch = i + 1
            cams.append(CameraConfig(
                enabled=self.cams.item(i, 0).checkState() == Qt.CheckState.Checked,
                name=(self.cams.item(i, 1).text().strip() or f"كامرة {i + 1}"),
                channel=ch,
                custom_url=(self.cams.item(i, 3).text() if self.cams.item(i, 3) else "").strip()))
        target.cameras = cams
        target.process_fps = self.fps.value()
        target.det_size = int(self.det_size.currentData())
        target.det_threshold = self.det_thr.value()
        target.min_face_size = self.min_face.value()
        target.match_threshold = self.match_thr.value()
        target.new_person_threshold = min(self.new_thr.value(), self.match_thr.value())
        target.min_new_quality = self.min_q.value()
        target.session_gap_sec = self.gap.value()
        target.use_gpu = self.gpu.isChecked()
        target.autostart = self.autostart.isChecked()

    def _save(self) -> None:
        self._collect(self.settings)
        self.settings.save()
        self.saved.emit()

    def _test(self) -> None:
        tmp = Settings()
        self._collect(tmp)
        cams = [(c, tmp.rtsp_url(c)) for c in tmp.cameras if c.enabled]
        self.btn_test.setEnabled(False)
        self.test_lbl.setText("جاري الاختبار... (ممكن ياخذ لحد دقيقة)")

        def work():
            from ..camera import cv2 as cv  # يضبط خيارات RTSP قبل الاستخدام
            results = [None] * len(cams)

            def one(i, c, url):
                cap = cv.VideoCapture(url, cv.CAP_FFMPEG)
                ok = cap.isOpened() and cap.read()[0]
                if ok:
                    _, fr = cap.read()
                    size = f"{fr.shape[1]}x{fr.shape[0]}" if fr is not None else ""
                    results[i] = f"✔ {c.name} {size}"
                else:
                    results[i] = f"✘ {c.name}"
                cap.release()

            ths = [threading.Thread(target=one, args=(i, c, u), daemon=True) for i, (c, u) in enumerate(cams)]
            for t in ths:
                t.start()
            for t in ths:
                t.join(40)
            self._test_done.emit("    ".join(r or f"✘ {cams[i][0].name}" for i, r in enumerate(results)))

        threading.Thread(target=work, daemon=True).start()

    def _on_test_done(self, text: str) -> None:
        self.btn_test.setEnabled(True)
        if "✘" in text:
            text += ("\nإذا فشلت كل الكامرات: تأكد من IP الـ DVR واسم المستخدم وكلمة المرور، "
                     "وأن الحاسبة على نفس الراوتر.")
        self.test_lbl.setText(text)

    def _open_folder(self) -> None:
        d = str(data_dir())
        if sys.platform.startswith("win"):
            os.startfile(d)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", d])
