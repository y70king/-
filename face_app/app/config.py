"""المسارات والإعدادات."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


def app_dir() -> Path:
    """مجلد البرنامج (جنب ملف exe)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_dir() -> Path:
    """مجلد الملفات المضمّنة (النماذج)."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", app_dir()))
    return app_dir()


def models_dir() -> Path:
    for p in (app_dir() / "models", resource_dir() / "models"):
        if (p / "det_10g.onnx").exists():
            return p
    return app_dir() / "models"


def data_dir() -> Path:
    d = app_dir() / "data"
    try:
        d.mkdir(parents=True, exist_ok=True)
        test = d / ".write_test"
        test.write_text("ok")
        test.unlink()
        return d
    except OSError:
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "FaceWatch" / "data"
        base.mkdir(parents=True, exist_ok=True)
        return base


@dataclass
class CameraConfig:
    enabled: bool = True
    name: str = ""
    channel: int = 1
    custom_url: str = ""   # إذا انكتب، ينستخدم بدل رابط الـ DVR


@dataclass
class Settings:
    dvr_ip: str = "192.168.1.108"
    rtsp_port: int = 554
    username: str = "admin"
    password: str = ""
    subtype: int = 0                 # 0 = البث الرئيسي (أوضح للوجوه)، 1 = البث الفرعي (أخف)
    cameras: list[CameraConfig] = field(default_factory=list)

    process_fps: float = 2.0         # كم صورة بالثانية تنفحص من كل كامرة
    det_size: int = 640              # حجم صورة الكشف (640 أدق، 480 أسرع)
    det_threshold: float = 0.6       # أقل ثقة لاعتبار الشي وجه
    min_face_size: int = 40          # أصغر وجه (بكسل) ينفحص
    match_threshold: float = 0.42    # فوك هالقيمة = نفس الشخص
    new_person_threshold: float = 0.30  # تحت هالقيمة + جودة زينة = شخص جديد
    min_new_quality: float = 0.45    # أقل جودة لتسجيل شخص جديد
    session_gap_sec: int = 60        # إذا اختفى الشخص أكثر من هالمدة، تنحسب ظهور جديد
    use_gpu: bool = False
    autostart: bool = True           # تشغيل المراقبة تلقائياً عند فتح البرنامج
    configured: bool = False         # انحفظت الإعدادات مرة وحدة على الأقل

    # تنبيهات تلكرام
    telegram_enabled: bool = False
    telegram_token: str = ""
    telegram_chat_ids: str = ""      # أكثر من واحد؟ افصل بينهم بفاصلة
    notify_cooldown_min: int = 10    # ما يعيد التنبيه لنفس الشخص قبل هالمدة
    notify_cameras: list[int] = field(default_factory=list)  # أرقام الكامرات (فارغ = كلها)

    def chat_id_list(self) -> list[str]:
        return [c.strip() for c in self.telegram_chat_ids.replace("،", ",").split(",") if c.strip()]

    def ensure_cameras(self, count: int = 8) -> None:
        while len(self.cameras) < count:
            n = len(self.cameras) + 1
            self.cameras.append(CameraConfig(name=f"كامرة {n}", channel=n))

    def rtsp_url(self, cam: CameraConfig) -> str:
        if cam.custom_url.strip():
            return cam.custom_url.strip()
        from urllib.parse import quote
        user = quote(self.username, safe="")
        pwd = quote(self.password, safe="")
        return (f"rtsp://{user}:{pwd}@{self.dvr_ip}:{self.rtsp_port}"
                f"/cam/realmonitor?channel={cam.channel}&subtype={self.subtype}")

    # ---- حفظ وتحميل ----
    @staticmethod
    def path() -> Path:
        return data_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        s = cls()
        p = cls.path()
        if p.exists():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                cams = raw.pop("cameras", [])
                for k, v in raw.items():
                    if hasattr(s, k):
                        setattr(s, k, type(getattr(s, k))(v))
                s.cameras = [CameraConfig(**{k: v for k, v in c.items()
                                             if k in CameraConfig.__dataclass_fields__})
                             for c in cams]
            except Exception:
                pass
            s.configured = True
        s.ensure_cameras(8)
        return s

    def save(self) -> None:
        self.configured = True
        self.path().write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2),
                               encoding="utf-8")
