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
    discovery_finished = Signal(bool, str)   # نجح؟، رسالة
    _test_done = Signal(str)
    _disc_progress = Signal(str)
    _disc_done = Signal(object)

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
        disc_row = QHBoxLayout()
        self.btn_disc = QPushButton("🔍  بحث تلقائي عن الـ DVR والكامرات")
        self.btn_disc.clicked.connect(lambda: self.auto_discover())
        self.disc_lbl = QLabel("يدور على جهاز دهوا بالشبكة، ويعرف الكامرات الشغالة، ويعبّي كلشي وحده.")
        self.disc_lbl.setWordWrap(True)
        disc_row.addWidget(self.btn_disc)
        disc_row.addWidget(self.disc_lbl, 1)
        f1.addRow(disc_row)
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

        # ---------- تلكرام
        g4 = QGroupBox("تنبيهات تلكرام (لما يدخل شخص محدد)")
        f4 = QFormLayout(g4)
        self.tg_enabled = QCheckBox("تفعيل التنبيهات")
        self.tg_token = QLineEdit()
        self.tg_token.setEchoMode(QLineEdit.EchoMode.Password)
        self.tg_token.setPlaceholderText("123456789:ABC... (من BotFather)")
        self.tg_token.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        chat_row = QHBoxLayout()
        self.tg_chat = QLineEdit()
        self.tg_chat.setPlaceholderText("رقم المحادثة — لأكثر من شخص افصل بفاصلة")
        self.tg_chat.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        btn_find = QPushButton("جلب الرقم تلقائياً")
        btn_find.setObjectName("secondary")
        btn_find.clicked.connect(self._find_chat)
        chat_row.addWidget(self.tg_chat, 1)
        chat_row.addWidget(btn_find)
        self.tg_cool = QSpinBox()
        self.tg_cool.setRange(1, 1440)
        self.tg_cool.setSuffix(" دقيقة")
        cams_row = QHBoxLayout()
        self.tg_cams: list[QCheckBox] = []
        for i in range(8):
            cb = QCheckBox(str(i + 1))
            self.tg_cams.append(cb)
            cams_row.addWidget(cb)
        cams_row.addStretch(1)
        test_row2 = QHBoxLayout()
        btn_tg_test = QPushButton("إرسال رسالة تجربة")
        btn_tg_test.setObjectName("secondary")
        btn_tg_test.clicked.connect(self._tg_test)
        self.tg_lbl = QLabel("")
        self.tg_lbl.setWordWrap(True)
        test_row2.addWidget(btn_tg_test)
        test_row2.addWidget(self.tg_lbl, 1)
        f4.addRow("", self.tg_enabled)
        f4.addRow("توكن البوت:", self.tg_token)
        f4.addRow("Chat ID:", chat_row)
        f4.addRow("ما يكرر تنبيه نفس الشخص قبل:", self.tg_cool)
        f4.addRow("الكامرات اللي تنبّه:", cams_row)
        f4.addRow(test_row2)
        how = QLabel(
            "طريقة الإعداد:\n"
            "1) بتلكرام افتح @BotFather واكتب /newbot وسمّي البوت، ينطيك «توكن» انسخه هنا.\n"
            "2) افتح البوت الجديد واضغط Start واكتبله أي رسالة، وبعدها اضغط «جلب الرقم تلقائياً».\n"
            "3) اضغط «إرسال رسالة تجربة»، ثم «حفظ الإعدادات».\n"
            "4) من تبويب «الأشخاص» اختار الشخص، اكتب اسمه، وأشّر «أرسل تنبيه تلكرام لما يدخل هذا الشخص».\n"
            "• الكامرات: أشّر كامرات المدخل فقط إذا تريد التنبيه بس لما يدخل من الباب.")
        how.setStyleSheet("color: #9aa0a8;")
        how.setWordWrap(True)
        f4.addRow(how)
        root.addWidget(g4)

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
        self._disc_progress.connect(self.disc_lbl.setText)
        self._disc_done.connect(self._on_disc_done)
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
        self.tg_enabled.setChecked(s.telegram_enabled)
        self.tg_token.setText(s.telegram_token)
        self.tg_chat.setText(s.telegram_chat_ids)
        self.tg_cool.setValue(s.notify_cooldown_min)
        for i, cb in enumerate(self.tg_cams):
            cb.setChecked(not s.notify_cameras or i in s.notify_cameras)
            if i < len(s.cameras):
                cb.setText(s.cameras[i].name)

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
        target.telegram_enabled = self.tg_enabled.isChecked()
        target.telegram_token = self.tg_token.text().strip()
        target.telegram_chat_ids = self.tg_chat.text().strip()
        target.notify_cooldown_min = self.tg_cool.value()
        chosen = [i for i, cb in enumerate(self.tg_cams) if cb.isChecked()]
        target.notify_cameras = [] if len(chosen) == len(self.tg_cams) else chosen

    def _save(self) -> None:
        self._collect(self.settings)
        self.settings.save()
        self.saved.emit()

    # ------------------------------------------------------------ البحث التلقائي
    def auto_discover(self) -> None:
        if not self.btn_disc.isEnabled():
            return
        from ..discovery import discover
        user = self.user.text().strip() or "admin"
        pwd = self.pwd.text()
        port = self.port.value()
        self.btn_disc.setEnabled(False)
        self.disc_lbl.setText("جاري البحث... (ياخذ تقريباً نص دقيقة)")

        def work():
            try:
                devs = discover(user, pwd, port, self._disc_progress.emit)
            except Exception as e:  # noqa: BLE001
                devs = e
            self._disc_done.emit(devs)

        threading.Thread(target=work, daemon=True).start()

    def _on_disc_done(self, devs) -> None:
        self.btn_disc.setEnabled(True)
        if isinstance(devs, Exception):
            msg = f"صار خطأ بالبحث: {devs}"
            self.disc_lbl.setText(msg)
            self.discovery_finished.emit(False, msg)
            return
        best = next((d for d in devs if d.channels), None)
        if best is None:
            bad = next((d for d in devs if d.auth_failed), None)
            if bad is not None:
                self.ip.setText(bad.ip)
                msg = (f"لكيت جهاز على {bad.ip} بس اسم المستخدم أو كلمة المرور غلط.\n"
                       "اكتب كلمة المرور الصحيحة (نفس اللي تفتح بيها الـ DVR) واضغط البحث مرة ثانية.\n"
                       "انتبه: دهوا يقفل الحساب مؤقتاً إذا تكرر الغلط كم مرة.")
            elif devs:
                self.ip.setText(devs[0].ip)
                msg = (f"لكيت جهاز على {devs[0].ip} بس ما طلعت صورة من الكامرات.\n"
                       "تأكد إن الكامرات شغالة على شاشة الـ DVR، وجرب البحث مرة ثانية.")
            else:
                msg = ("ما لكيت جهاز الـ DVR بالشبكة.\n"
                       "تأكد إن الحاسبة مربوطة على نفس راوتر الـ DVR، أو اكتب الـ IP يدوي "
                       "(من شاشة الـ DVR: Main Menu ← Network ← TCP/IP).")
            self.disc_lbl.setText(msg)
            self.discovery_finished.emit(False, msg)
            return

        self.ip.setText(best.ip)
        if not self.user.text().strip():
            self.user.setText("admin")
        chans = best.channels
        rows = max(self.cams.rowCount(), len(chans))
        self.cams.setRowCount(rows)
        for i in range(rows):
            for col in range(4):
                if self.cams.item(i, col) is None:
                    it = QTableWidgetItem("")
                    if col == 0:
                        it.setFlags(Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled)
                    self.cams.setItem(i, col, it)
            if i < len(chans):
                ch = chans[i]
                self.cams.item(i, 0).setCheckState(Qt.CheckState.Checked)
                self.cams.item(i, 2).setText(str(ch))
                if not self.cams.item(i, 1).text().strip():
                    self.cams.item(i, 1).setText(f"كامرة {ch}")
                self.cams.item(i, 3).setText("")
            else:
                self.cams.item(i, 0).setCheckState(Qt.CheckState.Unchecked)
        self._collect(self.settings)
        self.settings.save()
        model = f" ({best.model})" if best.model else ""
        res = f"، الدقة {best.resolution}" if best.resolution else ""
        msg = (f"✔ لكيت الـ DVR على {best.ip}{model} وربطت {len(chans)} كامرة "
               f"(القنوات: {', '.join(map(str, chans))}){res}. انحفظت الإعدادات.")
        self.disc_lbl.setText(msg)
        self.discovery_finished.emit(True, msg)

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

    def _find_chat(self) -> None:
        from ..telegram import find_chat_ids
        token = self.tg_token.text().strip()
        if not token:
            QMessageBox.warning(self, "تلكرام", "اكتب توكن البوت أولاً.")
            return
        chats, err = find_chat_ids(token)
        if err:
            QMessageBox.warning(self, "تلكرام", f"خطأ: {err}\nتأكد من التوكن ومن وجود إنترنت.")
            return
        if not chats:
            QMessageBox.information(self, "تلكرام", "ما لكيت رسائل. افتح البوت بتلكرام، اضغط Start واكتبله رسالة، ثم أعد المحاولة.")
            return
        existing = [c.strip() for c in self.tg_chat.text().split(",") if c.strip()]
        for cid, _name in chats:
            if cid not in existing:
                existing.append(cid)
        self.tg_chat.setText(", ".join(existing))
        self.tg_lbl.setText("تمت إضافة: " + "، ".join(f"{n} ({c})" for c, n in chats))

    def _tg_test(self) -> None:
        from ..telegram import send_message
        token = self.tg_token.text().strip()
        chats = [c.strip() for c in self.tg_chat.text().replace("،", ",").split(",") if c.strip()]
        if not token or not chats:
            QMessageBox.warning(self, "تلكرام", "اكتب التوكن ورقم المحادثة أولاً.")
            return
        results = []
        for cid in chats:
            ok, err = send_message(token, cid, "✅ تجربة: تنبيهات نظام التعرف على الوجوه شغالة.")
            results.append(f"✔ {cid}" if ok else f"✘ {cid}: {err}")
        self.tg_lbl.setText("    ".join(results))

    def _open_folder(self) -> None:
        d = str(data_dir())
        if sys.platform.startswith("win"):
            os.startfile(d)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", d])
