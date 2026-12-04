"""اختبار سريع: يحمّل النماذج ويتأكد إن الكشف والتعرف وقاعدة البيانات تشتغل."""
import sys
import tempfile
import urllib.request
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.face_engine import FaceEngine  # noqa: E402
from app.store import Store  # noqa: E402

models = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("models")
url = "https://raw.githubusercontent.com/deepinsight/insightface/master/python-package/insightface/data/images/t1.jpg"
img = cv2.imdecode(np.frombuffer(urllib.request.urlopen(url, timeout=60).read(), np.uint8), cv2.IMREAD_COLOR)
eng = FaceEngine(models)
faces = eng.analyze(img, 0.5, 20)
print("faces:", len(faces))
assert len(faces) >= 5, "expected at least 5 faces"
st = Store(Path(tempfile.mkdtemp()))
ids1 = [st.identify(f, img, 0, "cam", 1000.0, 0.42, 0.30, 0.3, 60).person_id for f in faces]
img2 = cv2.resize(img, None, fx=0.8, fy=0.8)
ids2 = [st.identify(f, img2, 0, "cam", 1010.0, 0.42, 0.30, 0.3, 60).person_id for f in eng.analyze(img2, 0.5, 20)]
print("first pass:", ids1, "second pass:", ids2)
new_ids = {i for i in ids1 if i}
assert new_ids and {i for i in ids2 if i} <= new_ids, "the same faces must not get new ids"
print("persons:", st.stats()[0])
print("OK")
