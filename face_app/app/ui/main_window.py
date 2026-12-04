"""النافذة الرئيسية."""
from __future__ import annotations

import traceback

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QLabel, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox, QStatusBar,
                               QTabWidget, QVBoxLayout)

from ..camera import CameraReader
from ..config import Settings, models_dir
from ..face_engine import FaceEngine, crop_face
from ..processor import Processor
from ..store import Store, imread
from .common import cv_to_pixmap, load_pixmap
from .live_view import LiveView
from .persons_view import PersonsView
from .settings_view import SettingsView


class MainWindow(QMainWindow):
    _tg_result = Signal(bool, str)

    def __init__(self, settings: Settings, store: Store):
        super().__init__()
        self._tg_result.connect(self._on_tg_result)
        self.settings = settings
        self.store = store
        self.engine: FaceEngine | None = None
        self._engine_key = None
        self.readers: list[CameraReader] = []
        self.processor: Processor | None = None

        self.setWindowTitle("نظام التعرف على الوجوه — كامرات دهوا")
        self.resize(1400, 860)

        self.tabs = QTabWidget()
        self.live = LiveView()
        self.persons = PersonsView(store)
        self.settings_view = SettingsView(settings)
        self.tabs.addTab(self.live, "البث المباشر")
        self.tabs.addTab(self.persons, "الأشخاص وأوقات الظهور")
        self.tabs.addTab(self.settings_view, "الإعدادات")
        self.setCentralWidget(self.tabs)
        self.status = QStatusBar()
        self.setStatusBar(self.status)

        self.live.start_stop.connect(self.toggle)
        self.live.open_person.connect(self._open_person)
        self.persons.search_by_image.connect(self._search_by_image)
        self.settings_view.saved.connect(self._on_settings_saved)
        self.tabs.currentChanged.connect(self._on_tab)

        self._apply_camera_names()
        self.frame_timer = QTimer(self)
        self.frame_timer.timeout.connect(self._tick)
        self.frame_timer.start(150)
        self.stats_timer = QTimer(self)
        self.stats_timer.timeout.connect(self._update_stats)
        self.stats_timer.start(2000)
        self._update_stats()
        self.persons.refresh()

        self.settings_view.discovery_finished.connect(self._on_discovered)
        if settings.configured:
            if settings.autostart:
                QTimer.singleShot(800, self.start)
        else:
            # أول تشغيل: نبحث عن الـ DVR تلقائياً (admin بدون كلمة مرور افتراضياً)
            self.tabs.setCurrentWidget(self.settings_view)
            QTimer.singleShot(600, self.settings_view.auto_discover)

    # ------------------------------------------------------------------
    def _enabled_cams(self) -> list[tuple[int, str]]:
        return [(i, c.name) for i, c in enumerate(self.settings.cameras) if c.enabled]

    def _apply_camera_names(self) -> None:
        cams = self._enabled_cams()
        self.live.set_cameras(cams)
        self.persons.set_cameras([(i, c.name) for i, c in enumerate(self.settings.cameras)])

    def get_engine(self) -> FaceEngine:
        key = (self.settings.use_gpu, self.settings.det_size)
        if self.engine is None or self._engine_key != key:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                self.engine = FaceEngine(models_dir(), self.settings.use_gpu, self.settings.det_size)
                self._engine_key = key
            finally:
                QApplication.restoreOverrideCursor()
        return self.engine

    @property
    def running(self) -> bool:
        return self.processor is not None

    def toggle(self) -> None:
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self) -> None:
        if self.running:
            return
        try:
            engine = self.get_engine()
        except Exception as e:
            traceback.print_exc()
            QMessageBox.critical(self, "خطأ", f"تعذر تحميل نماذج التعرف على الوجوه:\n{e}")
            return
        cams = [(i, c) for i, c in enumerate(self.settings.cameras) if c.enabled]
        if not cams:
            QMessageBox.warning(self, "تنبيه", "ماكو ولا كامرة مفعّلة بالإعدادات.")
            return
        retrieve_fps = max(6.0, self.settings.process_fps)
        self.readers = [CameraReader(i, c.name, self.settings.rtsp_url(c), retrieve_fps) for i, c in cams]
        for r in self.readers:
            r.start()
        self.processor = Processor(engine, self.store, self.settings, self.readers)
        self.processor.new_person.connect(self._on_new_person)
        self.processor.sighting.connect(self._on_sighting)
        self.processor.error.connect(lambda m: self.status.showMessage("خطأ: " + m, 8000))
        self.notifier = None
        s = self.settings
        if s.telegram_enabled and s.telegram_token and s.chat_id_list():
            from ..telegram import TelegramNotifier
            self.notifier = TelegramNotifier(s.telegram_token, s.chat_id_list(), self._tg_result.emit)
            self.notifier.start()
            self.processor.notifier = self.notifier
        self.processor.start()
        self.live.set_running(True)
        self.status.showMessage("المراقبة شغالة", 4000)

    def stop(self) -> None:
        if self.processor is not None:
            self.processor.stop()
            self.processor.wait(5000)
            self.processor = None
        if getattr(self, "notifier", None) is not None:
            self.notifier.stop()
            self.notifier = None
        for r in self.readers:
            r.stop()
        for r in self.readers:
            r.join(timeout=6)
        self.readers = []
        self.live.set_running(False)
        self.status.showMessage("المراقبة متوقفة", 4000)

    # ------------------------------------------------------------------
    def _tick(self) -> None:
        if self.tabs.currentWidget() is self.live and self.readers:
            self.live.update_frames(self.readers, self.processor.overlays if self.processor else {})

    def _update_stats(self) -> None:
        total, today_p, today_s = self.store.stats()
        connected = sum(1 for r in self.readers if r.connected)
        rate = self.processor.proc_rate if self.processor else 0.0
        state = (f"الكامرات المتصلة: {connected}/{len(self.readers)}   |   سرعة الفحص: {rate:.1f} صورة/ث"
                 if self.running else "المراقبة متوقفة")
        self.live.stats.setText(f"مجموع الأشخاص: {total}   |   أشخاص اليوم: {today_p}   |   {state}")

    def _on_new_person(self, pid: int, cam: str) -> None:
        self.live.add_event(pid, "", cam, self.store.face_image_path(pid), True)

    def _on_sighting(self, pid: int, cam: str) -> None:
        if not self.live.should_show(pid):
            return
        p = self.store.get_person(pid)
        self.live.add_event(pid, p[1] if p else "", cam, self.store.face_image_path(pid), False)

    def _on_discovered(self, ok: bool, msg: str) -> None:
        if not ok:
            QMessageBox.warning(self, "البحث التلقائي", msg)
            return
        was = self.running
        if was:
            self.stop()
        self._apply_camera_names()
        self.start()
        self.tabs.setCurrentWidget(self.live)
        QMessageBox.information(self, "البحث التلقائي", msg + "\n\nالمراقبة اشتغلت.")

    def _on_tg_result(self, ok: bool, err: str) -> None:
        self.status.showMessage("تم إرسال تنبيه تلكرام" if ok else f"فشل إرسال تنبيه تلكرام: {err}", 8000)

    def _open_person(self, pid: int) -> None:
        self.tabs.setCurrentWidget(self.persons)
        self.persons.show_person(pid)

    def _on_tab(self, _i: int) -> None:
        if self.tabs.currentWidget() is self.persons:
            self.persons.refresh(keep_scroll=True)

    def _on_settings_saved(self) -> None:
        was = self.running
        if was:
            self.stop()
        self._apply_camera_names()
        if was:
            self.start()
        QMessageBox.information(self, "الإعدادات", "تم حفظ الإعدادات.")

    # ------------------------------------------------------------------
    def _search_by_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "اختر صورة فيها وجه", "",
                                              "صور (*.jpg *.jpeg *.png *.bmp)")
        if not path:
            return
        img = imread(path)
        if img is None:
            QMessageBox.warning(self, "بحث بصورة", "ما كدرت أفتح الصورة.")
            return
        try:
            faces = self.get_engine().analyze(img, 0.5, 20, max_faces=6)
        except Exception as e:
            QMessageBox.critical(self, "خطأ", str(e))
            return
        if not faces:
            QMessageBox.information(self, "بحث بصورة", "ما لكيت وجه واضح بالصورة.")
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("نتائج البحث بالصورة")
        dlg.resize(560, 600)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("دبل كلك على النتيجة حتى تفتح أوقات ظهور الشخص:"))
        lst = QListWidget()
        lst.setIconSize(QSize(80, 80))
        lay.addWidget(lst)
        for fi, f in enumerate(faces, 1):
            head = QListWidgetItem(f"الوجه {fi} من الصورة")
            head.setIcon(QIcon(cv_to_pixmap(crop_face(img, f.bbox, out_size=80))))
            head.setFlags(Qt.ItemFlag.ItemIsEnabled)
            lst.addItem(head)
            matches = [m for m in self.store.best_matches(f.embedding, 3) if m[1] >= 0.25]
            if not matches:
                lst.addItem(QListWidgetItem("      ماكو أحد يشبهه بالمحفوظين"))
            for pid, sim in matches:
                p = self.store.get_person(pid)
                sure = "مطابق" if sim >= self.settings.match_threshold else "يشبهه"
                it = QListWidgetItem(f"      #{pid} {p[1] if p else ''}   —   {sure} ({sim * 100:.0f}%)")
                pm = load_pixmap(self.store.face_image_path(pid), 80)
                if pm:
                    it.setIcon(QIcon(pm))
                it.setData(Qt.ItemDataRole.UserRole, pid)
                lst.addItem(it)

        def go(it):
            pid = it.data(Qt.ItemDataRole.UserRole)
            if pid is not None:
                dlg.accept()
                self._open_person(int(pid))

        lst.itemDoubleClicked.connect(go)
        dlg.exec()

    def closeEvent(self, e):  # noqa: N802
        if self.running and QMessageBox.question(
                self, "خروج", "المراقبة شغالة. إذا سكرت البرنامج يوقف التسجيل. تريد تطلع؟") \
                != QMessageBox.StandardButton.Yes:
            e.ignore()
            return
        self.stop()
        e.accept()
