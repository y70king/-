"""الدفعة الثانية: استراتيجيات الكتب والمتداولين المشهورين، شموع يابانية، إيلرز، ديمارك، ICT، وايكوف، مواسم.
نفس شكل indicators.signals: +1 شراء / -1 بيع عند إغلاق الشمعة، وكل المستويات من شموع سكّرت."""
import numpy as np
import pandas as pd
from numba import njit

from indicators import (N, atr, cross, ema, flip, hma, on_day, range_break, rma, rsi, session, sma, stoch, tr, two, wma,
                        _fvg, _pivots, _supertrend)


@njit(cache=True)
def _td(c, h, l):
    """ديمارك: عد 9 (مكتمل) و13."""
    n = len(c); s9 = np.zeros(n); s13 = np.zeros(n); u = d = 0; cu = cd = 99
    for i in range(4, n):
        u = u + 1 if c[i] > c[i - 4] else 0
        d = d + 1 if c[i] < c[i - 4] else 0
        if d == 9 and min(l[i], l[i - 1]) <= min(l[i - 2], l[i - 3]): s9[i] = 1; cd = 0
        if u == 9 and max(h[i], h[i - 1]) >= max(h[i - 2], h[i - 3]): s9[i] = -1; cu = 0
        if cd < 13 and c[i] <= l[i - 2]:
            cd += 1
            if cd == 13: s13[i] = 1
        if cu < 13 and c[i] >= h[i - 2]:
            cu += 1
            if cu == 13: s13[i] = -1
    return s9, s13


@njit(cache=True)
def _renko(c, a, k, rev):
    """طوب رنكو بحجم k×ATR: +1/-1 لما ينقلب بعد rev طوبات."""
    n = len(c); s = np.zeros(n); base = c[0]; d = 0; size = 0.0
    for i in range(1, n):
        if not a[i] > 0: base = c[i]; continue
        if size == 0: size = k * a[i]
        up, dn = (1 if d >= 0 else rev), (1 if d <= 0 else rev)
        if c[i] >= base + up * size:
            base = c[i]; s[i] = 1 if d != 1 else 0; d = 1; size = k * a[i]
        elif c[i] <= base - dn * size:
            base = c[i]; s[i] = -1 if d != -1 else 0; d = -1; size = k * a[i]
    return s


@njit(cache=True)
def _mama(p, fast, slow):
    """MAMA / FAMA لإيلرز."""
    n = len(p); m = np.zeros(n); f = np.zeros(n); sm = np.zeros(n); dt = np.zeros(n); q1 = np.zeros(n); i1 = np.zeros(n)
    i2 = q2 = re = im = 0.0; per = 10.0; ph = 0.0
    H = lambda x, i, z: (.0962 * x[i] + .5769 * x[i - 2] - .5769 * x[i - 4] - .0962 * x[i - 6]) * z
    m[:7] = p[:7]; f[:7] = p[:7]
    for i in range(7, n):
        z = .075 * per + .54
        sm[i] = (4 * p[i] + 3 * p[i - 1] + 2 * p[i - 2] + p[i - 3]) / 10
        dt[i] = H(sm, i, z); q1[i] = H(dt, i, z); i1[i] = dt[i - 3]
        a, b = i1[i] - H(q1, i, z), q1[i] + H(i1, i, z)
        a, b = .2 * a + .8 * i2, .2 * b + .8 * q2
        re = .2 * (a * i2 + b * q2) + .8 * re; im = .2 * (a * q2 - b * i2) + .8 * im; i2, q2 = a, b
        w = per
        if im != 0 and re != 0: w = 2 * np.pi / abs(np.arctan(im / re)) if np.arctan(im / re) != 0 else per
        w = min(max(w, .67 * per), 1.5 * per); w = min(max(w, 6), 50); per = .2 * w + .8 * per
        o = ph
        if i1[i] != 0: ph = np.arctan(q1[i] / i1[i]) * 180 / np.pi
        al = max(fast / max(1.0, o - ph), slow)
        m[i] = al * p[i] + (1 - al) * m[i - 1]; f[i] = .5 * al * m[i] + (1 - .5 * al) * f[i - 1]
    return m, f


@njit(cache=True)
def _filt(x, a1, b1, b2):
    """قطبين (SuperSmoother)."""
    y = x.copy()
    for i in range(2, len(x)): y[i] = a1 * (x[i] + x[i - 1]) / 2 + b1 * y[i - 1] + b2 * y[i - 2]
    return y


@njit(cache=True)
def _kalman(x, q, r):
    n = len(x); y = np.zeros(n); v = np.zeros(n); s, d = x[0], 0.0; p11, p12, p22 = 1.0, 0.0, 1.0
    for i in range(n):
        s += d; p11 += 2 * p12 + p22 + q; p12 += p22; p22 += q * .1
        k = p11 / (p11 + r); g = p12 / (p11 + r); e = x[i] - s; s += k * e; d += g * e
        p22 -= g * p12; p12 *= (1 - k); p11 *= (1 - k); y[i], v[i] = s, d
    return y, v


@njit(cache=True)
def _recur(c, al):
    """متوسط بمعامل متغير (VIDYA / FRAMA / McGinley)."""
    y = c.copy()
    for i in range(1, len(c)): y[i] = y[i - 1] + (al[i] if al[i] == al[i] else .1) * (c[i] - y[i - 1])
    return y


@njit(cache=True)
def _profile(h, l, c, v, day, bins):
    """بروفايل حجم اليوم السابق: نقطة التركز ومنطقة القيمة 70%."""
    n = len(c); poc = np.full(n, np.nan); vah = poc.copy(); val = poc.copy(); s = 0; P = np.nan; U = np.nan; D = np.nan
    for i in range(1, n + 1):
        if i == n or day[i] != day[s]:
            lo, hi = l[s:i].min(), h[s:i].max(); w = (hi - lo) / bins
            if w > 0 and i - s > 5:
                B = np.zeros(bins)
                for j in range(s, i):
                    x0, x1 = int((l[j] - lo) / w), min(bins - 1, int((h[j] - lo) / w))
                    for q in range(min(x0, bins - 1), x1 + 1): B[q] += v[j] / (x1 - min(x0, bins - 1) + 1)
                k = int(np.argmax(B)); u = d = k; t = B[k]; T = .7 * B.sum()
                while t < T:
                    a = B[u + 1] if u + 1 < bins else -1.0; b = B[d - 1] if d > 0 else -1.0
                    if a >= b: u += 1; t += a
                    else: d -= 1; t += b
                P, U, D = lo + (k + .5) * w, lo + (u + 1) * w, lo + d * w
            else: P = U = D = np.nan
            e = i
            while e < n and day[e] == day[i]: e += 1
            poc[i:e], vah[i:e], val[i:e] = P, U, D
            s = i
    return poc, vah, val


def once(s, key):
    """أول إشارة بس بكل مفتاح (يوم، أسبوع)."""
    k = np.asarray(key)
    return s.where(~(s != 0).groupby(k).cumsum().gt(1), 0)


def prev(b, key):
    """قمة وقاع وفتح وإغلاق الفترة السابقة، وفتح الحالية."""
    k = np.asarray(key); g = b.groupby(k)
    d = pd.DataFrame({"h": g.high.max(), "l": g.low.min(), "c": g.close.last(), "o": g.open.first()})
    p = d.shift().reindex(k); p.index = b.index; op = pd.Series(d.o.reindex(k).to_numpy(), b.index)
    return p, op


def htf(b, tf):
    """شموع فريم أكبر، مسكّرة بس، على شموع الفريم الحالي."""
    x = b.resample(tf, label="right", closed="right").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    return x, lambda s: s.reindex(b.index, method="ffill")


def candles(b):
    o, h, l, c = b.open, b.high, b.low, b.close
    a = atr(b, 14).shift(); r = (h - l).clip(lower=1e-9); bd = (c - o).abs(); up, dn = c > o, c < o
    uw, lw = h - np.maximum(o, c), np.minimum(o, c) - l; big, small = bd > .7 * a, bd < .3 * a
    f = c.shift() < c.shift(6) - 1.5 * a; g = c.shift() > c.shift(6) + 1.5 * a  # نزول أو صعود قبلها
    p = lambda x, k=1: x.shift(k, fill_value=False)
    mid = (o + c) / 2; hi2, lo2 = np.maximum(h, h.shift()), np.minimum(l, l.shift())
    K = {"مطرقة / نجمة هاوية": two(f & (lw > 2 * bd) & (uw < .15 * r) & (r > .8 * a), g & (uw > 2 * bd) & (lw < .15 * r) & (r > .8 * a)),
         "مطرقة مقلوبة / رجل مشنوق": two(f & (uw > 2 * bd) & (lw < .15 * r) & (r > .8 * a), g & (lw > 2 * bd) & (uw < .15 * r) & (r > .8 * a)),
         "دوجي انعكاس": two(p(f) & p(bd < .1 * r) & p(r > .8 * a) & up & (c > h.shift()), p(g) & p(bd < .1 * r) & p(r > .8 * a) & dn & (c < l.shift())),
         "نجمة الصباح / المساء": two(p(big & dn, 2) & p(small) & big & up & (c > mid.shift(2)) & p(f, 1), p(big & up, 2) & p(small) & big & dn & (c < mid.shift(2)) & p(g, 1)),
         "خط ثاقب / غيمة سودة": two(p(big & dn) & up & (o <= c.shift()) & (c > mid.shift()) & (c < o.shift()), p(big & up) & dn & (o >= c.shift()) & (c < mid.shift()) & (c > o.shift())),
         "هارامي": two(p(big & dn) & f & up & (c < o.shift()) & (o > c.shift()) & (bd < .5 * bd.shift()), p(big & up) & g & dn & (c > o.shift()) & (o < c.shift()) & (bd < .5 * bd.shift())),
         "ثلاث جنود / غربان": two(up & p(up) & p(up, 2) & (bd > .5 * a) & p(bd > .5 * a) & p(bd > .5 * a, 2) & (uw < .3 * r), dn & p(dn) & p(dn, 2) & (bd > .5 * a) & p(bd > .5 * a) & p(bd > .5 * a, 2) & (lw < .3 * r)),
         "ثلاث داخل": two(p(big & dn, 2) & p(up) & p(c < o.shift()) & p(o > c.shift()) & up & (c > o.shift(2)), p(big & up, 2) & p(dn) & p(c > o.shift()) & p(o < c.shift()) & dn & (c < o.shift(2))),
         "ثلاث خارج": two(p(dn, 2) & p(up) & p(c > o.shift()) & p(o <= c.shift()) & up & (c > c.shift()), p(up, 2) & p(dn) & p(c < o.shift()) & p(o >= c.shift()) & dn & (c < c.shift())),
         "ملقط": two(f & ((l - l.shift()).abs() < .05 * a) & p(dn) & up & (bd > .4 * a), g & ((h - h.shift()).abs() < .05 * a) & p(up) & dn & (bd > .4 * a)),
         "ماروبوزو": two(up & (bd > .9 * r) & (r > 1.2 * a), dn & (bd > .9 * r) & (r > 1.2 * a)),
         "ركلة": two(p(big & dn) & big & up & (o >= o.shift()), p(big & up) & big & dn & (o <= o.shift())),
         "ثلاث طرق صاعدة / هابطة": two(p(big & up, 4) & p(small, 3) & p(small, 2) & p(small, 1) & (l.shift(1).rolling(3).min() > l.shift(4)) & big & up & (c > c.shift(4)), p(big & dn, 4) & p(small, 3) & p(small, 2) & p(small, 1) & (h.shift(1).rolling(3).max() < h.shift(4)) & big & dn & (c < c.shift(4))),
         "ثلاث شموع انعكاس": two((l < l.shift()) & p(l < l.shift()) & p(dn) & up & (c > h.shift()), (h > h.shift()) & p(h > h.shift()) & p(up) & dn & (c < l.shift())),
         "بار خارجي": two((h > h.shift()) & (l < l.shift()) & up & (c > h.shift()), (h > h.shift()) & (l < l.shift()) & dn & (c < l.shift())),
         "شمعتين داخل وكسر": two(p(h < h.shift()) & p(l > l.shift()) & p(h < h.shift(), 2) & p(l > l.shift(), 2) & (c > h.shift()), p(h < h.shift()) & p(l > l.shift()) & p(h < h.shift(), 2) & p(l > l.shift(), 2) & (c < l.shift())),
         "فخ (Hikkake)": two(p(h < h.shift(), 2) & p(l > l.shift(), 2) & p(l < l.shift()) & (c > h.shift(2)), p(h < h.shift(), 2) & p(l > l.shift(), 2) & p(h > h.shift()) & (c < l.shift(2))),
         "شمعة ذيل طويل عند قاع 20": two((l <= l.rolling(20).min()) & (lw > .6 * r) & (r > a), (h >= h.rolling(20).max()) & (uw > .6 * r) & (r > a)),
         "هايكن آشي 3 بلا ذيل": None}
    ha = (o + h + l + c) / 4; ho = ((o + c) / 2).shift().ewm(alpha=.5, adjust=False).mean()
    nu, nd = (ha > ho) & (np.minimum(l, ho) >= ho - .02 * a), (ha < ho) & (np.maximum(h, ho) <= ho + .02 * a)
    z = lambda x: x & p(x) & p(x, 2) & ~p(x, 3)
    K["هايكن آشي 3 بلا ذيل"] = two(z(nu), z(nd))
    return K


def strategies(b):
    o, h, l, c, v = b.open, b.high, b.low, b.close, b.volume
    ix, S = b.index, {}; ser = lambda x: pd.Series(x, ix); C, H, L = (x.to_numpy() for x in (c, h, l))
    step = b.attrs["step"]; bar = step.total_seconds() / 60
    a = atr(b, 14); e = {n: ema(c, n) for n in (8, 9, 10, 20, 21, 50, 100, 200)}; up2 = c > e[200]
    d = c.diff(); up, dn = c > o, c < o; hh = lambda n: h.shift().rolling(n).max(); ll = lambda n: l.shift().rolling(n).min()
    p, day = on_day(b); day = day.to_numpy(); ny = (ix - step).tz_convert("America/New_York"); q = ny.hour * 60 + ny.minute
    wk = ((ny + pd.Timedelta("7h")).tz_localize(None).to_period("W")).astype(str).to_numpy(); mo = ((ny + pd.Timedelta("7h")).tz_localize(None).to_period("M")).astype(str).to_numpy()
    pw, ow = prev(b, wk); pm, om = prev(b, mo); pd_, od = prev(b, day)
    S |= candles(b)
    for k, x in list(S.items()): S[k + " + اتجاه"] = two((x > 0) & up2, (x < 0) & ~up2)
    # ---------------- كتب وأسماء معروفة
    S["Turtle Soup"] = two((l < ll(20)) & (c > ll(20)) & (l.shift(4).rolling(16).min() <= ll(20)), (h > hh(20)) & (c < hh(20)) & (h.shift(4).rolling(16).max() >= hh(20)))
    pdi = 100 * rma((h.diff()).where((h.diff() > -l.diff()) & (h.diff() > 0), 0), 14) / a; mdi = 100 * rma((-l.diff()).where((-l.diff() > h.diff()) & (l.diff() < 0), 0), 14) / a
    adx = rma(100 * (pdi - mdi).abs() / (pdi + mdi), 14)
    S["Holy Grail (Raschke)"] = two((adx > 30) & (pdi > mdi) & (l.shift() <= e[20].shift()) & (c > h.shift()), (adx > 30) & (pdi < mdi) & (h.shift() >= e[20].shift()) & (c < l.shift()))
    k7 = sma(stoch(c, h, l, 7), 4); d10 = sma(k7, 10)
    S["Anti (Raschke)"] = two((d10.diff() > 0) & (k7.diff() > 0) & (k7.shift().diff() < 0), (d10.diff() < 0) & (k7.diff() < 0) & (k7.shift().diff() > 0))
    m3 = sma(c, 3) - sma(c, 10); s16 = sma(m3, 16)
    S["3/10 Oscillator"] = two((s16 > 0) & (cross(m3, m3 * 0) > 0), (s16 < 0) & (cross(m3, m3 * 0) < 0))
    R1 = pd_.h - pd_.l
    S["80-20 (Raschke)"] = once(two((pd_.o > pd_.l + .8 * R1) & (pd_.c < pd_.l + .2 * R1) & (l < pd_.l) & (c > pd_.l), (pd_.o < pd_.l + .2 * R1) & (pd_.c > pd_.l + .8 * R1) & (h > pd_.h) & (c < pd_.h)), day)
    for k in (.4, .7): S[f"كسر التقلب Larry Williams {k}"] = once(two(c > od + k * R1, c < od - k * R1), day)
    wr = stoch(c, h, l, 14)
    S["Williams %R رجوع"] = two((wr > 20) & (wr.shift() <= 20) & up2, (wr < 80) & (wr.shift() >= 80) & ~up2)
    S["Double 7 (Connors)"] = two((c <= c.rolling(7).min()) & up2, (c >= c.rolling(7).max()) & ~up2)
    r2 = rsi(c, 2); cr = r2 + r2.shift()
    S["RSI تراكمي (Connors)"] = two((cr < 35) & (cr.shift() >= 35) & up2, (cr > 165) & (cr.shift() <= 165) & ~up2)
    stk = np.sign(d).groupby((np.sign(d) != np.sign(d).shift()).cumsum()).cumsum(); crsi = (rsi(c, 3) + rsi(stk, 2) + c.pct_change().rolling(100).rank(pct=True) * 100) / 3
    S["ConnorsRSI 15/85"] = two((crsi < 15) & (crsi.shift() >= 15) & up2, (crsi > 85) & (crsi.shift() <= 85) & ~up2)
    ibs = (c - l) / (h - l).replace(0, N)
    S["IBS"] = two((ibs < .15) & (c < c.shift()) & up2, (ibs > .85) & (c > c.shift()) & ~up2)
    S["أربع شموع عكسية"] = two((stk <= -4) & (stk.shift() > -4) & up2, (stk >= 4) & (stk.shift() < 4) & ~up2)
    big, on = htf(b, {15: "1h", 60: "4h"}.get(int(bar), "1D")); mb = ema(big.close, 12) - ema(big.close, 26); hs = on((mb - ema(mb, 9)).diff())
    fi2 = ema(d * v, 2)
    S["Triple Screen (Elder)"] = two((hs > 0) & (fi2.shift() < 0) & (c > h.shift()), (hs < 0) & (fi2.shift() > 0) & (c < l.shift()))
    S["Elder Ray"] = two((e[13] if 13 in e else ema(c, 13)).diff().gt(0) & ((l - ema(c, 13)).shift() < 0) & ((l - ema(c, 13)).diff() > 0) & ((l - ema(c, 13)).shift().diff() < 0), ema(c, 13).diff().lt(0) & ((h - ema(c, 13)).shift() > 0) & ((h - ema(c, 13)).diff() < 0) & ((h - ema(c, 13)).shift().diff() > 0))
    rg = h - l; ir = (h - c > .45 * rg) & up2 & (e[20] > e[50]); id_ = (c - l > .45 * rg) & ~up2 & (e[20] < e[50])
    S["Hoffman Inventory"] = two(ir.shift(fill_value=False) & (c > h.shift()), id_.shift(fill_value=False) & (c < l.shift()))
    gs = sum(ema(c, n) for n in (3, 5, 8, 10, 12, 15)) / 6; gl = sum(ema(c, n) for n in (30, 35, 40, 45, 50, 60)) / 6
    S["Guppy GMMA"] = cross(gs, gl); S["Guppy ارتداد"] = two((gs > gl) & (l <= gl) & (c > gs), (gs < gl) & (h >= gl) & (c < gs))
    bx = h.shift(3).where((h.shift(3) >= h.shift(4).rolling(10).max()) & (h.shift(3) > h.rolling(3).max())).ffill(); bn = l.shift(3).where((l.shift(3) <= l.shift(4).rolling(10).min()) & (l.shift(3) < l.rolling(3).min())).ffill()
    S["Darvas Box"] = two((c > bx) & (c.shift() <= bx.shift()), (c < bn) & (c.shift() >= bn.shift()))
    S["EMA9 ارتداد"] = two((e[9] > e[21]) & (e[21] > e[50]) & (l <= e[9]) & (c > e[9]) & up, (e[9] < e[21]) & (e[21] < e[50]) & (h >= e[9]) & (c < e[9]) & dn)
    S["EMA20 ارتداد"] = two((e[20] > e[50]) & (e[50] > e[200]) & (l <= e[20]) & (c > e[20]) & up, (e[20] < e[50]) & (e[50] < e[200]) & (h >= e[20]) & (c < e[20]) & dn)
    S["EMA50 ارتداد"] = two((e[50] > e[200]) & (l <= e[50]) & (c > e[50]) & up, (e[50] < e[200]) & (h >= e[50]) & (c < e[50]) & dn)
    kj = (h.rolling(26).max() + l.rolling(26).min()) / 2
    S["Ichimoku ارتداد كيجن"] = two((kj.diff(5) > 0) & (l <= kj) & (c > kj) & up2, (kj.diff(5) < 0) & (h >= kj) & (c < kj) & ~up2)
    sd = c.rolling(20).std(); bw = sd / sma(c, 20); sq = bw <= bw.rolling(120).min() * 1.1; was = sq.rolling(6).max().shift().fillna(0) > 0
    S["Bollinger انضغاط 120"] = two(was & (c > sma(c, 20) + 2 * sd), was & (c < sma(c, 20) - 2 * sd))
    S["NR4 + كسر"] = two(((rg.shift() <= rg.shift().rolling(4).min()) & (h.shift() < h.shift(2)) & (l.shift() > l.shift(2))) & (c > h.shift()), ((rg.shift() <= rg.shift().rolling(4).min()) & (h.shift() < h.shift(2)) & (l.shift() > l.shift(2))) & (c < l.shift()))
    # ---------------- جلسات و ICT
    fv = ser(_fvg(o.to_numpy(), H, L, C, a.to_numpy(), .15, 12))
    for nm, x0, x1 in (("لندن 3-4", 180, 240), ("نيويورك 10-11", 600, 660), ("مساء 2-3", 840, 900)): S[f"ICT Silver Bullet {nm}"] = fv.where((q >= x0) & (q < x1), 0)
    ins, dl, ql = session(b, "Europe/London", 0, 0, 7, 0); g = b[ins].groupby(np.asarray(dl)[ins]); ah, al_ = (ser(x.reindex(dl).to_numpy()) for x in (g.high.max(), g.low.min()))
    lk = (ql >= 420) & (ql < 660)
    S["Judas: سحب آسيا بلندن"] = once(two(lk & (l < al_) & (c > al_), lk & (h > ah) & (c < ah)), dl)
    nk = (q >= 480) & (q < 660); lo_ = (q >= 180) & (q < 480); g = b[lo_].groupby(day[lo_]); lh, llw = (ser(x.reindex(day).to_numpy()) for x in (g.high.max(), g.low.min()))
    S["سحب مدى لندن بنيويورك"] = once(two(nk & (l < llw) & (c > llw), nk & (h > lh) & (c < lh)), day)
    S["كسر مدى لندن بنيويورك"] = once(two(nk & (c > lh), nk & (c < llw)), day)
    at = lambda mn: (q <= mn) & (q + bar > mn)  # الشمعة اللي بيها هالدقيقة
    td = c / od - 1; sg = a / c
    S["زخم اليوم 10 ص نيويورك"] = two(at(600 - bar) & (td > sg), at(600 - bar) & (td < -sg)); S["عكس اليوم 10 ص نيويورك"] = -S["زخم اليوم 10 ص نيويورك"]
    S["زخم اليوم 2 م نيويورك"] = two(at(840 - bar) & (td > sg), at(840 - bar) & (td < -sg))
    S["عكس إغلاق لندن 11 ص"] = two(at(660 - bar) & (td < -2 * sg) & (c < e[20]), at(660 - bar) & (td > 2 * sg) & (c > e[20]))
    # ---------------- مستويات
    S["كسر قمة/قاع الأسبوع السابق"] = once(two(c > pw.h, c < pw.l), wk); S["رفض قمة/قاع الأسبوع السابق"] = once(two((l < pw.l) & (c > pw.l), (h > pw.h) & (c < pw.h)), wk)
    S["كسر قمة/قاع الشهر السابق"] = once(two(c > pm.h, c < pm.l), mo); S["رفض قمة/قاع الشهر السابق"] = once(two((l < pm.l) & (c > pm.l), (h > pm.h) & (c < pm.h)), mo)
    S["كسر فتح الأسبوع"] = cross(c, ow).where(pd.Series(wk).eq(pd.Series(wk).shift()).to_numpy(), 0); S["كسر فتح الشهر"] = cross(c, om).where(pd.Series(mo).eq(pd.Series(mo).shift()).to_numpy(), 0)
    g = b.groupby(day); dh, dl_ = g.high.max(), g.low.min(); iday = ser(((dh < dh.shift()) & (dl_ > dl_.shift())).shift(fill_value=False).reindex(day).to_numpy())
    S["Inside Day كسر"] = once(two(iday & (c > pd_.h), iday & (c < pd_.l)), day)
    rn = (c / 50).round() * 50
    S["رقم مدور 50 كسر"] = two((c > rn + .1 * a) & (c.shift() < rn), (c < rn - .1 * a) & (c.shift() > rn)); S["رقم مدور 50 ارتداد"] = two((l <= rn) & (c > rn + .3 * a) & (o > rn), (h >= rn) & (c < rn - .3 * a) & (o < rn))
    cam = R1 * 1.1; S["Camarilla R3/S3 ارتداد"] = once(two((l < pd_.c - cam / 4) & (c > pd_.c - cam / 4) & up, (h > pd_.c + cam / 4) & (c < pd_.c + cam / 4) & dn), day); S["Camarilla R4/S4 كسر"] = once(two(c > pd_.c + cam / 2, c < pd_.c - cam / 2), day)
    pv = (pd_.h + pd_.l + pd_.c) / 3; bc = (pd_.h + pd_.l) / 2; tc, bc = np.maximum(2 * pv - bc, bc), np.minimum(2 * pv - bc, bc)
    S["CPR ضيق كسر"] = once(two(((tc - bc) < .1 * R1) & (c > pd_.h), ((tc - bc) < .1 * R1) & (c < pd_.l)), day)
    poc, vah, val = map(ser, _profile(H, L, C, v.to_numpy().astype(float), pd.factorize(day)[0], 40))
    S["بروفايل: رجوع لمنطقة القيمة 80%"] = once(two((od < val) & (c > val), (od > vah) & (c < vah)), day); S["بروفايل: كسر منطقة القيمة"] = once(two((od < vah) & (od > val) & (c > vah), (od < vah) & (od > val) & (c < val)), day)
    S["بروفايل: ارتداد POC"] = two((l <= poc) & (c > poc) & up & (o > poc), (h >= poc) & (c < poc) & dn & (o < poc))
    tp = (h + l + c) / 3; vw = (tp * v).groupby(wk).cumsum() / v.groupby(wk).cumsum()
    S["VWAP أسبوعي تقاطع"] = cross(c, vw); S["VWAP أسبوعي ارتداد"] = two((l <= vw) & (c > vw) & up & (vw.diff(4) > 0), (h >= vw) & (c < vw) & dn & (vw.diff(4) < 0))
    # ---------------- وايكوف وحجم
    w40 = hh(40) - ll(40); tight = w40 < 7 * a
    S["وايكوف Spring"] = two(tight & (l < ll(40)) & (c > ll(40)) & up, tight & (h > hh(40)) & (c < hh(40)) & dn)
    vs = v / sma(v, 50)
    S["VSA توقف نزول/صعود"] = two((vs > 2) & (c < c.shift(5) - 2 * a) & (c - l > .6 * rg), (vs > 2) & (c > c.shift(5) + 2 * a) & (h - c > .6 * rg))
    S["VSA لا عرض / لا طلب"] = two(up2 & dn & (rg < .7 * a) & (vs < .6) & (e[20] > e[50]), ~up2 & up & (rg < .7 * a) & (vs < .6) & (e[20] < e[50]))
    S["ذروة حجم وانعكاس"] = two((vs.shift() > 3) & dn.shift(fill_value=False) & (c > h.shift()), (vs.shift() > 3) & up.shift(fill_value=False) & (c < l.shift()))
    S["كسر Donchian 20 بحجم"] = two((c > hh(20)) & (vs > 1.5) & (c.shift() <= hh(20).shift()), (c < ll(20)) & (vs > 1.5) & (c.shift() >= ll(20).shift()))
    fo = ema(d * v, 13); S["Force Index 13"] = cross(fo, fo * 0)
    sv = (np.sign((tp).diff()) * v); kv = ema(sv, 34) - ema(sv, 55); S["Klinger"] = cross(kv, ema(kv, 13))
    # ---------------- ديمارك، رنكو، إيلرز
    t9, t13 = _td(C, H, L); S["TD Sequential 9"], S["TD Sequential 13"] = ser(t9), ser(t13); S["TD 9 + اتجاه"] = two((t9 > 0) & up2, (t9 < 0) & ~up2)
    for k, r in ((1., 2), (2., 2), (3., 2)): S[f"Renko {k:g} ATR"] = ser(_renko(C, a.to_numpy(), k, r))
    def ss(x, n):
        w = 1.414 * np.pi / n; a1 = np.exp(-w); b1 = 2 * a1 * np.cos(w); return ser(_filt(x.to_numpy().copy(), 1 - b1 + a1 * a1, b1, -a1 * a1))
    S["Ehlers SuperSmoother 20/60"] = cross(ss(c, 20), ss(c, 60)); S["Ehlers SuperSmoother ميل 40"] = flip(ss(c, 40).diff())
    dec = ss(c, 30) - ss(c, 80); S["Ehlers Decycler"] = cross(dec, dec * 0)
    m_, f_ = _mama(((h + l) / 2).to_numpy(), .5, .05); S["Ehlers MAMA/FAMA"] = cross(ser(m_), ser(f_))
    bp = ss(c.diff(2).fillna(0), 15); rm = (bp ** 2).rolling(48).mean() ** .5; S["Ehlers Bandpass"] = two((cross(bp, bp.shift()) > 0) & (bp < -rm), (cross(bp, bp.shift()) < 0) & (bp > rm))
    y, w_ = _kalman(C / C[0] * 100, .01, 5.); S["Kalman ميل"] = flip(ser(w_)); S["Kalman تقاطع"] = cross(c, ser(y * C[0] / 100))
    # ---------------- متوسطات ومذبذبات أخرى
    cm = (d.clip(lower=0).rolling(9).sum() - (-d.clip(upper=0)).rolling(9).sum()) / d.abs().rolling(9).sum(); S["CMO 9"] = cross(cm, cm * 0)
    vid = ser(_recur(C, (cm.abs() * 2 / 22).to_numpy())); S["VIDYA 21"] = flip(vid.diff().where(vid.diff().abs() > .02 * a, 0))
    mg = c / e[20]; S["McGinley 20"] = cross(c, ser(_recur(C, (1 / (12 * mg ** 4)).fillna(.08).to_numpy())))
    hr = lambda n: (h.rolling(n).max() - l.rolling(n).min()) / n; fr = (np.log(hr(8) + hr(8).shift(8)) - np.log(hr(16))) / np.log(2); S["FRAMA 16"] = cross(c, ser(_recur(C, np.exp(-4.6 * (fr - 1)).clip(.01, 1).fillna(.1).to_numpy())))
    al = np.exp(-((np.arange(21) - .85 * 20) ** 2) / (2 * (21 / 6) ** 2)); al /= al.sum(); S["ALMA 21"] = flip(ser(np.r_[np.full(20, N), np.convolve(C, al[::-1], "valid")]).diff())
    S["DEMA 20/50"] = cross(2 * e[20] - ema(e[20].bfill(), 20), 2 * e[50] - ema(e[50].bfill(), 50)); x1, x2 = ema(c, 30), ema(ema(c, 30).bfill(), 30); S["TEMA 30"] = flip((3 * x1 - 3 * x2 + ema(x2.bfill(), 30)).diff())
    S["LSMA 25"] = cross(c, 3 * wma(c, 25) - 2 * sma(c, 25)); S["Chande Kroll Stop"] = flip(two(c > (hh(10) - 1.0 * atr(b, 10)).rolling(9).max(), c < (ll(10) + 1.0 * atr(b, 10)).rolling(9).min()))
    s10 = ser(_supertrend(H, L, C, atr(b, 10).to_numpy(), 1.)); s11 = ser(_supertrend(H, L, C, atr(b, 11).to_numpy(), 2.)); s12 = ser(_supertrend(H, L, C, atr(b, 12).to_numpy(), 3.)); S["Supertrend ثلاثي"] = flip(two((s10 > 0) & (s11 > 0) & (s12 > 0), (s10 < 0) & (s11 < 0) & (s12 < 0)))
    ci = 100 * np.log10(tr(b).rolling(14).sum() / (h.rolling(14).max() - l.rolling(14).min())) / np.log10(14); S["Choppiness + Donchian 20"] = two((ci.shift() > 55) & (c > hh(20)), (ci.shift() > 55) & (c < ll(20)))
    mi = (ema(rg, 9) / ema(ema(rg, 9).bfill(), 9)).rolling(25).sum(); S["Mass Index انعكاس"] = two((mi < 26.5) & (mi.shift() >= 26.5) & (e[9].diff() < 0), (mi < 26.5) & (mi.shift() >= 26.5) & (e[9].diff() > 0))
    bpv = c - np.minimum(l, c.shift()); trv = tr(b); uo = 100 * (4 * bpv.rolling(7).sum() / trv.rolling(7).sum() + 2 * bpv.rolling(14).sum() / trv.rolling(14).sum() + bpv.rolling(28).sum() / trv.rolling(28).sum()) / 7; S["Ultimate Oscillator"] = two((uo > 30) & (uo.shift() <= 30), (uo < 70) & (uo.shift() >= 70))
    mid = (h.rolling(13).max() + l.rolling(13).min()) / 2; smi = 200 * ema(ema((c - mid).bfill(), 25), 2) / ema(ema((h.rolling(13).max() - l.rolling(13).min()).bfill(), 25), 2); S["SMI"] = two((cross(smi, ema(smi, 5)) > 0) & (smi < -40), (cross(smi, ema(smi, 5)) < 0) & (smi > 40))
    rv = sma(c - o, 10) / sma(rg, 10); S["RVGI"] = cross(rv, sma(rv, 4)); dpo = c - sma(c, 21).shift(11); S["DPO"] = cross(dpo, dpo * 0); roc = c.pct_change(20); S["PMO"] = cross(ema(roc.fillna(0), 35), ema(ema(roc.fillna(0), 35).bfill(), 10))
    # دايفرجنس مخفي وعادي على MACD و RSI
    mac = ema(c, 12) - ema(c, 26); r14 = rsi(c, 14)
    ph, pl, ph2, pl2 = map(ser, _pivots(H, L, 5)); nh, nl = ph.diff().ne(0) & ph.notna() & ph.shift().notna(), pl.diff().ne(0) & pl.notna() & pl.shift().notna()
    for nm, x in (("MACD", mac), ("RSI", r14)):
        xl, xh = x.shift(5).where(nl).ffill(), x.shift(5).where(nh).ffill(); xl2, xh2 = x.shift(5).where(nl).dropna().shift().reindex(ix).ffill(), x.shift(5).where(nh).dropna().shift().reindex(ix).ffill()
        S[f"دايفرجنس {nm}"] = two(nl & (pl < pl2) & (xl > xl2), nh & (ph > ph2) & (xh < xh2)); S[f"دايفرجنس مخفي {nm}"] = two(nl & (pl > pl2) & (xl < xl2) & up2, nh & (ph < ph2) & (xh > xh2) & ~up2)
    S["Williams Fractal كسر"] = two((c > ph) & (c.shift() <= ph.shift()) & (l.rolling(8).max() > ema(c, 34)), (c < pl) & (c.shift() >= pl.shift()) & (h.rolling(8).min() < ema(c, 34)))
    # ---------------- زخم بعيد المدى ومواسم
    day1 = pd.Series(day, ix).ne(pd.Series(day, ix).shift()); D = b.groupby(day).close.last(); Dp = D.shift()
    for n in (20, 60, 120): x = ser(np.sign(Dp - D.shift(n + 1)).reindex(day).to_numpy()); S[f"زخم {n} يوم يومياً"] = x.where(day1, 0).fillna(0).astype(int)
    sl = np.log(D).ewm(span=20).mean().diff(); z = sl / sl.rolling(250, min_periods=120).std(); pb = ser(z.shift().reindex(day).to_numpy()); S["ميل EMA اليومي (arXiv)"] = two(day1 & (pb > .5), day1 & (pb < -.5))
    dd = pd.DatetimeIndex(day); wd = dd.dayofweek; dom = dd.day
    for i, nm in enumerate(("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة")): S[f"يوم {nm} (شراء)"] = (day1 & (wd == i)).astype(int)
    tom = pd.Series(D.index, D.index).pipe(lambda s: pd.Series(np.r_[np.diff(pd.DatetimeIndex(s).month) != 0, False], D.index)); S["نهاية الشهر (شراء)"] = (day1 & ser(tom.reindex(day).to_numpy()).astype(bool)).astype(int)
    for i, nm in ((1, "كانون الثاني"), (8, "آب"), (12, "كانون الأول")): S[f"شهر {nm} (شراء)"] = (day1 & (dd.month == i)).astype(int)
    for hr_ in (2, 8, 10, 12, 14, 16, 20): S[f"ساعة {hr_} نيويورك (شراء)"] = ser((at(hr_ * 60 - bar)).astype(int))
    return {k: x.fillna(0).astype(int) if isinstance(x, pd.Series) else pd.Series(x, ix) for k, x in S.items()}
