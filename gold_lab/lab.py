"""مختبر الذهب: كل مؤشر × فريم × اتجاه × ستوب × خروج، على شموع 5 دقايق من 2016.
الاختيار من 2016-2022 بس، و2023 وبعد امتحان ما ننظرله وقت الاختيار. python3 lab.py"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
from numba import njit

import indicators as I

HERE = os.path.dirname(os.path.abspath(__file__))
COST, SWAP = .00012, .00017  # سبريد وانزلاق (0.43$ على 3,600)، وتبييت الشراء باليوم
TF = {"15min": 288, "1h": 864, "4h": 2880}  # أقصى مدة للصفقة بشموع 5 دقايق
STOPS, TARGETS = (1., 2., 3.), (.5, 1., 1.5, 2., 3., 0., -1.)  # 0 = لحد الإشارة العكسية، -1 = نص عند 1.5 وستوب متحرك 2


def load():
    m = pd.read_csv(os.path.join(HERE, "../evolution/data/XAUUSD_5m_dukascopy.csv.gz"), index_col=0, parse_dates=True)
    return m[m.high > m.low]


def bars(m, tf):
    step = pd.Timedelta(tf)
    b = m.resample(tf).agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    b.index += step
    b.attrs["step"] = step
    return b


@njit(cache=True)
def sim(ev, dr, risk, opp, tp, hold, O, H, L, C, T, cost, swap):
    """صفقة وحدة بكل مرة. الستوب قبل الهدف إذا صارن بنفس الشمعة، والفجوة تطلع بسعر الفتح."""
    n = len(ev); R = np.full(n, np.nan); X = np.zeros(n, np.int64); busy = -1; m = len(O)
    for q in range(n):
        j = ev[q]
        if j <= busy or j >= m - 2 or not risk[q] > 0: continue
        e, d, r = O[j], dr[q], risk[q]
        s, best, half, g, i = e - d * r, 0.0, False, np.nan, j
        end = min(j + hold, m - 1)
        if tp == 0: end = min(end, opp[q])
        while i < end:
            if (d > 0 and L[i] <= s) or (d < 0 and H[i] >= s):
                x = min(O[i], s) if d > 0 else max(O[i], s)
                g = (x - e) * d / r
                if half: g = .75 + .5 * g
                break
            f = ((H[i] - e) if d > 0 else (e - L[i])) / r
            if tp > 0:
                if f >= tp: g = tp; break
            elif tp == -1:
                best = max(best, f)
                if best >= 1.5:
                    half = True
                    w = e + d * max(0.0, best - 2) * r
                    if (w - s) * d > 0: s = w
            i += 1
        if np.isnan(g):
            g = (O[i] - e) * d / r
            if half: g = .75 + .5 * g
        R[q] = g - cost * e / r - (swap * e / r * int((T[i] - 79200) // 86400 - (T[j] - 79200) // 86400) if d > 0 else 0)
        X[q] = i; busy = i
    return R, X


def stat(R):
    n = len(R)
    if n < 5:
        return dict(n=n, R=0., win=0., pf=0., t=0.)
    w, l = R[R > 0].sum(), -R[R < 0].sum()
    return dict(n=n, R=R.mean(), win=100 * (R > 0).mean(), pf=w / l if l > 0 else 9., t=R.mean() / R.std() * n ** .5)


CUT = [pd.Timestamp(x, tz="UTC").timestamp() for x in ("2020-01-01", "2023-01-01", "2025-01-01")]


def run_tf(tf):
    m = load()
    b = bars(m, tf)
    T = m.index.as_unit("s").asi8
    O, H, L, C = (m[k].to_numpy() for k in ("open", "high", "low", "close"))
    d1 = bars(m, "1D")
    reg = np.sign(d1.close - I.ema(d1.close, 100)).reindex(b.index, method="ffill").to_numpy()
    a = I.atr(b).to_numpy()
    t = b.index.as_unit("s").asi8
    J = np.searchsorted(T, t + 300)
    fresh = T[np.minimum(J, len(T) - 1)] - t < 7200
    rows = []
    for name, s in I.signals(b).items():
        for d in (1, -1):
            i = np.nonzero((s == d) & fresh & (a > 0))[0]
            op = np.nonzero(s == -d)[0]
            nx = np.searchsorted(op, i, side="right")
            opp = np.where(nx < len(op), J[op[np.minimum(nx, max(len(op) - 1, 0))]] if len(op) else len(T) - 1, len(T) - 1)
            for f in ("الكل", "ويه الاتجاه", "عكسه"):
                k = np.ones(len(i), bool) if f == "الكل" else reg[i] == (d if f == "ويه الاتجاه" else -d)
                if k.sum() < 60:
                    continue
                for sl in STOPS:
                    for tp in TARGETS:
                        R, X = sim(J[i[k]], np.full(k.sum(), d), a[i[k]] * sl, opp[k], tp, TF[tf], O, H, L, C, T, COST, SWAP if d > 0 else 0.)
                        ok = ~np.isnan(R)
                        R, w = R[ok], t[i[k]][ok]
                        r = dict(name=name, tf=tf, d=d, f=f, sl=sl, tp=tp)
                        for p, q in zip("ABCD", (w < CUT[0], (w >= CUT[0]) & (w < CUT[1]), (w >= CUT[1]) & (w < CUT[2]), w >= CUT[2])):
                            r |= {p + u: v for u, v in stat(R[q]).items()}
                        r |= {"S" + u: v for u, v in stat(R[w < CUT[1]]).items()} | {"X" + u: v for u, v in stat(R[w >= CUT[1]]).items()}
                        rows.append(r)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    with Pool(3) as p:
        df = pd.concat(p.map(run_tf, list(TF)[::-1], chunksize=1))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results.csv.gz")
    df.round(4).to_csv(out, index=False)
    print(len(df), "طريقة،", df.name.nunique(), "مؤشر")
