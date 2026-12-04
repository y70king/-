"""خيط المعالجة: ياخذ آخر صورة من كل كامرة، يكشف الوجوه، ويسجلها بقاعدة البيانات."""
from __future__ import annotations

import threading
import time
import traceback
from dataclasses import dataclass

import numpy as np
from PySide6.QtCore import QThread, Signal

from .camera import CameraReader
from .config import Settings
from .face_engine import FaceEngine
from .store import Store


@dataclass
class Overlay:
    boxes: list[tuple[np.ndarray, str, bool]]   # (bbox, label, is_new)
    ts: float


class Processor(QThread):
    status = Signal(str)
    new_person = Signal(int, str)     # person_id, camera name
    sighting = Signal(int, str)       # person_id, camera name
    error = Signal(str)

    def __init__(self, engine: FaceEngine, store: Store, settings: Settings,
                 readers: list[CameraReader]):
        super().__init__()
        self.engine = engine
        self.store = store
        self.settings = settings
        self.readers = readers
        self._stop_evt = threading.Event()
        self.overlays: dict[int, Overlay] = {}
        self.proc_rate = 0.0

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        s = self.settings
        interval = 1.0 / max(s.process_fps, 0.1)
        last_proc: dict[int, float] = {}
        last_seq: dict[int, int] = {}
        counter, t0 = 0, time.time()
        while not self._stop_evt.is_set():
            did_work = False
            # نختار الكامرة الأكثر تأخيراً حتى تتوزع المعالجة بالتساوي
            order = sorted(self.readers, key=lambda r: last_proc.get(r.index, 0.0))
            for r in order:
                if self._stop_evt.is_set():
                    break
                now = time.time()
                if now - last_proc.get(r.index, 0.0) < interval:
                    continue
                frame, ts, seq = r.latest()
                if frame is None or seq == last_seq.get(r.index) or now - ts > 3:
                    continue
                last_proc[r.index] = now
                last_seq[r.index] = seq
                try:
                    self._process(r, frame, ts)
                except Exception as e:  # ما نخلي خطأ واحد يوقف النظام
                    self.error.emit(f"{r.cam_name}: {e}")
                    traceback.print_exc()
                counter += 1
                did_work = True
                break
            if time.time() - t0 >= 2:
                self.proc_rate = counter / (time.time() - t0)
                counter, t0 = 0, time.time()
            if not did_work:
                self._stop_evt.wait(0.02)

    def _process(self, r: CameraReader, frame: np.ndarray, ts: float) -> None:
        s = self.settings
        faces = self.engine.analyze(frame, s.det_threshold, s.min_face_size)
        boxes = []
        for f in faces:
            res = self.store.identify(f, frame, r.index, r.cam_name, ts,
                                      s.match_threshold, s.new_person_threshold,
                                      s.min_new_quality, s.session_gap_sec)
            if res.person_id is None:
                boxes.append((f.bbox, "?", False))
                continue
            boxes.append((f.bbox, f"#{res.person_id}", res.is_new))
            if res.is_new:
                self.new_person.emit(res.person_id, r.cam_name)
            else:
                self.sighting.emit(res.person_id, r.cam_name)
        self.overlays[r.index] = Overlay(boxes, time.time())
