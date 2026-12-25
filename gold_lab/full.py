"""الاختبار الكامل: كل المؤشرات والاستراتيجيات والأشكال × فريم × اتجاه × فلتر × 13 طريقة خروج، بنتيجة كل سنة لوحدها.
python3 full.py <فريم> <جزء> <عدد الأجزاء> <ملف الناتج>"""
import os
import sys

import numpy as np
import pandas as pd
from numba import njit

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../gold_radar"))
import indicators as I
import lab
import shapes
import strategies

# (ستوب ATR، هدف بالمخاطرة، ستوب متحرك بالمخاطرة). 0 ستوب = ستوب الشكل، -9 هدف = هدف الشكل، 0 هدف = لحد الإشارة العكسية أو الوقت
EXITS = {"ستوب 1.5 هدف 1": (1.5, 1, 0), "ستوب 1.5 هدف 2": (1.5, 2, 0), "ستوب 1.5 هدف 4": (1.5, 4, 0), "ستوب 1.5 عكس": (1.5, 0, 0), "ستوب 1.5 متحرك": (1.5, 0, 2),
         "ستوب 3 هدف 0.5": (3, .5, 0), "ستوب 3 هدف 1": (3, 1, 0), "ستوب 3 هدف 2": (3, 2, 0), "ستوب 3 عكس": (3, 0, 0), "ستوب 3 متحرك": (3, 0, 1),
         "الشكل بهدفه": (0, -9, 0), "الشكل هدف 2": (0, 2, 0), "الشكل متحرك": (0, 0, 2)}
HOLD = {"15min": 288, "1h": 864, "4h": 2880}
YEARS = list(range(2016, 2027))


@njit(cache=True)
def sim(ev, d, risk, tp, opp, trail, hold, O, H, L, T, cost, swap):
    """صفقة وحدة بكل مرة لكل نظام. الستوب قبل الهدف بنفس الشمعة، والفجوة بسعر الفتح، والستوب المتحرك من أعلى الشموع السابقة."""
    n = len(ev); R = np.full(n, np.nan, np.float32); X = np.zeros(n, np.int64); busy = -1; m = len(O)
    for q in range(n):
        j = ev[q]
        if j <= busy or j >= m - 2 or not risk[q] > 0: continue
        e, r = O[j], risk[q]; s = e - d * r; best = 0.0; g = np.nan; i = j
        end = min(j + hold * (3 if trail > 0 else 1), m - 1)
        if tp[q] == 0 and trail == 0: end = min(end, opp[q])
        while i < end:
            if (d > 0 and L[i] <= s) or (d < 0 and H[i] >= s):
                g = ((min(O[i], s) if d > 0 else max(O[i], s)) - e) * d / r; break
            f = ((H[i] - e) if d > 0 else (e - L[i])) / r
            if tp[q] > 0 and f >= tp[q]: g = tp[q]; break
            if trail > 0 and f > best:
                best = f; w = e + d * (best - trail) * r
                if (w - s) * d > 0: s = w
            i += 1
        if np.isnan(g): g = (O[i] - e) * d / r
        R[q] = g - cost * e / r - (swap * e / r * int((T[i] - 79200) // 86400 - (T[j] - 79200) // 86400) if d > 0 else 0)
        X[q] = i; busy = i
    return R, X


def setup(tf, m=None):
    m = lab.load() if m is None else m
    b = lab.bars(m, tf); T = m.index.as_unit("s").asi8; t = b.index.as_unit("s").asi8
    d1 = lab.bars(m, "1D"); reg = np.sign(d1.close - I.ema(d1.close, 100)).reindex(b.index, method="ffill").to_numpy()
    J = np.searchsorted(T, t + 300)
    ny = m.index.tz_convert("America/New_York").hour.to_numpy(); ok = ~np.isin(ny, (17, 18))  # السبريد واسع أول ساعة من الفتح: الدخول يتأخر لـ 7 م نيويورك
    nxt = np.where(ok, np.arange(len(T)), len(T) - 1); nxt = np.minimum.accumulate(nxt[::-1])[::-1]
    J = nxt[np.minimum(J, len(T) - 1)]
    return dict(m=m, b=b, T=T, t=t, reg=reg, J=J, a=I.atr(b).to_numpy(), fresh=T[J] - t < 3 * 3600, o=[m[k].to_numpy() for k in ("open", "high", "low")])


def everything(b):
    """كل الإشارات: الاسم → (إشارة، ستوب الشكل، هدف الشكل)."""
    S = {("مؤشر", k): (v, None, None) for k, v in I.signals(b).items()} | {("استراتيجية", k): (v, None, None) for k, v in strategies.strategies(b).items()}
    return S | {("شكل", k): v for k, v in shapes.shapes(b).items()}


def run(E, tf, sig, d, f, ex):
    """صفقات نظام واحد: (R، شمعة الدخول، شمعة الخروج)."""
    s, st, tg = sig; s = np.asarray(s); sl, tp, trail = EXITS[ex]
    k = (s == d) & E["fresh"] & (E["a"] > 0)
    if f == "ويه الاتجاه": k &= E["reg"] == d
    i = np.nonzero(k)[0]; J = E["J"][i]; n = len(E["T"])
    op = np.nonzero(s == -d)[0]; nx = np.searchsorted(op, i, side="right")
    opp = np.where(nx < len(op), E["J"][op[np.minimum(nx, max(len(op) - 1, 0))]] if len(op) else n - 1, n - 1)
    risk = st[i] if sl == 0 else E["a"][i] * sl
    target = np.where(risk > 0, tg[i] / np.maximum(risk, 1e-9), 0.) if tp == -9 else np.full(len(i), float(tp))
    R, X = sim(J, d, risk, target, opp, float(trail), HOLD[tf], *E["o"], E["T"], lab.COST, lab.SWAP)
    q = ~np.isnan(R)
    return R[q], J[q], X[q]


if __name__ == "__main__":
    tf, part, parts, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    E = setup(tf); yr = E["m"].index.year.to_numpy(); rows = []
    for (kind, nm), sig in list(everything(E["b"]).items())[part::parts]:
        for d in (1, -1):
            if (np.asarray(sig[0]) == d).sum() < 40: continue
            for f in ("الكل", "ويه الاتجاه"):
                for ex, (sl, tp, _) in EXITS.items():
                    if sl == 0 and sig[1] is None: continue
                    R, j, _x = run(E, tf, sig, d, f, ex)
                    if len(R) < 40: continue
                    y = yr[j] - 2016
                    rows.append((kind, nm, tf, d, f, ex, *np.bincount(y, minlength=11), *np.bincount(y, R, 11), *np.bincount(y, R.astype(float) ** 2, 11), *np.bincount(y, R > 0, 11)))
    c = ["kind", "name", "tf", "d", "f", "ex"] + [f"{u}{y}" for u in ("n", "s", "q", "w") for y in YEARS]
    pd.DataFrame(rows, columns=c).to_pickle(out); print(tf, part, len(rows))
