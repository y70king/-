"""ينزل نماذج التعرف على الوجوه (InsightFace buffalo_l) إلى مجلد models."""
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = "https://github.com/deepinsight/insightface/releases/download/v0.7/buffalo_l.zip"
NEEDED = ("det_10g.onnx", "w600k_r50.onnx")


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "models"
    out.mkdir(parents=True, exist_ok=True)
    if all((out / n).exists() for n in NEEDED):
        print("النماذج موجودة:", out)
        return
    print("جاري التنزيل...", URL)
    data = urllib.request.urlopen(URL, timeout=300).read()
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for info in z.infolist():
            name = Path(info.filename).name
            if name in NEEDED:
                (out / name).write_bytes(z.read(info))
                print("تم:", name)
    missing = [n for n in NEEDED if not (out / n).exists()]
    if missing:
        sys.exit(f"ملفات ناقصة: {missing}")


if __name__ == "__main__":
    main()
