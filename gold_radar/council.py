"""مجلس المؤشرات: 24 مؤشر اتجاه مشهور من TradingView، كل واحد يصوّت صعود (+1) أو نزول (-1)، والنتيجة نسبة الاتفاق.
نفس المعادلات بالضبط موجودة بمؤشر TradingView: gold_council.pine. الاختبار: python3 council.py → council.json"""
import json
import os

import numpy as np
import pandas as pd

import factors as F

try:
    from numba import njit
except ImportError:  # الرادار يشتغل بدونها، بس الاختبار يصير أبطأ
    njit = lambda f: f

HERE = os.path.dirname(os.path.abspath(__file__))
# شراء: 90% يتفقون على الفريم، واليومي 50% أو أكثر. الستوب مرتين ATR، والخروج لما التصويت ينقلب تحت الصفر.
RULE = dict(agree=.9, daily=.5, stop=2., hold={"15min": 24, "1h": 72})
ema, rma, atr = F.ema, F.rma, F.atr


def wma(x, n):
    w = np.arange(1, n + 1, dtype=float)
    v = np.convolve(x.to_numpy(), w[::-1] / w.sum(), "full")[:len(x)]
    v[:n - 1] = np.nan
    return pd.Series(v, x.index)


def hma(x, n):
    return wma((2 * wma(x, n // 2) - wma(x, n)).fillna(x), int(n ** .5))


def true_range(b):
    p = b.close.shift()
    return pd.concat([b.high - b.low, (b.high - p).abs(), (b.low - p).abs()], axis=1).max(axis=1)


@njit
def _supertrend(h, l, c, a, k):
    d = np.ones(len(c)); up = np.zeros(len(c)); dn = np.zeros(len(c))
    for i in range(len(c)):
        m = (h[i] + l[i]) / 2
        up[i], dn[i] = m + k * a[i], m - k * a[i]
        if i == 0 or np.isnan(a[i - 1]):
            continue
        if not (up[i] < up[i - 1] or c[i - 1] > up[i - 1]): up[i] = up[i - 1]
        if not (dn[i] > dn[i - 1] or c[i - 1] < dn[i - 1]): dn[i] = dn[i - 1]
        d[i] = 1 if c[i] > up[i - 1] else -1 if c[i] < dn[i - 1] else d[i - 1]
    return d


@njit
def _utbot(c, loss):
    d = np.zeros(len(c)); s = c[0]
    for i in range(1, len(c)):
        if np.isnan(loss[i]):
            s = c[i]
            continue
        p = s
        if c[i] > p and c[i - 1] > p: s = max(p, c[i] - loss[i])
        elif c[i] < p and c[i - 1] < p: s = min(p, c[i] + loss[i])
        else: s = c[i] - loss[i] if c[i] > p else c[i] + loss[i]
        d[i] = 1 if c[i] > s else -1
    return d


@njit
def _halftrend(h, l, c, hh, ll, hm, lm):
    d = np.zeros(len(c)); down = up_next = False; mxl, mnh = l[0], h[0]
    for i in range(1, len(c)):
        if np.isnan(hm[i]):
            continue
        if up_next:
            mxl = max(ll[i], mxl)
            if hm[i] < mxl and c[i] < l[i - 1]: down, up_next, mnh = True, False, hh[i]
        else:
            mnh = min(hh[i], mnh)
            if lm[i] > mnh and c[i] > h[i - 1]: down, up_next, mxl = False, True, ll[i]
        d[i] = -1 if down else 1
    return d


@njit
def _rangefilter(c, r):
    d = np.zeros(len(c)); f = c[0]
    for i in range(1, len(c)):
        p = f
        if np.isnan(r[i]):
            f = c[i]
            continue
        f = max(p, c[i] - r[i]) if c[i] > p else min(p, c[i] + r[i])
        d[i] = 1 if f > p else -1 if f < p else d[i - 1]
    return d


@njit
def _qqe(r, dar):
    d = np.zeros(len(r)); lb = sb = 0.0; t = 1
    for i in range(1, len(r)):
        if np.isnan(dar[i]) or np.isnan(r[i - 1]):
            continue
        nl, ns, pl, ps = r[i] - dar[i], r[i] + dar[i], lb, sb
        lb = max(pl, nl) if r[i - 1] > pl and r[i] > pl else nl
        sb = min(ps, ns) if r[i - 1] < ps and r[i] < ps else ns
        if r[i] > ps and ps > 0: t = 1
        elif r[i] < pl: t = -1
        d[i] = t
    return d


@njit
def _structure(h, l, c, k):
    """هيكل السوق (SMC): آخر كسر بالإغلاق لقمة أو قاع مؤكدين بـ k شموع من كل جهة."""
    d = np.zeros(len(c)); ph = pl = np.nan; t = 0
    for i in range(2 * k, len(c)):
        j = i - k
        if h[j] == h[j - k:i + 1].max(): ph = h[j]
        if l[j] == l[j - k:i + 1].min(): pl = l[j]
        if c[i] > ph: t = 1
        elif c[i] < pl: t = -1
        d[i] = t
    return d


def states(b):
    """صوت كل مؤشر عند إغلاق كل شمعة: +1 صعود، -1 نزول، 0 بعده ما قرر. الأعمدة بترتيب العرض."""
    ix, h, l, c = b.index, b.high, b.low, b.close
    H, L, C = (x.to_numpy(float) for x in (h, l, c))
    keep = lambda up, dn: pd.Series(np.where(up, 1., np.where(dn, -1., np.nan)), ix).ffill()
    side = lambda x: keep(x > 0, x < 0)
    s, tr, mid2 = {}, true_range(b), (h + l) / 2
    sma = lambda x, n: x.rolling(n).mean()
    # مؤشرات تتبع الاتجاه
    s["Supertrend 10,3"] = _supertrend(H, L, C, atr(b, 10).to_numpy(), 3.)
    s["Supertrend 14,4"] = _supertrend(H, L, C, atr(b, 14).to_numpy(), 4.)
    s["UT Bot"] = _utbot(C, 3 * atr(b, 10).to_numpy())
    s["HalfTrend"] = _halftrend(H, L, C, h.rolling(2).max().to_numpy(), l.rolling(2).min().to_numpy(), sma(h, 2).to_numpy(), sma(l, 2).to_numpy())
    a22 = atr(b, 22)
    s["Chandelier Exit"] = keep(c > (l.rolling(22).min() + 3 * a22).shift(), c < (h.rolling(22).max() - 3 * a22).shift())
    bl, w = hma(c, 60), .2 * ema(tr, 60)
    s["SSL Hybrid"] = keep(c > bl + w, c < bl - w)
    s["Range Filter"] = _rangefilter(C, (3 * ema(ema(c.diff().abs(), 100), 199)).to_numpy())
    g = c
    for _ in range(4):
        g = ema(g, 36) if g is c else g.ewm(span=36, adjust=False).mean()
    w = 1.4 * ema(tr, 36)
    s["Gaussian Channel"] = keep(c > g + w, c < g - w)
    # متوسطات
    s["EMA 20/50"] = side(ema(c, 20) - ema(c, 50))
    s["EMA 50/200"] = side(ema(c, 50) - ema(c, 200))
    s["Hull 55"] = side(hma(c, 55).diff())
    e = c
    for _ in range(3):
        z = e.ewm(span=8, adjust=False).mean()
        e = 1.7 * z - .7 * z.ewm(span=8, adjust=False).mean()
    s["Tillson T3"] = side(e.diff())
    s["Trend Magic"] = side(c - sma(c, 20))
    # زخم
    s["MACD"] = side(ema(c, 12) - ema(c, 26))
    s["RSI 50"] = side(F.rsi(c) - 50)
    r = ema(F.rsi(c, 6), 5)
    s["QQE Mod"] = _qqe(r.to_numpy(), (3 * ema(ema(r.diff().abs(), 11), 11)).to_numpy())
    s["Awesome Oscillator"] = side(sma(mid2, 5) - sma(mid2, 34))
    x = np.log(c)
    for _ in range(3):
        x = x.ewm(span=15, adjust=False).mean()
    s["TRIX"] = side(x.diff())
    t = np.arange(20) - 9.5
    v = (c - ((h.rolling(20).max() + l.rolling(20).min()) / 2 + sma(c, 20)) / 2).fillna(0)
    s["Squeeze Momentum"] = side(pd.Series(np.convolve(v, t[::-1] / (t ** 2).sum() * 9.5, "full")[:len(c)], ix) + sma(v, 20))
    # كسر وهيكل
    s["Donchian 55"] = keep(c > h.shift().rolling(55).max(), c < l.shift().rolling(55).min())
    k = lambda n: (h.rolling(n).max() + l.rolling(n).min()) / 2
    A, B = ((k(9) + k(26)) / 2).shift(26), k(52).shift(26)
    s["Ichimoku"] = keep((c > A) & (c > B), (c < A) & (c < B))
    # عدد الشموع من آخر أعلى قمة وأوطى قاع بـ 26 شمعة (الأحدث إذا تساوت)
    last = lambda x: 25 - np.argmax(np.lib.stride_tricks.sliding_window_view(x, 26)[:, ::-1], axis=1)
    ar = np.r_[np.zeros(25), last(H) - last(-L)] if len(c) > 26 else np.zeros(len(c))
    s["Aroon 25"] = side(pd.Series(ar, ix))
    s["Vortex 14"] = side((h - l.shift()).abs().rolling(14).sum() - (l - h.shift()).abs().rolling(14).sum())
    s["هيكل السوق SMC"] = _structure(H, L, C, 5)
    return pd.DataFrame({k: np.nan_to_num(np.asarray(q, float)) for k, q in s.items()}, ix)


def vote(b):
    """نسبة الاتفاق من -1 (كلهم نزول) لـ +1 (كلهم صعود)."""
    return states(b).mean(axis=1)


def daily(h):
    """تصويت اليومي من شموع الساعة. اليوم اللي بعده مفتوح ما ينحسب."""
    d = F.resample(h, "1D")
    return vote(d[d.index <= h.index[-1]])


def entries(v, vd, d=1, agree=RULE["agree"], day=RULE["daily"]):
    """أول شمعة يوصل بيها الاتفاق للحد، واليومي وياه."""
    v, vd = d * v.to_numpy(), d * vd.to_numpy()
    return (v >= agree - 1e-9) & (np.r_[9., v[:-1]] < agree - 1e-9) & (vd >= day - 1e-9)


# ---------------- الاختبار
COST, SWAP = .00012, .00017


@njit
def _walk(J, risk, flip, d, hold, tp, O, H, L, N, cost, swap):
    """صفقة وحدة بكل مرة: ستوب، هدف (إذا موجود)، لو انقلاب التصويت."""
    R = np.full(len(J), np.nan); busy = -1
    for q in range(len(J)):
        j = J[q]
        if j <= busy or j >= len(O) - 2 or not risk[q] > 0:
            continue
        e, r = O[j], risk[q]
        s, i, end, x = e - d * r, j, min(j + hold, flip[q], len(O) - 1), np.nan
        while i < end:
            if (d > 0 and L[i] <= s) or (d < 0 and H[i] >= s):
                x = min(O[i], s) if d > 0 else max(O[i], s)
                break
            if tp > 0 and ((d > 0 and H[i] >= e + tp * r) or (d < 0 and L[i] <= e - tp * r)):
                x = e + d * tp * r
                break
            i += 1
        if np.isnan(x):
            x = O[i]
        R[q], busy = ((x - e) * d - cost * e - (swap * e * (N[i] - N[j]) if d > 0 else 0)) / r, i
    return R


def test(m, tf, d=1, tp=0., delay=300, V=None, **kw):
    """m شموع 5 دقايق بفهرس وقت الفتح. يرجع سلسلة نتائج بالمخاطرة، فهرسها وقت الإشارة."""
    p = RULE | kw
    b, v, vd = V or prepare(m, tf)
    T, t = m.index.as_unit("s").asi8, b.index.as_unit("s").asi8
    J = np.searchsorted(T, t + delay)
    fresh = T[np.minimum(J, len(T) - 1)] - t < 7200
    i = np.nonzero(entries(v, vd, d, p["agree"], p["daily"]) & fresh)[0]
    off = np.nonzero(d * v.to_numpy() < 0)[0]
    k = np.searchsorted(off, i, side="right")
    flip = np.where(k < len(off), J[off[np.minimum(k, len(off) - 1)]], len(T) - 1)
    O, H, L = (m[q].to_numpy() for q in ("open", "high", "low"))
    R = _walk(J[i], (atr(b) * p["stop"]).to_numpy()[i], flip, float(d), p["hold"][tf] * 12, tp, O, H, L, (T - 79200) // 86400, COST, SWAP)
    return pd.Series(R, b.index[i]).dropna()


def prepare(m, tf):
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    f = lambda q: (lambda z: z.set_axis(z.index + pd.Timedelta(q)))(m.resample(q).agg(agg).dropna())
    b, h = f(tf), f("1h")
    return b, vote(b), F.on(daily(h), b.index).fillna(0)


def stat(R):
    if len(R) < 2:
        return {"n": len(R)}
    e, lose = np.cumsum(R.to_numpy()), "".join("L" if x <= 0 else "W" for x in R)
    return {"n": len(R), "avgR": round(R.mean(), 3), "win": round(100 * (R > 0).mean()), "pf": round(R[R > 0].sum() / -R[R <= 0].sum(), 2),
            "sumR": round(e[-1], 1), "dd": round(float((np.maximum.accumulate(np.r_[0, e])[1:] - e).max()), 1), "streak": max(map(len, lose.split("W"))),
            "t": round(R.mean() / R.std() * len(R) ** .5, 2)}


if __name__ == "__main__":
    m = pd.read_csv(os.path.join(HERE, "../evolution/data/XAUUSD_5m_dukascopy.csv.gz"), index_col=0, parse_dates=True)
    m, out = m[m.high > m.low], {}
    for tf in ("15min", "1h"):
        V = prepare(m, tf)
        for d in (1, -1):
            R = test(m, tf, d, V=V)
            out[f"{tf} {'buy' if d > 0 else 'sell'}"] = stat(R) | {"split": [stat(R[a:z]) for a, z in ((None, "2019"), ("2020", "2022"), ("2023", "2024"), ("2025", None))],
                                                                   "years": {str(y): round(float(q.sum()), 1) for y, q in R.groupby(R.index.year)}}
    json.dump(out, open(os.path.join(HERE, "council.json"), "w"), ensure_ascii=False, indent=1, default=float)
    for k, v in out.items():
        print(k, {a: b for a, b in v.items() if a != "split"}, "\n  ", [(q.get("n"), q.get("avgR")) for q in v["split"]])
