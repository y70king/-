"""اختبار القواعد على 10 سنين بشموع 5 دقايق. التشغيل: python3 backtest.py  → يكتب backtest.json"""
import json
import os

import numpy as np
import pandas as pd

import setups as S

HERE = os.path.dirname(os.path.abspath(__file__))
COST = .00012  # سبريد + انزلاق كنسبة من السعر (≈ 0.43$ على 3,600)
DELAY = 900    # ندخل بعد ربع ساعة من إغلاق الشمعة (وقت وصول الإشعار)


def range_model(b, x):
    """مدى الـ12 ساعة الجاية: يتدرب على ما قبل 2023 ويتفحص على ما بعدها."""
    H = b.high[::-1].rolling(12).max()[::-1].shift(-1)
    L = b.low[::-1].rolling(12).min()[::-1].shift(-1)
    X = S.range_features(x)
    q = pd.concat([X, np.log((H - L) / b.close).rename("y"), (H / b.close - 1).rename("u"), (1 - L / b.close).rename("d")], axis=1).replace([np.inf, -np.inf], np.nan).dropna()
    A, tr = q[X.columns], q.index < "2023"
    B = np.linalg.lstsq(A[tr], q.y[tr], rcond=None)[0]
    P = np.exp(A @ B)
    ku, kd = (q.u / P)[tr].quantile(.85), (q.d / P)[tr].quantile(.85)
    te = ~tr
    return {"coef": dict(zip(X.columns, B.round(5).tolist())), "up": float(ku), "dn": float(kd), "typical": float(np.median(np.exp(q.y[te]))),
            "corr_test": round(float(np.corrcoef(np.log(P[te]), q.y[te])[0, 1]), 2),
            "inside_test": round(100 * float(((q.u <= ku * P) & (q.d <= kd * P))[te].mean()))}


def run():
    m = pd.read_csv(os.path.join(HERE, "../evolution/data/XAUUSD_5m_dukascopy.csv.gz"), index_col=0, parse_dates=True)
    b = m.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()
    b.index += pd.Timedelta("1h")
    x, _ = S.frame(b)
    sg = S.signals(x)
    T = m.index.as_unit("s").asi8
    H, L, O, C = (m[k].to_numpy() for k in ("high", "low", "open", "close"))
    t = x.index.as_unit("s").asi8
    a4, sv = x.atr4.to_numpy(), sg.to_numpy()

    names = list(S.SETUPS)

    def sim(cols, names, weak=False):
        use = lambda i, q: sv[i, q] and (weak or S.grade(names[q], sv[i, q]) != "weak")

        out, busy = [], 0
        for i in range(len(t)):
            if not any(use(i, q) for q in cols):
                continue
            if t[i] < busy or not a4[i] > 0:
                continue
            j = np.searchsorted(T, t[i] + DELAY)
            if j >= len(T) - 2 or T[j] - t[i] > 7200:
                continue
            k = next(q for q in cols if use(i, q))
            d, r = int(sv[i, k]), a4[i] * S.SETUPS[names[k]][1]
            tr = dict(d=d, entry=O[j], risk=r, stop=O[j] - d * r, best=0., half=False)
            q = j
            while q < min(j + S.HOLD * 12, len(T)):
                S.step(tr, H[q], L[q])
                if tr.get("done"):
                    break
                q += 1
            q = min(q, len(T) - 1)
            if not tr.get("done"):
                g = (C[q] - tr["entry"]) * d / r
                tr["R"] = .5 * S.PARTIAL + .5 * g if tr["half"] else g
            out.append((t[i], names[k], d, tr["R"] - COST * O[j] / r))
            busy = T[q]
        return pd.DataFrame(out, columns=["t", "s", "d", "R"])
    P = sim(list(range(len(names))), names)
    P.index = pd.to_datetime(P.t, unit="s", utc=True)

    def st(q):
        if not len(q):
            return {"n": 0}
        eq = q.R.cumsum()
        return {"n": len(q), "avgR": round(q.R.mean(), 3), "win": round(100 * (q.R > 0).mean()), "t": round(q.R.mean() / q.R.std() * len(q) ** .5, 2),
                "dd": round((eq.cummax().clip(lower=0) - eq).max(), 1), "sumR": round(q.R.sum(), 1),
                "streak": int(max((sum(1 for _ in g) for k, g in __import__("itertools").groupby(q.R <= 0) if k), default=0))}
    days = (P.index[-1] - P.index[0]).days
    res = {"from": str(P.index[0].date()), "to": str(P.index[-1].date()), "per_week": round(len(P) / days * 7, 1), "all": st(P),
           "buy": st(P[P.d > 0]), "sell": st(P[P.d < 0]), "with_weak": st(sim(list(range(len(names))), names, True)),
           "weak_sell": st((lambda q: q[(q.d < 0) & ~q.s.isin(S.SELL_OK)])(sim([2, 3], names, True))),
           "years": {str(y): st(g) for y, g in P.groupby(P.index.year)},
           "setups": {n: st(sim([i], names)) for i, n in enumerate(names)},
           "sell_setups": {n: st((lambda q: q[q.d < 0])(sim([i], names))) for i, n in enumerate(names)}}
    res["range"] = range_model(b, x)
    eq = P.R.cumsum()
    res["curve"] = [[int(a), round(float(v), 1)] for a, v in zip(P.t[::8], eq[::8])]
    json.dump(res, open(os.path.join(HERE, "backtest.json"), "w"), ensure_ascii=False, indent=1, default=float)
    return res


if __name__ == "__main__":
    for k, v in run().items():
        if k == "curve":
            continue
        print(k, v if k not in ("years", "setups", "sell_setups") else "\n  " + "\n  ".join(f"{a} {b}" for a, b in v.items()))
