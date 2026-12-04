"""قراءة البث من كامرات الـ DVR (RTSP) كلّ كامرة بخيط مستقل مع إعادة اتصال تلقائي."""
from __future__ import annotations

import os
import threading
import time

# RTSP عبر TCP أثبت من UDP، ومهلة اتصال 5 ثواني
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp|stimeout;5000000|timeout;5000000")

import cv2  # noqa: E402
import numpy as np  # noqa: E402


class CameraReader(threading.Thread):
    def __init__(self, index: int, name: str, url: str, retrieve_fps: float = 8.0):
        super().__init__(daemon=True, name=f"cam-{index}")
        self.index = index
        self.cam_name = name
        self.url = url
        self.retrieve_interval = 1.0 / max(retrieve_fps, 0.5)
        self._stop_evt = threading.Event()
        self._lock = threading.Lock()
        self._frame: np.ndarray | None = None
        self._frame_ts = 0.0
        self._frame_seq = 0
        self.status = "جاري الاتصال..."
        self.connected = False

    def latest(self) -> tuple[np.ndarray | None, float, int]:
        with self._lock:
            return self._frame, self._frame_ts, self._frame_seq

    def stop(self) -> None:
        self._stop_evt.set()

    def run(self) -> None:
        backoff = 2.0
        while not self._stop_evt.is_set():
            self.status = "جاري الاتصال..."
            cap = cv2.VideoCapture(self.url, cv2.CAP_FFMPEG)
            try:
                cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            except Exception:
                pass
            if not cap.isOpened():
                self.connected = False
                self.status = "فشل الاتصال — يعيد المحاولة"
                cap.release()
                self._stop_evt.wait(backoff)
                backoff = min(backoff * 1.5, 30.0)
                continue
            self.connected = True
            self.status = "متصل"
            backoff = 2.0
            last_retrieve = 0.0
            fails = 0
            is_file = not self.url.lower().startswith(("rtsp://", "http://", "https://"))
            while not self._stop_evt.is_set():
                ok = cap.grab()
                if not ok:
                    fails += 1
                    if fails > 25:
                        break
                    time.sleep(0.05)
                    continue
                fails = 0
                now = time.time()
                if now - last_retrieve >= self.retrieve_interval:
                    ok, frame = cap.retrieve()
                    if ok and frame is not None:
                        last_retrieve = now
                        with self._lock:
                            self._frame = frame
                            self._frame_ts = now
                            self._frame_seq += 1
                if is_file:  # ملف فيديو للتجربة: نمشي بسرعته الطبيعية تقريباً
                    time.sleep(1 / 25)
            cap.release()
            self.connected = False
            if not self._stop_evt.is_set():
                self.status = "انقطع البث — يعيد الاتصال"
                self._stop_evt.wait(2.0)
        self.connected = False
        self.status = "متوقف"
