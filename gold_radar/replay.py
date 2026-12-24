"""إعادة أيام سابقة ساعة بساعة على نفس كود المراقبة، للتأكد من الإشارات والمتابعة.
python3 replay.py 2026-12-08 2026-12-16"""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

import pandas as pd

import factors as F
import radar
import sources

a, z = (pd.Timestamp(v, tz="UTC") for v in sys.argv[1:3])
H = sources.fetch_all("1h", "730d")
R5, R15, C = sources.yahoo("GC=F", "5m", "60d"), sources.yahoo("GC=F", "15m", "60d"), sources.cot()
d = tempfile.mkdtemp()
radar.STATE, radar.OUT = os.path.join(d, "state.json"), os.path.join(d, "data.json")
now = [0]
cut = lambda b: b[b.index <= pd.Timestamp(now[0], unit="s", tz="UTC")]


def fetch_all(*_):
    o = {k: cut(v) for k, v in H.items()}
    o["gold"].attrs["last_trade"] = now[0] - 600
    return o


def spot():
    b = radar.to_spot(cut(R5)[-1:], .41)
    return float(b.close.iloc[-1]), now[0]


sources.fetch_all, sources.spot = fetch_all, spot
sources.gold_live = lambda: {s: (OSError(), OSError()) for s in (300, 900, 3600)}
sources.yahoo = lambda s, i, r: cut({"5m": R5, "15m": R15}[i])[-1400:]
radar.cached = lambda name, fn, age=0: C if name == 'cot' else []
csv = pd.read_csv
cache = {}


def read(f, **k):
    if f not in cache:
        cache[f] = csv(f, **k)
    return cache[f]


pd.read_csv = read
radar.time.time = lambda: now[0]
# العوامل الجانبية ما تأثر على الإشارات: نحسبها مرة وحدة حتى يخلص بسرعة
full = F.drivers(H, H["gold"].index, C)
F.drivers = lambda m, idx, cot=None: full.reindex(idx, method="ffill")
n = push = 0
t = a + pd.Timedelta("13min")
while t < z:
    now[0] = int(t.timestamp())
    f = io.StringIO()
    with redirect_stdout(f):
        radar.main()
    if not f.getvalue().startswith("CLOSED"):
        n += 1
    for line in f.getvalue().splitlines():
        if line.startswith(("PUSH", "INFO", "ERROR")):
            push += line.startswith("PUSH")
            print(radar.day(now[0]), radar.clock(now[0]), line[:210])
    t += pd.Timedelta("15min")
st = json.load(open(radar.STATE))
print(f"== فحوصات {n}، إشعارات {push}، صفقات {[(radar.GR[q['grade']], q['R']) for q in st['log']]}، مفتوحة {list(st['trades'])}")
