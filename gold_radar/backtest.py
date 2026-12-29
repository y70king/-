"""اختبار القواعد على 10 سنين بشموع 5 دقايق. التشغيل: python3 backtest.py  → يكتب backtest.json"""
import json
import os

import numpy as np
import pandas as pd

import setups as S
import targets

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
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    b = m.resample("1h").agg(agg | {"volume": "sum"}).dropna()
    b.index += pd.Timedelta("1h")
    b15 = m.resample("15min").agg(agg).dropna()
    b15.index += pd.Timedelta("15min")
    x, _ = S.frame(b)
    x15 = S.frame15(b15, b)
    sg, sg15 = S.signals(x, **S.LOOSE), S.signals(x15)
    T = m.index.as_unit("s").asi8
    H, L, O, C = (m[k].to_numpy() for k in ("high", "low", "open", "close"))

    def sim(x, sg, kinds, hold, slots, use, delay=DELAY):
        """يمشي على الإشارات بالترتيب مثل المراقبة: عدد صفقات محدود، وما تتكرر نفس القاعدة وهي مفتوحة."""
        names = list(sg.columns)
        t, a, sv, out, busy = x.index.as_unit("s").asi8, x.atr4.to_numpy(), sg.to_numpy(), [], {}
        for i in np.nonzero(sv.any(axis=1))[0]:
            busy = {k: v for k, v in busy.items() if v > t[i]}
            ks = [k for q, k in enumerate(names) if sv[i, q] and k in kinds and use(k, sv[i, q])]
            if not ks or len(busy) >= slots or ks[0] in busy or not a[i] > 0:
                continue
            j = np.searchsorted(T, t[i] + delay)
            if j >= len(T) - 2 or T[j] - t[i] > 7200:
                continue
            k = ks[0]
            d, r = int(sv[i, names.index(k)]), a[i] * kinds[k][1]
            tr = dict(d=d, entry=O[j], risk=r, stop=O[j] - d * r, best=0., half=False)
            q, end = j, min(j + hold * 12, len(T) - 1)
            while q < end:
                S.step(tr, H[q], L[q])
                if tr.get("done"):
                    break
                q += 1
            if not tr.get("done"):
                g = (C[q] - tr["entry"]) * d / r
                tr["R"] = .5 * S.PARTIAL + .5 * g if tr["half"] else g
            out.append((t[i], k, d, tr["R"] - COST * O[j] / r))
            busy[k] = T[q]
        P = pd.DataFrame(out, columns=["t", "s", "d", "R"])
        P.index = pd.DatetimeIndex(pd.to_datetime(P.t, unit="s", utc=True), name=None)
        return P
    ok = lambda k, d: S.grade(k, d) != "weak"

    def small():
        """رصيد صغير: إشارات الساعة والربع سوا (بدون الضعيفة)، صفقة وحدة بكل مرة، الستوب يتحمله الرصيد، وتطلع كلها بالهدف الأول من الشارت (نفس متابعة الإشارات)."""
        lv = targets.build(b, b15)
        E, out, busy = [], [], 0
        for x_, sg_, kinds, hold, gr, use in ((x, sg, S.SETUPS, S.HOLD, "medium", ok), (x15, sg15, S.QUICK, S.QUICK_HOLD, "quick", lambda k, d: True)):
            a = x_.atr4.to_numpy()
            for i in np.nonzero(sg_.to_numpy().any(axis=1))[0]:
                E += [(int(sg_.index[i].timestamp()), hold, gr, int(v), a[i] * kinds[k][1]) for k, v in sg_.iloc[i].items() if v and k in kinds and use(k, v)]
        for t, hold, gr, d, r in sorted(E, key=lambda q: q[0]):
            j = np.searchsorted(T, t + 300)
            if t < busy or j >= len(T) - 2 or T[j] - t > 7200 or not S.fits(r, O[j]):
                continue
            e, end = O[j], min(j + hold * 12, len(T) - 1)
            tr = dict(d=d, stop=e - d * r, target=targets.goals(lv, t, e, d, r, gr)[0]["p"])
            for q in range(j, end):
                if (z := S.full_step(tr, O[q], H[q], L[q])) is not None:
                    break
            else:
                q, z = end, C[end]
            out.append((t, d, ((z - e) * d - COST * e) / r))
            busy = T[q]
        F = pd.DataFrame(out, columns=["t", "d", "R"])
        F.index = pd.DatetimeIndex(pd.to_datetime(F.t, unit="s", utc=True), name=None)
        return F
    P = sim(x, sg, S.SETUPS, S.HOLD, S.SLOTS, ok)
    W = sim(x, sg, S.SETUPS, S.HOLD, 1, lambda k, d: not ok(k, d))
    Q = sim(x15, sg15, S.QUICK, S.QUICK_HOLD, 1, lambda k, d: True)
    Q30 = sim(x15, sg15, S.QUICK, S.QUICK_HOLD, 1, lambda k, d: True, 1800)

    Zn = sim(x15, S.zone_signals(x15), S.ZONES, S.QUICK_HOLD, 1, lambda k, d: True)
    # شراء والاتجاه العام نازل (تجربة على الورق بس)
    against = lambda x, **k: S.signals(x.assign(regime=1.), **k).where(x.regime < 0, 0)
    A1 = sim(x, against(x, **S.LOOSE), S.SETUPS, S.HOLD, 1, lambda k, d: True)
    A2 = sim(x15, against(x15), S.QUICK, S.QUICK_HOLD, 1, lambda k, d: True)

    def st(q):
        if not len(q):
            return {"n": 0}
        eq = q.R.cumsum()
        return {"n": len(q), "avgR": round(q.R.mean(), 3), "win": round(100 * (q.R > 0).mean()), "t": round(q.R.mean() / q.R.std() * len(q) ** .5, 2),
                "dd": round((eq.cummax().clip(lower=0) - eq).max(), 1), "sumR": round(q.R.sum(), 1),
                "streak": int(max((sum(1 for _ in g) for k, g in __import__("itertools").groupby(q.R <= 0) if k), default=0))}
    wk = lambda q: round(len(q) / (P.index[-1] - P.index[0]).days * 7, 1)
    old, new = (lambda q: q[q.index < "2023"]), (lambda q: q[q.index >= "2023"])
    Sm = small()
    A = pd.concat([P, Q]).rename_axis(None).sort_index(kind="stable")
    res = {"from": str(P.index[0].date()), "to": str(P.index[-1].date()), "per_week": wk(P), "quick_week": wk(Q), "weak_week": wk(W),
           "all": st(P), "buy": st(P[P.d > 0]), "sell": st(P[P.d < 0]), "weak_sell": st(W), "quick": st(Q),
           "quick_buy": st(Q[Q.d > 0]), "quick_sell": st(Q[Q.d < 0]), "quick_30min": st(Q30), "both": st(A), "zone_buy": st(Zn[Zn.d > 0]), "zone_sell": st(Zn[Zn.d < 0]),
           "zone_split": [[st(old(q)), st(new(q))] for q in (Zn[Zn.d > 0], Zn[Zn.d < 0])], "against": st(pd.concat([A1, A2])),
           "against_split": [[st(old(q)), st(new(q))] for q in (A1, A2)],
           "split": {k: [st(old(q)), st(new(q))] for k, q in (("main", P), ("quick", Q), ("sell", P[P.d < 0]))},
           "small": {k: {n: st(g) for n, g in (("all", q), ("old", old(q)), ("new", new(q)))} for k, q in (("buy", Sm[Sm.d > 0]), ("sell", Sm[Sm.d < 0]))},
           "years": {str(y): st(g) for y, g in A.groupby(A.index.year)}}
    res["range"] = range_model(b, x)
    json.dump(res, open(os.path.join(HERE, "backtest.json"), "w"), ensure_ascii=False, indent=1, default=float)
    return res


if __name__ == "__main__":
    for k, v in run().items():
        print(k, v if k not in ("years", "split", "small") else "\n  " + "\n  ".join(f"{a} {b}" for a, b in v.items()))
