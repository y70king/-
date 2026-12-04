"""قاعدة البيانات (SQLite) + فهرس بصمات الوجوه + جلسات الظهور."""
from __future__ import annotations

import shutil
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from .face_engine import Face, crop_face

MAX_EMB_PER_PERSON = 20

SCHEMA = """
CREATE TABLE IF NOT EXISTS persons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL,
    first_seen REAL NOT NULL,
    last_seen REAL NOT NULL,
    best_quality REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS embeddings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    vec BLOB NOT NULL,
    quality REAL NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sightings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    person_id INTEGER NOT NULL REFERENCES persons(id) ON DELETE CASCADE,
    camera_index INTEGER NOT NULL,
    camera_name TEXT NOT NULL,
    start_ts REAL NOT NULL,
    end_ts REAL NOT NULL,
    best_quality REAL NOT NULL DEFAULT 0,
    snapshot TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_emb_person ON embeddings(person_id);
CREATE INDEX IF NOT EXISTS idx_sight_person ON sightings(person_id, start_ts);
CREATE INDEX IF NOT EXISTS idx_sight_time ON sightings(start_ts, end_ts);
"""


@dataclass
class MatchResult:
    person_id: int | None
    similarity: float
    is_new: bool = False
    new_session: bool = False   # الشخص دخل توه (أول ظهور بعد غياب)


@dataclass
class _Session:
    sighting_id: int
    last_ts: float
    best_quality: float


class Store:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.faces_dir = data_dir / "faces"
        self.snaps_dir = data_dir / "sightings"
        self.faces_dir.mkdir(parents=True, exist_ok=True)
        self.snaps_dir.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(data_dir / "faces.db"), check_same_thread=False,
                                  isolation_level=None, timeout=30)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        cols = {r[1] for r in self.db.execute("PRAGMA table_info(persons)")}
        if "notify" not in cols:   # ترقية قاعدة بيانات قديمة
            self.db.execute("ALTER TABLE persons ADD COLUMN notify INTEGER NOT NULL DEFAULT 0")
        self._meta: dict[int, tuple[str, bool]] = {}
        self._sessions: dict[tuple[int, int], _Session] = {}
        self._load_index()

    # ------------------------------------------------------------------ فهرس البصمات
    def _load_index(self) -> None:
        with self.lock:
            rows = self.db.execute("SELECT person_id, vec, quality FROM embeddings").fetchall()
            self._vecs = [np.frombuffer(r[1], dtype=np.float32).copy() for r in rows]
            self._pids = [int(r[0]) for r in rows]
            self._counts: dict[int, int] = {}
            for p in self._pids:
                self._counts[p] = self._counts.get(p, 0) + 1
            self._matrix: np.ndarray | None = None

    def _mat(self) -> np.ndarray:
        if self._matrix is None:
            self._matrix = (np.vstack(self._vecs) if self._vecs
                            else np.zeros((0, 512), np.float32))
            self._pid_arr = np.array(self._pids, dtype=np.int64)
        return self._matrix

    def best_matches(self, emb: np.ndarray, k: int = 5) -> list[tuple[int, float]]:
        """أقرب الأشخاص للبصمة (أعلى تشابه لكل شخص)."""
        with self.lock:
            m = self._mat()
            if m.shape[0] == 0:
                return []
            sims = m @ emb
            best: dict[int, float] = {}
            for pid, s in zip(self._pid_arr.tolist(), sims.tolist()):
                if s > best.get(pid, -1.0):
                    best[pid] = s
        return sorted(best.items(), key=lambda x: x[1], reverse=True)[:k]

    def _add_embedding(self, pid: int, emb: np.ndarray, quality: float, ts: float) -> None:
        self.db.execute("INSERT INTO embeddings(person_id, vec, quality, created_at) VALUES (?,?,?,?)",
                        (pid, emb.astype(np.float32).tobytes(), quality, ts))
        self._vecs.append(emb.astype(np.float32))
        self._pids.append(pid)
        self._counts[pid] = self._counts.get(pid, 0) + 1
        self._matrix = None

    # ------------------------------------------------------------------ التعرف
    def identify(self, face: Face, img: np.ndarray, cam_index: int, cam_name: str,
                 ts: float, match_thr: float, new_thr: float, min_new_quality: float,
                 session_gap: float) -> MatchResult:
        emb = face.embedding
        assert emb is not None
        with self.lock:
            top = self.best_matches(emb, 1)
            pid, sim = (top[0] if top else (None, -1.0))
            is_new = False
            if pid is not None and sim >= match_thr:
                # تعلّم زوايا جديدة لنفس الشخص (يقلل التكرار)
                if (face.quality >= min_new_quality * 0.9 and sim < 0.70
                        and self._counts.get(pid, 0) < MAX_EMB_PER_PERSON):
                    self._add_embedding(pid, emb, face.quality, ts)
            elif sim < new_thr and face.frontal and face.quality >= min_new_quality:
                cur = self.db.execute(
                    "INSERT INTO persons(created_at, first_seen, last_seen, best_quality) VALUES (?,?,?,0)",
                    (ts, ts, ts))
                pid = int(cur.lastrowid)
                self._add_embedding(pid, emb, face.quality, ts)
                is_new = True
            else:
                return MatchResult(None, float(sim))  # غير متأكد: ما نسجل شي

            started = self._record_sighting(pid, face, img, cam_index, cam_name, ts, session_gap)
            return MatchResult(pid, float(sim), is_new, started)

    def _record_sighting(self, pid: int, face: Face, img: np.ndarray, cam_index: int,
                         cam_name: str, ts: float, gap: float) -> bool:
        """يسجل الظهور. يرجع True إذا هذا بداية ظهور جديد (الشخص دخل توه)."""
        q = face.quality
        row = self.db.execute("SELECT best_quality FROM persons WHERE id=?", (pid,)).fetchone()
        if row is None:
            return False
        crop = None
        if q > row[0]:
            crop = crop_face(img, face.bbox)
            _imwrite(self.faces_dir / f"{pid}.jpg", crop)
            self.db.execute("UPDATE persons SET best_quality=? WHERE id=?", (q, pid))
        self.db.execute("UPDATE persons SET last_seen=MAX(last_seen, ?), first_seen=MIN(first_seen, ?) WHERE id=?",
                        (ts, ts, pid))

        key = (pid, cam_index)
        s = self._sessions.get(key)
        if s is not None and ts - s.last_ts <= gap:
            s.last_ts = ts
            self.db.execute("UPDATE sightings SET end_ts=? WHERE id=?", (ts, s.sighting_id))
            if q > s.best_quality:
                s.best_quality = q
                snap = self._snap_path(s.sighting_id, ts)
                _imwrite(snap, crop if crop is not None else crop_face(img, face.bbox))
                self.db.execute("UPDATE sightings SET best_quality=? WHERE id=?", (q, s.sighting_id))
            return False
        cur = self.db.execute(
            "INSERT INTO sightings(person_id, camera_index, camera_name, start_ts, end_ts, best_quality)"
            " VALUES (?,?,?,?,?,?)", (pid, cam_index, cam_name, ts, ts, q))
        sid = int(cur.lastrowid)
        snap = self._snap_path(sid, ts)
        _imwrite(snap, crop if crop is not None else crop_face(img, face.bbox))
        self.db.execute("UPDATE sightings SET snapshot=? WHERE id=?",
                        (str(snap.relative_to(self.data_dir)), sid))
        # إذا الشخص ظاهر هسه بكامرة ثانية، فهو مو داخل جديد (ماشي بين الكامرات)
        present = any(k[0] == pid and ts - v.last_ts <= gap for k, v in self._sessions.items())
        self._sessions[key] = _Session(sid, ts, q)
        return not present

    def _snap_path(self, sid: int, ts: float) -> Path:
        d = self.snaps_dir / time.strftime("%Y-%m", time.localtime(ts))
        d.mkdir(parents=True, exist_ok=True)
        return d / f"{sid}.jpg"

    # ------------------------------------------------------------------ استعلامات للواجهة
    def face_image_path(self, pid: int) -> Path:
        return self.faces_dir / f"{pid}.jpg"

    def snapshot_path(self, rel: str) -> Path:
        return self.data_dir / rel

    def list_persons(self, text: str = "", t_from: float | None = None,
                     t_to: float | None = None, cam_index: int | None = None) -> list[tuple]:
        """يرجع (id, name, first_seen, last_seen, عدد الظهور، notes)."""
        cond, args = [], []
        if t_from is not None:
            cond.append("s.end_ts >= ?")
            args.append(t_from)
        if t_to is not None:
            cond.append("s.start_ts <= ?")
            args.append(t_to)
        if cam_index is not None:
            cond.append("s.camera_index = ?")
            args.append(cam_index)
        where_s = (" AND " + " AND ".join(cond)) if cond else ""
        pcond, pargs = [], []
        text = text.strip().lstrip("#")
        if text:
            if text.isdigit():
                pcond.append("(p.id = ? OR p.name LIKE ?)")
                pargs += [int(text), f"%{text}%"]
            else:
                pcond.append("(p.name LIKE ? OR p.notes LIKE ?)")
                pargs += [f"%{text}%", f"%{text}%"]
        filtered = bool(cond)
        sql = (
            "SELECT p.id, p.name, p.first_seen, p.last_seen, COUNT(s.id), p.notes, p.notify "
            "FROM persons p "
            f"{'JOIN' if filtered else 'LEFT JOIN'} sightings s ON s.person_id = p.id{where_s} "
            f"{'WHERE ' + ' AND '.join(pcond) if pcond else ''} "
            "GROUP BY p.id ORDER BY MAX(COALESCE(s.end_ts, p.last_seen)) DESC LIMIT 5000")
        with self.lock:
            return self.db.execute(sql, args + pargs).fetchall()

    def get_person(self, pid: int) -> tuple | None:
        with self.lock:
            return self.db.execute(
                "SELECT id, name, first_seen, last_seen, notes, notify FROM persons WHERE id=?",
                (pid,)).fetchone()

    def person_meta(self, pid: int) -> tuple[str, bool]:
        """(الاسم، هل مفعّل له تنبيه) — مع ذاكرة مؤقتة لأن المعالجة تطلبها كثير."""
        with self.lock:
            m = self._meta.get(pid)
            if m is None:
                r = self.db.execute("SELECT name, notify FROM persons WHERE id=?", (pid,)).fetchone()
                m = (r[0], bool(r[1])) if r else ("", False)
                self._meta[pid] = m
            return m

    def get_sightings(self, pid: int, t_from: float | None = None, t_to: float | None = None,
                      cam_index: int | None = None) -> list[tuple]:
        """يرجع (id, camera_name, start_ts, end_ts, snapshot, camera_index)."""
        sql = ("SELECT id, camera_name, start_ts, end_ts, snapshot, camera_index "
               "FROM sightings WHERE person_id=?")
        args: list = [pid]
        if t_from is not None:
            sql += " AND end_ts >= ?"
            args.append(t_from)
        if t_to is not None:
            sql += " AND start_ts <= ?"
            args.append(t_to)
        if cam_index is not None:
            sql += " AND camera_index = ?"
            args.append(cam_index)
        sql += " ORDER BY start_ts DESC"
        with self.lock:
            return self.db.execute(sql, args).fetchall()

    def recent_sightings(self, limit: int = 50) -> list[tuple]:
        with self.lock:
            return self.db.execute(
                "SELECT s.person_id, p.name, s.camera_name, s.start_ts, s.end_ts, s.snapshot "
                "FROM sightings s JOIN persons p ON p.id=s.person_id "
                "ORDER BY s.end_ts DESC LIMIT ?", (limit,)).fetchall()

    def stats(self) -> tuple[int, int, int]:
        """(عدد الأشخاص، أشخاص اليوم، ظهور اليوم)."""
        lt = time.localtime()
        start = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
        with self.lock:
            total = self.db.execute("SELECT COUNT(*) FROM persons").fetchone()[0]
            today_p, today_s = self.db.execute(
                "SELECT COUNT(DISTINCT person_id), COUNT(*) FROM sightings WHERE end_ts >= ?",
                (start,)).fetchone()
        return int(total), int(today_p or 0), int(today_s or 0)

    # ------------------------------------------------------------------ تعديلات
    def update_person(self, pid: int, name: str, notes: str, notify: bool = False) -> None:
        with self.lock:
            self.db.execute("UPDATE persons SET name=?, notes=?, notify=? WHERE id=?",
                            (name.strip(), notes.strip(), int(notify), pid))
            self._meta.pop(pid, None)

    def merge(self, src: int, dst: int) -> None:
        """دمج شخص مكرر (src) بشخص ثاني (dst)."""
        if src == dst:
            return
        with self.lock:
            a = self.db.execute("SELECT first_seen, last_seen, best_quality, notify FROM persons WHERE id=?", (src,)).fetchone()
            b = self.db.execute("SELECT best_quality FROM persons WHERE id=?", (dst,)).fetchone()
            if a is None or b is None:
                raise ValueError("الرقم غير موجود")
            self.db.execute("BEGIN")
            try:
                self.db.execute("UPDATE embeddings SET person_id=? WHERE person_id=?", (dst, src))
                self.db.execute("UPDATE sightings SET person_id=? WHERE person_id=?", (dst, src))
                self.db.execute("UPDATE persons SET first_seen=MIN(first_seen, ?), last_seen=MAX(last_seen, ?) WHERE id=?",
                                (a[0], a[1], dst))
                if a[2] > b[0] and self.face_image_path(src).exists():
                    shutil.copyfile(self.face_image_path(src), self.face_image_path(dst))
                    self.db.execute("UPDATE persons SET best_quality=? WHERE id=?", (a[2], dst))
                self.db.execute("DELETE FROM persons WHERE id=?", (src,))
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
            self.face_image_path(src).unlink(missing_ok=True)
            # الإبقاء على أفضل البصمات فقط
            rows = self.db.execute("SELECT id FROM embeddings WHERE person_id=? ORDER BY quality DESC",
                                   (dst,)).fetchall()
            for (eid,) in rows[MAX_EMB_PER_PERSON * 2:]:
                self.db.execute("DELETE FROM embeddings WHERE id=?", (eid,))
            self.db.execute("UPDATE persons SET notify=MAX(notify, ?) WHERE id=?",
                            (int(a[3]), dst))
            self._sessions = {k: v for k, v in self._sessions.items() if k[0] != src}
            self._meta.clear()
            self._load_index()

    def delete_person(self, pid: int) -> None:
        with self.lock:
            snaps = self.db.execute("SELECT snapshot FROM sightings WHERE person_id=?", (pid,)).fetchall()
            self.db.execute("DELETE FROM persons WHERE id=?", (pid,))
            for (rel,) in snaps:
                if rel:
                    (self.data_dir / rel).unlink(missing_ok=True)
            self.face_image_path(pid).unlink(missing_ok=True)
            self._sessions = {k: v for k, v in self._sessions.items() if k[0] != pid}
            self._meta.pop(pid, None)
            self._load_index()

    def close(self) -> None:
        with self.lock:
            self.db.close()


def _imwrite(path: Path, img: np.ndarray) -> None:
    # cv2.imwrite ما يدعم المسارات العربية بويندوز، فنستخدم imencode
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if ok:
        path.parent.mkdir(parents=True, exist_ok=True)
        buf.tofile(str(path))


def imread(path: Path) -> np.ndarray | None:
    try:
        data = np.fromfile(str(path), dtype=np.uint8)
        return cv2.imdecode(data, cv2.IMREAD_COLOR) if data.size else None
    except OSError:
        return None
