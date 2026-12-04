"""محرك كشف الوجوه والتعرف عليها (SCRFD + ArcFace) باستخدام onnxruntime فقط."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

# نقاط الوجه القياسية لـ ArcFace (112x112): عين يسار، عين يمين، أنف، فم يسار، فم يمين
ARCFACE_DST = np.array(
    [[38.2946, 51.6963], [73.5318, 51.5014], [56.0252, 71.7366],
     [41.5493, 92.3655], [70.7299, 92.2041]], dtype=np.float32)


@dataclass
class Face:
    bbox: np.ndarray        # x1, y1, x2, y2 (بإحداثيات الصورة الأصلية)
    score: float            # ثقة الكشف
    kps: np.ndarray         # 5 نقاط (5x2)
    embedding: np.ndarray | None = None   # بصمة الوجه (512) بعد التطبيع
    quality: float = 0.0    # تقدير الجودة 0..1
    frontal: bool = False   # هل الوجه مواجه للكامرة تقريباً

    @property
    def width(self) -> float:
        return float(self.bbox[2] - self.bbox[0])

    @property
    def height(self) -> float:
        return float(self.bbox[3] - self.bbox[1])


def _make_session(path: Path, use_gpu: bool) -> ort.InferenceSession:
    opts = ort.SessionOptions()
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    available = ort.get_available_providers()
    providers = ["CPUExecutionProvider"]
    if use_gpu:
        if "DmlExecutionProvider" in available:
            opts.enable_mem_pattern = False
            opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
            providers = ["DmlExecutionProvider", "CPUExecutionProvider"]
        elif "CUDAExecutionProvider" in available:
            providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    try:
        return ort.InferenceSession(str(path), sess_options=opts, providers=providers)
    except Exception:
        return ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])


def _nms(dets: np.ndarray, thresh: float) -> list[int]:
    x1, y1, x2, y2, scores = dets[:, 0], dets[:, 1], dets[:, 2], dets[:, 3], dets[:, 4]
    areas = (x2 - x1 + 1) * (y2 - y1 + 1)
    order = scores.argsort()[::-1]
    keep: list[int] = []
    while order.size > 0:
        i = order[0]
        keep.append(int(i))
        xx1 = np.maximum(x1[i], x1[order[1:]])
        yy1 = np.maximum(y1[i], y1[order[1:]])
        xx2 = np.minimum(x2[i], x2[order[1:]])
        yy2 = np.minimum(y2[i], y2[order[1:]])
        w = np.maximum(0.0, xx2 - xx1 + 1)
        h = np.maximum(0.0, yy2 - yy1 + 1)
        inter = w * h
        ovr = inter / (areas[i] + areas[order[1:]] - inter)
        order = order[np.where(ovr <= thresh)[0] + 1]
    return keep


class FaceDetector:
    """SCRFD (det_10g.onnx)."""

    def __init__(self, model_path: Path, use_gpu: bool = False, input_size: int = 640):
        self.session = _make_session(model_path, use_gpu)
        self.input_name = self.session.get_inputs()[0].name
        self.output_names = [o.name for o in self.session.get_outputs()]
        self.input_size = int(input_size)
        n = len(self.output_names)
        if n in (6, 9):
            self.fmc, self.strides, self.num_anchors = 3, [8, 16, 32], 2
        elif n in (10, 15):
            self.fmc, self.strides, self.num_anchors = 5, [8, 16, 32, 64, 128], 1
        else:
            raise RuntimeError(f"نموذج كشف غير مدعوم (عدد المخرجات {n})")
        self.use_kps = n in (9, 15)
        self._center_cache: dict[tuple[int, int, int], np.ndarray] = {}

    def detect(self, img: np.ndarray, thresh: float = 0.5, max_num: int = 0) -> list[Face]:
        size = self.input_size
        h, w = img.shape[:2]
        scale = min(size / w, size / h)
        nw, nh = int(round(w * scale)), int(round(h * scale))
        resized = cv2.resize(img, (nw, nh))
        canvas = np.zeros((size, size, 3), dtype=np.uint8)
        canvas[:nh, :nw] = resized
        blob = cv2.dnn.blobFromImage(canvas, 1.0 / 128, (size, size),
                                     (127.5, 127.5, 127.5), swapRB=True)
        outs = self.session.run(self.output_names, {self.input_name: blob})

        scores_l, boxes_l, kps_l = [], [], []
        for idx, stride in enumerate(self.strides):
            scores = outs[idx].reshape(-1)
            bbox_preds = outs[idx + self.fmc].reshape(-1, 4) * stride
            fh, fw = size // stride, size // stride
            key = (fh, fw, stride)
            centers = self._center_cache.get(key)
            if centers is None:
                centers = np.stack(np.mgrid[:fh, :fw][::-1], axis=-1).astype(np.float32)
                centers = (centers * stride).reshape(-1, 2)
                if self.num_anchors > 1:
                    centers = np.stack([centers] * self.num_anchors, axis=1).reshape(-1, 2)
                self._center_cache[key] = centers
            pos = np.where(scores >= thresh)[0]
            if pos.size == 0:
                continue
            c = centers[pos]
            b = bbox_preds[pos]
            boxes = np.stack([c[:, 0] - b[:, 0], c[:, 1] - b[:, 1],
                              c[:, 0] + b[:, 2], c[:, 1] + b[:, 3]], axis=-1)
            scores_l.append(scores[pos])
            boxes_l.append(boxes)
            if self.use_kps:
                k = outs[idx + self.fmc * 2].reshape(-1, 10)[pos] * stride
                k = k.reshape(-1, 5, 2) + c[:, None, :]
                kps_l.append(k)

        if not scores_l:
            return []
        scores = np.concatenate(scores_l)
        boxes = np.concatenate(boxes_l) / scale
        kps = np.concatenate(kps_l) / scale if self.use_kps else np.zeros((len(scores), 5, 2))
        dets = np.hstack([boxes, scores[:, None]]).astype(np.float32)
        keep = _nms(dets, 0.4)
        faces = []
        for i in keep:
            bb = dets[i, :4].copy()
            bb[[0, 2]] = np.clip(bb[[0, 2]], 0, w - 1)
            bb[[1, 3]] = np.clip(bb[[1, 3]], 0, h - 1)
            faces.append(Face(bbox=bb, score=float(dets[i, 4]), kps=kps[i].astype(np.float32)))
        faces.sort(key=lambda f: f.width * f.height, reverse=True)
        if max_num > 0:
            faces = faces[:max_num]
        return faces


def align_face(img: np.ndarray, kps: np.ndarray, size: int = 112) -> np.ndarray:
    dst = ARCFACE_DST * (size / 112.0)
    m, _ = cv2.estimateAffinePartial2D(kps.astype(np.float32), dst, method=cv2.LMEDS)
    if m is None:
        m = cv2.getAffineTransform(kps[:3].astype(np.float32), dst[:3])
    return cv2.warpAffine(img, m, (size, size), borderValue=0.0)


class FaceRecognizer:
    """ArcFace (w600k_r50.onnx) → بصمة 512 رقم."""

    def __init__(self, model_path: Path, use_gpu: bool = False):
        self.session = _make_session(model_path, use_gpu)
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def embed(self, aligned: np.ndarray) -> np.ndarray:
        blob = cv2.dnn.blobFromImage(aligned, 1.0 / 127.5, (112, 112),
                                     (127.5, 127.5, 127.5), swapRB=True)
        v = self.session.run([self.output_name], {self.input_name: blob})[0][0]
        n = np.linalg.norm(v)
        return (v / n).astype(np.float32) if n > 0 else v.astype(np.float32)


def assess_face(face: Face, aligned: np.ndarray) -> None:
    """يقدّر جودة الوجه: هل هو مواجه، حجمه، ووضوحه."""
    le, re, nose = face.kps[0], face.kps[1], face.kps[2]
    axis = re - le
    eye_dist = float(np.linalg.norm(axis))
    if eye_dist <= 1 or axis[0] <= 0:
        face.frontal, face.quality = False, 0.0
        return
    u = axis / eye_dist                      # محور العينين (يصحح ميلان الراس)
    v = np.array([-u[1], u[0]], dtype=np.float32)
    ratio = float(np.dot(nose - le, u) / eye_dist)        # ~0.5 لما يكون الوجه مواجه
    eyes_c = (le + re) / 2.0
    mouth_c = (face.kps[3] + face.kps[4]) / 2.0
    v_ratio = float(np.dot(nose - eyes_c, v) / max(float(np.dot(mouth_c - eyes_c, v)), 1e-3))
    face.frontal = 0.2 <= ratio <= 0.8 and 0.25 <= v_ratio <= 0.95
    yaw_q = 1.0 - min(abs(ratio - 0.5) / 0.5, 1.0)
    size_q = min(face.width / 120.0, 1.0)
    gray = cv2.cvtColor(aligned, cv2.COLOR_BGR2GRAY)
    sharp_q = min(cv2.Laplacian(gray, cv2.CV_64F).var() / 300.0, 1.0)
    face.quality = float(0.35 * yaw_q + 0.25 * size_q + 0.2 * sharp_q + 0.2 * face.score)


class FaceEngine:
    def __init__(self, models_dir: Path, use_gpu: bool = False, det_size: int = 640):
        det = models_dir / "det_10g.onnx"
        rec = models_dir / "w600k_r50.onnx"
        for p in (det, rec):
            if not p.exists():
                raise FileNotFoundError(f"ملف النموذج غير موجود: {p}")
        self.detector = FaceDetector(det, use_gpu, det_size)
        self.recognizer = FaceRecognizer(rec, use_gpu)

    def analyze(self, img: np.ndarray, det_thresh: float = 0.6, min_size: int = 40,
                max_faces: int = 20) -> list[Face]:
        faces = self.detector.detect(img, det_thresh, max_faces)
        out = []
        for f in faces:
            if min(f.width, f.height) < min_size:
                continue
            aligned = align_face(img, f.kps)
            assess_face(f, aligned)
            f.embedding = self.recognizer.embed(aligned)
            out.append(f)
        return out


def crop_face(img: np.ndarray, bbox: np.ndarray, margin: float = 0.4, out_size: int = 200) -> np.ndarray:
    """قص صورة الوجه مع هامش حتى تنحفظ كصورة مصغرة."""
    h, w = img.shape[:2]
    x1, y1, x2, y2 = bbox
    bw, bh = x2 - x1, y2 - y1
    s = max(bw, bh) * (1 + margin)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    a, b = int(max(cx - s / 2, 0)), int(max(cy - s / 2, 0))
    c, d = int(min(cx + s / 2, w)), int(min(cy + s / 2, h))
    crop = img[b:d, a:c]
    if crop.size == 0:
        return np.zeros((out_size, out_size, 3), np.uint8)
    return cv2.resize(crop, (out_size, out_size), interpolation=cv2.INTER_AREA)
