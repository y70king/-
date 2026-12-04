"""نقطة تشغيل البرنامج."""
from __future__ import annotations

import sys
import traceback
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from app.config import Settings, data_dir  # noqa: E402
from app.store import Store  # noqa: E402
from app.ui.common import apply_dark_theme  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402


def _log_errors(exc_type, exc, tb):
    text = "".join(traceback.format_exception(exc_type, exc, tb))
    try:
        with open(data_dir() / "errors.log", "a", encoding="utf-8") as fh:
            fh.write(text + "\n")
    except OSError:
        pass
    sys.__excepthook__(exc_type, exc, tb)


def main() -> int:
    sys.excepthook = _log_errors
    app = QApplication(sys.argv)
    app.setApplicationName("FaceWatch")
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    apply_dark_theme(app)
    try:
        settings = Settings.load()
        store = Store(data_dir())
    except Exception as e:
        QMessageBox.critical(None, "خطأ", f"تعذر فتح قاعدة البيانات:\n{e}")
        return 1
    win = MainWindow(settings, store)
    win.show()
    code = app.exec()
    store.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
