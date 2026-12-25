"""صيّاد الموجات: يدخل ويه الموجة الكبيرة بس، بستوب صغير من فريم الربع، ويخلي الصفقة تمشي أيام.
البوابة (كلها بنفس الاتجاه، من شموع يومية مسكّرة): 18 من 24 مؤشر، متوسط 200 يوم، زخم 60 يوم، زخم 250 يوم.
الدخول: شمعة ربع تسكّر خارج مدى آخر 100 شمعة. الستوب 3×ATR، وبعدها يلحق السعر من بعد 5 مخاطرات. ماكو هدف.
python3 wave.py يعيد الاختبار من 2003 ويكتب wave.json"""
import json
import os

import numpy as np
import pandas as pd

import council as K
import factors as F

HERE = os.path.dirname(os.path.abspath(__file__))
RULE = dict(vote=.5, bars=100, stop=3., trail=5., days=40)
COST, SWAP = .00012, .00017  # سبريد وانزلاق، وتبييت الشراء باليوم
GATES = ("18 من 24 مؤشر يومي", "متوسط 200 يوم", "حركة 60 يوم", "حركة سنة")


def gate(h):
    """حالة كل شرط باليومي: +1 صعود، -1 نزول، 0 مو واضح. وعمود dir إذا كلها اتفقت."""
    d = F.resample(h, "1D")
    d = d[d.index <= h.index[-1]]
    c, v = d.close, K.vote(d)
    x = pd.DataFrame({"vote": np.where(v >= RULE["vote"], 1, np.where(v <= -RULE["vote"], -1, 0)), "e200": np.sign(c - F.ema(c, 200)),
                      "m60": np.sign(c - c.shift(60)), "m250": np.sign(c - c.shift(250))}, d.index).fillna(0).astype(int)
    x["dir"] = np.where((x == 1).all(axis=1), 1, np.where((x == -1).all(axis=1), -1, 0))
    return x


def breaks(b):
    """+1 / -1 لما شمعة ربع تسكّر أول مرة خارج مدى الـ100 شمعة اللي قبلها، والمستويات اللي تنكسر بالشمعة الجاية."""
    n, c = RULE["bars"], b.close
    hi, lo = b.high.rolling(n).max(), b.low.rolling(n).min()
    s = np.where((c > hi.shift()) & (c.shift() <= hi.shift(2)), 1, np.where((c < lo.shift()) & (c.shift() >= lo.shift(2)), -1, 0))
    return pd.Series(s, b.index), hi, lo


def step(tr, o, h, l, t):
    """شمعة وحدة على صفقة مفتوحة. يرجع سعر الخروج إذا انضرب الستوب أو خلص الوقت، ويحدّث الستوب المتحرك."""
    d = tr["d"]
    if (l <= tr["stop"]) if d > 0 else (h >= tr["stop"]):
        return min(o, tr["stop"]) if d > 0 else max(o, tr["stop"])
    tr["best"] = max(tr["best"], ((h - tr["entry"]) if d > 0 else (tr["entry"] - l)) / tr["risk"])
    s = tr["entry"] + d * (tr["best"] - RULE["trail"]) * tr["risk"]
    if (s - tr["stop"]) * d > 0:
        tr["stop"] = s
    return o if t >= tr["t"] + RULE["days"] * 86400 else None


def data():
    a = pd.read_csv(os.path.join(HERE, "../gold_lab/data/XAUUSD_15m_dukascopy_2003_2016.csv.gz"), index_col=0, parse_dates=True)
    m = pd.read_csv(os.path.join(HERE, "../evolution/data/XAUUSD_5m_dukascopy.csv.gz"), index_col=0, parse_dates=True)
    m = m[m.high > m.low]
    z = pd.read_csv(os.path.join(HERE, "../gold_lab/data/XAUUSD_15m_dukascopy_2026_11_12.csv.gz"), index_col=0, parse_dates=True)
    q = pd.concat([a, m.resample("15min").agg({"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna(), z])
    q = q[~q.index.duplicated()].sort_index()
    q.index += pd.Timedelta("15min")  # الفهرس وقت الإغلاق
    return q


def test(b=None, cost=COST, late=0):
    """كل صفقات القاعدة من 2004. الدخول بفتح الشمعة الجاية، وأول ساعتين من فتح السوق ما ندخل بيها (السبريد واسع)."""
    b = data() if b is None else b
    h = F.resample(b, "1h")
    g, s, a = F.on(gate(h).dir, b.index).fillna(0).to_numpy(), breaks(b)[0].to_numpy(), F.atr(b).to_numpy()
    t, ny = b.index.as_unit("s").asi8, b.index.tz_convert("America/New_York").hour.to_numpy()
    O, H, L = (b[k].to_numpy() for k in ("open", "high", "low"))
    out, i, n = [], 0, len(b)
    ev = np.nonzero((s != 0) & (s == g) & (a > 0))[0]
    busy = -1
    for i in ev:
        j = i + 1 + late
        while j < n and ny[j - 1] in (17, 18):
            j += 1
        if i < busy or j >= n or t[j] - t[i] > 3 * 3600 + 900 * late:
            continue
        e, d, r = O[j], int(s[i]), a[i] * RULE["stop"]
        tr = dict(d=d, entry=e, risk=r, stop=e - d * r, best=0., t=t[j] - 900)
        x = None
        for k in range(j, n):
            x = step(tr, O[k], H[k], L[k], t[k] - 900)
            if x is not None:
                break
        if x is None:
            break
        nights = (t[k] - 900 - 79200) // 86400 - (t[j] - 900 - 79200) // 86400
        out.append((tr["t"], d, e, r, (x - e) * d / r - cost * e / r - (SWAP * e / r * nights if d > 0 else 0), (t[k] - t[j]) / 86400))
        busy = k
    return pd.DataFrame(out, columns=["t", "d", "entry", "risk", "R", "days"])


def stat(R):
    R = np.asarray(R, float)
    e = np.cumsum(R)
    k = best = 0
    for q in R <= 0:
        k = k + 1 if q else 0
        best = max(best, k)
    return dict(n=len(R), avgR=round(R.mean(), 3), win=round(100 * (R > 0).mean()), pf=round(R[R > 0].sum() / -R[R <= 0].sum(), 2),
                dd=round(float((np.maximum.accumulate(np.r_[0, e])[1:] - e).max()), 1), streak=best)


def account(R, risk=17., per_year=23, runs=20000, cut=0.):
    """سنة بلوت 0.01 وستوب 17$: شگد مرة الرصيد تضاعف بأي وقت، وشگد مرة خلص (ما بقى يكفي لصفقة). cut ينقص من نتيجة كل صفقة."""
    rng, out = np.random.default_rng(3), {}
    R = np.asarray(R) - cut
    for bal in (25, 50, 100, 200, 300, 500):
        x, need = np.full(runs, float(bal)), risk + 4.1
        live, two = np.ones(runs, bool), np.zeros(runs, bool)
        for _ in range(per_year):
            live &= x >= need
            x = np.where(live, x + rng.choice(R, runs) * risk, x)
            two |= x >= 2 * bal
        out[bal] = [round(100 * two.mean()), round(100 * (x < need).mean())]
    return out


def example(b, tr):
    """مسار صفقة حقيقية للرسم: الوقت، الإغلاق، والستوب المتحرك كل ساعة."""
    q = dict(d=int(tr.d), entry=float(tr.entry), risk=float(tr.risk), stop=float(tr.entry - tr.d * tr.risk), best=0., t=int(tr.t))
    out = [[q["t"], round(q["entry"], 1), round(q["stop"], 1)]]
    for t, k in b[b.index.as_unit("s").asi8 > tr.t].iterrows():
        x, s = step(q, k.open, k.high, k.low, int(t.timestamp()) - 900), int(t.timestamp())
        if x is not None or s % 7200 == 0:
            out.append([s, round(float(k.close if x is None else x), 1), round(q["stop"], 1)])
        if x is not None:
            return out


if __name__ == "__main__":
    b = data()
    q = test(b)
    y = pd.to_datetime(q.t, unit="s").dt.year
    o = {"all": stat(q.R), "buy": stat(q.R[q.d > 0]), "sell": stat(q.R[q.d < 0]), "old": stat(q.R[y < 2017]), "new": stat(q.R[y >= 2017]),
         "years": {int(k): [round(float(v.sum()), 1), len(v)] for k, v in q.R.groupby(y)}, "from": int(y.min()), "to": int(y.max()),
         "days_win": round(float(q.days[q.R > 0].median()), 1), "days_loss": round(float(q.days[q.R <= 0].median()), 1), "top10": round(float(np.sort(q.R)[-10:].sum() / q.R.sum()), 2)}
    seen = pd.Timestamp("2026-11-04", tz="UTC").timestamp()  # بعد هذا التاريخ القاعدة ما شافت شي وقت الاختيار
    z = q[q.t >= seen]
    o["fresh"] = {"n": len(z), "won": int((z.R > 0).sum()), "R": round(float(z.R.sum()), 1), "usd": round(float((z.R * z.risk).sum()))}
    o["account"], o["account_low"] = account(q.R), account(q.R, cut=.4)
    o["demo"] = example(b, z.loc[z.R.idxmax()])
    json.dump(o, open(os.path.join(HERE, "wave.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({k: v for k, v in o.items() if k != "demo"}, ensure_ascii=False), len(o["demo"]), o["demo"][0], o["demo"][-1])
