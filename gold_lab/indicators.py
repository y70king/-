"""مؤشرات TradingView المشهورة، مكتوبة من معادلاتها المعروفة. كل دالة ترجع +1 شراء / -1 بيع / 0 عند إغلاق كل شمعة.
كلها بدون إعادة رسم: القمم والقيعان تنحسب بعد تأكيدها، والمستويات اليومية من اليوم اللي سكّر."""
import numpy as np
import pandas as pd
from numba import njit

N = np.nan


# ---------------- أدوات
def ema(x, n):
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def rma(x, n):
    return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def sma(x, n):
    return x.rolling(n).mean()


def wma(x, n):
    w = np.arange(1, n + 1, dtype=float)
    v = np.convolve(x.to_numpy(), w[::-1] / w.sum(), "full")[:len(x)]
    v[:n - 1] = N
    return pd.Series(v, x.index)


def hma(x, n):
    y = 2 * wma(x, n // 2) - wma(x, n)
    return wma(y.fillna(x), max(2, int(n ** .5)))


def tr(b):
    p = b.close.shift()
    return pd.concat([b.high - b.low, (b.high - p).abs(), (b.low - p).abs()], axis=1).max(axis=1)


def atr(b, n=14):
    return rma(tr(b), n)


def rsi(x, n=14):
    d = x.diff()
    return 100 - 100 / (1 + rma(d.clip(lower=0), n) / rma(-d.clip(upper=0), n))


def stoch(c, h, l, n):
    lo = l.rolling(n).min()
    return 100 * (c - lo) / (h.rolling(n).max() - lo).replace(0, N)


def cross(a, b):
    """+1 لما a يعبر b لفوق، -1 لجوّه."""
    s = np.sign(a - b)
    p = s.shift()
    return ((s > 0) & (p <= 0)).astype(int) - ((s < 0) & (p >= 0)).astype(int)


def flip(state):
    """+1 / -1 لما الحالة تنقلب."""
    s = pd.Series(np.sign(state)).replace(0, N).ffill()
    p = s.shift()
    return ((s > 0) & (p < 0)).astype(int) - ((s < 0) & (p > 0)).astype(int)


def two(up, dn):
    return up.fillna(False).astype(int) - dn.fillna(False).astype(int)


@njit(cache=True)
def _supertrend(h, l, c, a, k):
    n = len(c); d = np.ones(n); up = np.zeros(n); dn = np.zeros(n)
    for i in range(n):
        m = (h[i] + l[i]) / 2
        u, w = m + k * a[i], m - k * a[i]
        if i == 0 or np.isnan(a[i - 1]) or np.isnan(a[i]):
            up[i], dn[i] = u, w
            continue
        up[i] = u if u < up[i - 1] or c[i - 1] > up[i - 1] else up[i - 1]
        dn[i] = w if w > dn[i - 1] or c[i - 1] < dn[i - 1] else dn[i - 1]
        d[i] = (1 if c[i] > up[i - 1] else -1 if c[i] < dn[i - 1] else d[i - 1])
    return d


@njit(cache=True)
def _utbot(c, loss):
    n = len(c); s = np.zeros(n); d = np.zeros(n)
    for i in range(1, n):
        if np.isnan(loss[i]):
            s[i] = c[i]; continue
        p = s[i - 1]
        if c[i] > p and c[i - 1] > p: s[i] = max(p, c[i] - loss[i])
        elif c[i] < p and c[i - 1] < p: s[i] = min(p, c[i] + loss[i])
        elif c[i] > p: s[i] = c[i] - loss[i]
        else: s[i] = c[i] + loss[i]
        d[i] = 1 if c[i] > s[i] else -1
    return d


@njit(cache=True)
def _halftrend(h, l, c, hh, ll, hma_, lma_):
    n = len(c); t = np.zeros(n); nx = 0; tr_ = 0; mxl = l[0]; mnh = h[0]
    for i in range(1, n):
        if np.isnan(hma_[i]):
            continue
        if nx == 1:
            mxl = max(ll[i], mxl)
            if hma_[i] < mxl and c[i] < l[i - 1]:
                tr_, nx, mnh = 1, 0, hh[i]
        else:
            mnh = min(hh[i], mnh)
            if lma_[i] > mnh and c[i] > h[i - 1]:
                tr_, nx, mxl = 0, 1, ll[i]
        t[i] = 1 if tr_ == 0 else -1
    return t


@njit(cache=True)
def _rangefilter(c, r):
    n = len(c); f = c.copy(); d = np.zeros(n)
    for i in range(1, n):
        if np.isnan(r[i]): continue
        p = f[i - 1]
        f[i] = max(p, c[i] - r[i]) if c[i] > p else min(p, c[i] + r[i])
        d[i] = 1 if f[i] > p else -1 if f[i] < p else d[i - 1]
    return d


@njit(cache=True)
def _psar(h, l, st, inc, mx):
    n = len(h); d = np.ones(n); s = l[0]; ep = h[0]; a = st; up = True
    for i in range(1, n):
        s = s + a * (ep - s)
        if up:
            s = min(s, l[i - 1], l[max(0, i - 2)])
            if l[i] < s: up, s, ep, a = False, ep, l[i], st
            elif h[i] > ep: ep, a = h[i], min(mx, a + inc)
        else:
            s = max(s, h[i - 1], h[max(0, i - 2)])
            if h[i] > s: up, s, ep, a = True, ep, h[i], st
            elif l[i] < ep: ep, a = l[i], min(mx, a + inc)
        d[i] = 1 if up else -1
    return d


@njit(cache=True)
def _kama(c, n, f, s):
    m = len(c); k = c.copy()
    for i in range(n, m):
        v = 0.0
        for j in range(i - n + 1, i + 1): v += abs(c[j] - c[j - 1])
        e = abs(c[i] - c[i - n]) / v if v > 0 else 0
        a = (e * (2 / (f + 1) - 2 / (s + 1)) + 2 / (s + 1)) ** 2
        k[i] = k[i - 1] + a * (c[i] - k[i - 1])
    return k


@njit(cache=True)
def _qqe(r, dar):
    n = len(r); t = np.zeros(n); lb = sb = 0.0; tr_ = 1.0
    for i in range(1, n):
        if np.isnan(dar[i]) or np.isnan(r[i]): continue
        nl, ns = r[i] - dar[i], r[i] + dar[i]
        pl, ps = lb, sb
        lb = max(pl, nl) if r[i - 1] > pl and r[i] > pl else nl
        sb = min(ps, ns) if r[i - 1] < ps and r[i] < ps else ns
        if r[i] > ps and ps > 0: tr_ = 1.0
        elif r[i] < pl: tr_ = -1.0
        t[i] = tr_
    return t


@njit(cache=True)
def _laguerre(c, g):
    n = len(c); o = np.zeros(n); a = b = e = f = c[0]
    for i in range(1, n):
        a1, b1, e1, f1 = a, b, e, f
        a = (1 - g) * c[i] + g * a1; b = -g * a + a1 + g * b1; e = -g * b + b1 + g * e1; f = -g * e + e1 + g * f1
        u = max(a - b, 0) + max(b - e, 0) + max(e - f, 0); d = max(b - a, 0) + max(e - b, 0) + max(f - e, 0)
        o[i] = u / (u + d) if u + d > 0 else .5
    return o


@njit(cache=True)
def _nw(c, h, w):
    """Nadaraya-Watson بطرف واحد (بدون إعادة رسم)."""
    n = len(c); o = np.full(n, np.nan); k = np.exp(-(np.arange(w) ** 2) / (2 * h * h)); s = k.sum()
    for i in range(w - 1, n):
        v = 0.0
        for j in range(w): v += k[j] * c[i - j]
        o[i] = v / s
    return o


@njit(cache=True)
def _pivots(h, l, k):
    """آخر قمة وقاع مؤكدين (بعد k شموع)، واللي قبلهم."""
    n = len(h); ph = np.full(n, np.nan); pl = ph.copy(); ph2 = ph.copy(); pl2 = ph.copy()
    for i in range(2 * k, n):
        ph[i], pl[i], ph2[i], pl2[i] = ph[i - 1], pl[i - 1], ph2[i - 1], pl2[i - 1]
        j = i - k
        if h[j] == h[j - k:i + 1].max(): ph2[i], ph[i] = ph[i], h[j]
        if l[j] == l[j - k:i + 1].min(): pl2[i], pl[i] = pl[i], l[j]
    return ph, pl, ph2, pl2


@njit(cache=True)
def _structure(c, ph, pl):
    """BOS / CHoCH: كسر آخر قمة أو قاع بالإغلاق. 1 = كسر ويه الاتجاه، 2 = تغيّر الاتجاه."""
    n = len(c); bos = np.zeros(n); ch = np.zeros(n); d = np.zeros(n); t = 0; uh = ul = np.nan
    for i in range(1, n):
        if ph[i] != uh and c[i] > ph[i] and c[i - 1] <= ph[i]:
            uh = ph[i]
            if t == 1: bos[i] = 1
            else: ch[i] = 1
            t = 1
        elif pl[i] != ul and c[i] < pl[i] and c[i - 1] >= pl[i]:
            ul = pl[i]
            if t == -1: bos[i] = -1
            else: ch[i] = -1
            t = -1
        d[i] = t
    return bos, ch, d


@njit(cache=True)
def _fvg(o, h, l, c, a, mn, life):
    """فجوة القيمة العادلة: أول رجوع للفجوة وإغلاق خارجها ويه اتجاهها."""
    n = len(c); s = np.zeros(n)
    for d in (1, -1):
        top = bot = np.nan; born = -10 ** 9
        for i in range(2, n):
            if i - born <= life and i > born and not np.isnan(top):
                if d == 1 and l[i] <= top:
                    if c[i] > top and c[i] > o[i]: s[i] = 1; top = np.nan
                    elif c[i] < bot: top = np.nan
                elif d == -1 and h[i] >= bot:
                    if c[i] < bot and c[i] < o[i]: s[i] = -1; top = np.nan
                    elif c[i] > top: top = np.nan
            if d == 1 and l[i] - h[i - 2] > mn * a[i]: top, bot, born = l[i], h[i - 2], i
            if d == -1 and l[i - 2] - h[i] > mn * a[i]: top, bot, born = l[i - 2], h[i], i
    return s


@njit(cache=True)
def _orderblock(o, h, l, c, bos, life):
    """أوردر بلوك: آخر شمعة عكسية قبل كسر الهيكل، والدخول بأول رجوع إلها وإغلاق خارجها."""
    n = len(c); s = np.zeros(n)
    for d in (1, -1):
        top = bot = np.nan; born = -10 ** 9
        for i in range(12, n):
            if i > born and i - born <= life and not np.isnan(top):
                if d == 1 and l[i] <= top:
                    if c[i] > top and c[i] > o[i]: s[i] = 1; top = np.nan
                    elif c[i] < bot: top = np.nan
                elif d == -1 and h[i] >= bot:
                    if c[i] < bot and c[i] < o[i]: s[i] = -1; top = np.nan
                    elif c[i] > top: top = np.nan
            if bos[i] == d:
                for j in range(i - 1, i - 12, -1):
                    if (c[j] < o[j]) if d == 1 else (c[j] > o[j]):
                        top, bot, born = h[j], l[j], i
                        break
    return s


@njit(cache=True)
def _knn(F, y, k, look, step):
    """تصنيف لورنتز (مثل jdehorty): أقرب k حالات سابقة بمسافة لورنتز، وصوتها على الاتجاه بعد 4 شموع."""
    n, m = F.shape; o = np.zeros(n); D = np.empty(k); V = np.empty(k)
    for i in range(300, n):
        cnt = 0
        for j in range(max(60, i - look), i - 4, step):
            s = 0.0
            for q in range(m): s += np.log(1 + abs(F[i, q] - F[j, q]))
            if cnt < k:
                D[cnt], V[cnt] = s, y[j]; cnt += 1
            else:
                w = 0
                for q in range(1, k):
                    if D[q] > D[w]: w = q
                if s < D[w]: D[w], V[w] = s, y[j]
        o[i] = V[:cnt].sum()
    return o


def on_day(b, day_hour=0):
    """قمة وقاع وإغلاق اليوم السابق لكل شمعة (اليوم يبدي 5 م نيويورك)."""
    ny = (b.index - pd.Timedelta("1s")).tz_convert("America/New_York") + pd.Timedelta("7h")
    k = pd.Series(ny.date, b.index)
    g = b.groupby(k.to_numpy())
    d = pd.DataFrame({"h": g.high.max(), "l": g.low.min(), "c": g.close.last(), "o": g.open.first()})
    p = d.shift().reindex(k.to_numpy())
    p.index = b.index
    return p, k


def session(b, tz, h0, m0, h1, m1):
    """قناع الشموع اللي فتحت داخل الجلسة بتوقيتها المحلي، وتاريخها."""
    op = (b.index - b.attrs["step"]).tz_convert(tz)
    q = op.hour * 60 + op.minute
    return (q >= h0 * 60 + m0) & (q < h1 * 60 + m1), op.date, q


def range_break(b, tz, r0, r1, end, lo=.0, hi=9.):
    """كسر مدى جلسة: أول إغلاق خارج المدى بين نهايته و end. مرة وحدة باليوم."""
    inside, day, q = session(b, tz, *r0, *r1)
    g = b[inside].groupby(np.asarray(day)[inside])
    H, L = g.high.max().reindex(day).to_numpy(), g.low.min().reindex(day).to_numpy()
    ok = (q >= r1[0] * 60 + r1[1]) & (q < end * 60)
    w = (H - L) / b.close.to_numpy() * 100
    ok &= (w >= lo) & (w <= hi)
    c = b.close.to_numpy()
    s = pd.Series(np.where(ok & (c > H), 1, np.where(ok & (c < L), -1, 0)), b.index)
    return s.where(~(s != 0).groupby(np.asarray(day)).cumsum().gt(1), 0)


# ---------------- كل المؤشرات
def signals(b):
    """قاموس: اسم المؤشر → سلسلة إشارات. b: شموع معنونة بوقت الإغلاق (UTC)، وb.attrs['step'] طول الشمعة."""
    o, h, l, c, v = b.open, b.high, b.low, b.close, b.volume
    ix, S = b.index, {}
    a14, a10 = atr(b, 14), atr(b, 10)
    H, L, C, O = (x.to_numpy() for x in (h, l, c, o))
    ser = lambda x: pd.Series(x, ix)
    hlc, hl2 = (h + l + c) / 3, (h + l) / 2
    e = {n: ema(c, n) for n in (8, 9, 13, 20, 21, 34, 50, 55, 100, 200)}
    up200 = c > e[200]
    rng = (h - l).replace(0, N)
    # --- قلب الاتجاه
    for n, k in ((10, 3.), (10, 2.), (7, 3.), (14, 4.)):
        S[f"Supertrend {n},{k:g}"] = flip(ser(_supertrend(H, L, C, atr(b, n).to_numpy(), k)))
    for k, n in ((1., 10), (2., 10), (3., 10)):
        S[f"UT Bot {k:g},{n}"] = flip(ser(_utbot(C, (k * atr(b, n)).to_numpy())))
    S["HalfTrend 2"] = flip(ser(_halftrend(H, L, C, h.rolling(2).max().to_numpy(), l.rolling(2).min().to_numpy(), sma(h, 2).to_numpy(), sma(l, 2).to_numpy())))
    for k in (3., 2.):
        lo_, sh_ = h.rolling(22).max() - k * atr(b, 22), l.rolling(22).min() + k * atr(b, 22)
        S[f"Chandelier Exit 22,{k:g}"] = flip(two(c > sh_.shift(), c < lo_.shift()))
    S["SSL Channel 10"] = flip(two(c > sma(h, 10), c < sma(l, 10)))
    bl = hma(c, 60)
    kb = .2 * ema(tr(b), 60)
    S["SSL Hybrid 60"] = flip(two(c > bl + kb, c < bl - kb))
    for n, k in ((100, 3.), (50, 2.)):
        S[f"Range Filter {n},{k:g}"] = flip(ser(_rangefilter(C, (ema(ema(c.diff().abs(), n), 2 * n - 1) * k).to_numpy())))
    r14 = rsi(c, 14)
    rm = ema(rsi(c, 6), 5)
    dar = ema(ema(rm.diff().abs(), 11), 11) * 3
    S["QQE Mod"] = flip(ser(_qqe(rm.to_numpy(), dar.to_numpy())))
    S["Parabolic SAR"] = flip(ser(_psar(H, L, .02, .02, .2)))
    S["Trend Magic 20"] = flip((c - sma(c, 20)) / c.rolling(20).std())
    ha = (o + h + l + c) / 4
    s1, s2 = ema(ha, 10), ema(ha, 10).shift(3)
    S["Heikin Ashi منعّم"] = cross(s1, s2)
    # --- متوسطات
    for p, q in ((9, 21), (20, 50), (50, 200), (8, 34), (13, 55)):
        S[f"EMA {p}/{q}"] = cross(e[p], e[q])
    for n in (21, 55):
        S[f"Hull {n}"] = flip(hma(c, n).diff())
    x = c
    for _ in range(3):
        x = 1.7 * ema(x, 8) - .7 * ema(ema(x, 8), 8)
    S["Tillson T3 8"] = flip(x.diff())
    z = ema(c + (c - c.shift(17)), 34)
    S["Zero Lag EMA 34"] = cross(c, z)
    S["KAMA 10"] = cross(c, ser(_kama(C, 10, 2, 30)))
    S["VWMA/SMA 20"] = cross((c * v).rolling(20).sum() / v.rolling(20).sum(), sma(c, 20))
    jaw, teeth, lips = rma(hl2, 13).shift(8), rma(hl2, 8).shift(5), rma(hl2, 5).shift(3)
    S["Alligator"] = flip(two((lips > teeth) & (teeth > jaw), (lips < teeth) & (teeth < jaw)))
    ks, tk = (h.rolling(26).max() + l.rolling(26).min()) / 2, (h.rolling(9).max() + l.rolling(9).min()) / 2
    sa, sb = ((ks + tk) / 2).shift(26), ((h.rolling(52).max() + l.rolling(52).min()) / 2).shift(26)
    ct, cb = pd.concat([sa, sb], axis=1).max(axis=1), pd.concat([sa, sb], axis=1).min(axis=1)
    k_ = cross(tk, ks)
    S["Ichimoku TK + سحابة"] = two((k_ > 0) & (c > ct), (k_ < 0) & (c < cb))
    S["Ichimoku كسر السحابة"] = two((c > ct) & (c.shift() <= ct.shift()), (c < cb) & (c.shift() >= cb.shift()))
    # --- زخم
    m = e_ = ema(c, 12) - ema(c, 26)
    S["MACD تقاطع"] = cross(m, ema(m, 9))
    S["MACD صفر"] = cross(m, m * 0)
    S["MACD + EMA200"] = two((cross(m, ema(m, 9)) > 0) & (m < 0) & up200, (cross(m, ema(m, 9)) < 0) & (m > 0) & ~up200)
    um, dm = h.diff(), -l.diff()
    pdi = 100 * rma(((um > dm) & (um > 0)) * um, 14) / a14
    mdi = 100 * rma(((dm > um) & (dm > 0)) * dm, 14) / a14
    adx = rma(100 * (pdi - mdi).abs() / (pdi + mdi), 14)
    k_ = cross(pdi, mdi)
    S["DMI + ADX20"] = k_.where(adx > 20, 0)
    S["ADX يصعد فوق 25"] = two((adx > 25) & (adx.shift() <= 25) & (pdi > mdi), (adx > 25) & (adx.shift() <= 25) & (pdi < mdi))
    n = 25
    au, ad = h.rolling(n + 1).apply(np.argmax, raw=True), l.rolling(n + 1).apply(np.argmin, raw=True)
    S["Aroon 25"] = cross(au, ad)
    vp, vm = (h - l.shift()).abs().rolling(14).sum(), (l - h.shift()).abs().rolling(14).sum()
    S["Vortex 14"] = cross(vp, vm)
    ap, es = hlc, ema(hlc, 10)
    w1 = ema((ap - es) / (.015 * ema((ap - es).abs(), 10)), 21)
    w2 = sma(w1, 4)
    k_ = cross(w1, w2)
    S["WaveTrend LazyBear 53"] = two((k_ > 0) & (w2 < -53), (k_ < 0) & (w2 > 53))
    S["WaveTrend كل تقاطع"] = k_
    S["Cipher B ويه الاتجاه"] = two((k_ > 0) & (w2 < -30) & up200, (k_ < 0) & (w2 > 30) & ~up200)
    sd = c.rolling(20).std(ddof=0)
    mid = sma(c, 20)
    kr = sma(tr(b), 20)
    on = (mid - 2 * sd > mid - 1.5 * kr)
    val = c - ((h.rolling(20).max() + l.rolling(20).min()) / 2 + mid) / 2
    t = np.arange(20) - 9.5
    val = ser(np.convolve(val.fillna(0), t[::-1] / (t ** 2).sum(), "full")[:len(c)])
    rel = on.shift(fill_value=False) & ~on
    S["Squeeze Momentum LazyBear"] = two(rel & (val > 0), rel & (val < 0))
    S["Squeeze زخم صفر"] = flip(val)
    S["RSI 30/70"] = two((r14 > 30) & (r14.shift() <= 30), (r14 < 70) & (r14.shift() >= 70))
    S["RSI 50"] = cross(r14, r14 * 0 + 50)
    r2 = rsi(c, 2)
    S["Connors RSI2 + EMA200"] = two((r2 < 10) & (r2.shift() >= 10) & up200, (r2 > 90) & (r2.shift() <= 90) & ~up200)
    S["RSI ارتداد 40/60 + اتجاه"] = two((r14 > 40) & (r14.shift() <= 40) & up200, (r14 < 60) & (r14.shift() >= 60) & ~up200)
    k1 = sma(stoch(c, h, l, 14), 3)
    d1 = sma(k1, 3)
    k_ = cross(k1, d1)
    S["Stochastic 20/80"] = two((k_ > 0) & (d1 < 20), (k_ < 0) & (d1 > 80))
    S["Stochastic + EMA200"] = two((k_ > 0) & (d1 < 25) & up200, (k_ < 0) & (d1 > 75) & ~up200)
    sr = sma(stoch(r14, r14, r14, 14), 3)
    k_ = cross(sr, sma(sr, 3))
    S["Stoch RSI + EMA200"] = two((k_ > 0) & (sr < 25) & up200, (k_ < 0) & (sr > 75) & ~up200)
    cci = (hlc - sma(hlc, 20)) / (.015 * (hlc - sma(hlc, 20)).abs().rolling(20).mean())
    S["CCI كسر 100"] = two((cci > 100) & (cci.shift() <= 100), (cci < -100) & (cci.shift() >= -100))
    S["CCI رجوع 100"] = two((cci > -100) & (cci.shift() <= -100), (cci < 100) & (cci.shift() >= 100))
    y = (2 * (stoch(hl2, hl2, hl2, 10) / 100 - .5)).clip(-.99, .99).ewm(alpha=.33, adjust=False).mean().clip(-.999, .999)
    fi = (.5 * np.log((1 + y) / (1 - y))).ewm(alpha=.5, adjust=False).mean()
    S["Fisher Transform"] = two((cross(fi, fi.shift()) > 0) & (fi < -1), (cross(fi, fi.shift()) < 0) & (fi > 1))
    mf = hlc * v
    up_ = hlc.diff() > 0
    mfi = 100 - 100 / (1 + (mf * up_).rolling(14).sum() / (mf * ~up_).rolling(14).sum())
    S["MFI 20/80"] = two((mfi > 20) & (mfi.shift() <= 20), (mfi < 80) & (mfi.shift() >= 80))
    m = ema(c, 23) - ema(c, 50)
    f1 = ema(stoch(m, m, m, 10), 3)
    stc = ema(stoch(f1, f1, f1, 10), 3)
    S["Schaff Trend Cycle"] = two((stc > 25) & (stc.shift() <= 25), (stc < 75) & (stc.shift() >= 75))
    ao = sma(hl2, 5) - sma(hl2, 34)
    S["Awesome Oscillator"] = cross(ao, ao * 0)
    tsi = ema(ema(c.diff(), 25), 13) / ema(ema(c.diff().abs(), 25), 13)
    S["TSI"] = cross(tsi, ema(tsi, 13))
    tx = ema(ema(ema(np.log(c), 15), 15), 15).diff()
    S["TRIX 15"] = cross(tx, tx * 0)
    kst = sum(w * sma(c.pct_change(p), q) for w, p, q in ((1, 10, 10), (2, 15, 10), (3, 20, 10), (4, 30, 15)))
    S["KST"] = cross(kst, sma(kst, 9))
    S["Coppock"] = cross(wma((c.pct_change(14) + c.pct_change(11)).fillna(0), 10), c * 0)
    lg = ser(_laguerre(C, .7))
    S["Laguerre RSI"] = two((lg > .2) & (lg.shift() <= .2), (lg < .8) & (lg.shift() >= .8))
    im = ema(c, 13).diff()
    mh = (e_ - ema(e_, 9)).diff()
    S["Elder Impulse"] = flip(two((im > 0) & (mh > 0), (im < 0) & (mh < 0)))
    # --- قنوات وكسر
    for n in (20, 55, 100):
        S[f"Donchian كسر {n}"] = two((c > h.shift().rolling(n).max()) & (c.shift() <= h.shift(2).rolling(n).max()), (c < l.shift().rolling(n).min()) & (c.shift() >= l.shift(2).rolling(n).min()))
    S["Bollinger كسر"] = two((c > mid + 2 * sd) & (c.shift() <= (mid + 2 * sd).shift()), (c < mid - 2 * sd) & (c.shift() >= (mid - 2 * sd).shift()))
    S["Bollinger ارتداد"] = two((c > mid - 2 * sd) & (c.shift() <= (mid - 2 * sd).shift()), (c < mid + 2 * sd) & (c.shift() >= (mid + 2 * sd).shift()))
    ku, kd = e[20] + 2 * a10, e[20] - 2 * a10
    S["Keltner كسر"] = two((c > ku) & (c.shift() <= ku.shift()), (c < kd) & (c.shift() >= kd.shift()))
    nw = ser(_nw(C, 8., 60))
    dv = (c - nw).abs().rolling(200).mean() * 3
    S["Nadaraya-Watson ارتداد"] = two((c > nw - dv) & (c.shift() <= (nw - dv).shift()), (c < nw + dv) & (c.shift() >= (nw + dv).shift()))
    S["Nadaraya-Watson اتجاه"] = flip(ser(_nw(C, 8., 60)).diff())
    t = np.arange(100) - 49.5
    sl = ser(np.convolve(C, t[::-1] / (t ** 2).sum(), "full")[:len(c)])
    lr = sma(c, 100) + sl * 49.5
    dv = 2 * (c - lr).rolling(100).std()
    S["Linear Regression ارتداد"] = two((c > lr - dv) & (c.shift() <= (lr - dv).shift()) & (sl > 0), (c < lr + dv) & (c.shift() >= (lr + dv).shift()) & (sl < 0))
    g4 = c
    for _ in range(4):
        g4 = g4.ewm(span=36, adjust=False).mean()
    S["Gaussian Channel"] = cross(c, g4 + 1.4 * ema(tr(b), 36)).clip(lower=0) + cross(c, g4 - 1.4 * ema(tr(b), 36)).clip(upper=0)
    S["ROC زخم 48"] = two((c.pct_change(48) > .01) & (c.pct_change(48).shift() <= .01), (c.pct_change(48) < -.01) & (c.pct_change(48).shift() >= -.01))
    # --- SMC / ICT
    ph, pl, ph2, pl2 = (ser(x) for x in _pivots(H, L, 5))
    bos, ch, st = _structure(C, ph.to_numpy(), pl.to_numpy())
    S["SMC كسر هيكل BOS"], S["SMC تغيّر CHoCH"] = ser(bos), ser(ch)
    fv = ser(_fvg(O, H, L, C, a14.to_numpy(), .3, 40))
    S["FVG رجوع للفجوة"] = fv
    S["FVG ويه الهيكل"] = fv.where(fv == st, 0)
    ob = ser(_orderblock(O, H, L, C, bos + ch, 60))
    S["Order Block"] = ob
    S["Order Block ويه الاتجاه"] = two((ob > 0) & up200, (ob < 0) & ~up200)
    sw = two((l < pl) & (c > pl) & (c > o), (h > ph) & (c < ph) & (c < o))
    S["سحب سيولة قمة/قاع"] = sw
    S["سحب سيولة ويه الاتجاه"] = two((sw > 0) & up200, (sw < 0) & ~up200)
    dl, dh = (l < pl) & (r14 > r14.rolling(30).min() + 5) & (c > o), (h > ph) & (r14 < r14.rolling(30).max() - 5) & (c < o)
    S["RSI دايفرجنس"] = two(dl, dh)
    # --- مستويات اليوم والجلسات
    P, day = on_day(b)
    S["كسر قمة/قاع أمس"] = two((c > P.h) & (c.shift() <= P.h), (c < P.l) & (c.shift() >= P.l))
    S["رفض قمة/قاع أمس"] = two((l < P.l) & (c > P.l) & (c > o), (h > P.h) & (c < P.h) & (c < o))
    pp = (P.h + P.l + P.c) / 3
    S["Pivot تقاطع"] = cross(c, pp).where(day.eq(day.shift()), 0)
    s1_, r1_ = 2 * pp - P.h, 2 * pp - P.l
    S["Pivot ارتداد S1/R1"] = two((l < s1_) & (c > s1_) & (c > o), (h > r1_) & (c < r1_) & (c < o))
    dk = day.to_numpy()
    vw = (hlc * v).groupby(dk).cumsum() / v.groupby(dk).cumsum().replace(0, N)
    S["VWAP يومي تقاطع"] = cross(c, vw)
    S["VWAP ارتداد + اتجاه"] = two((l <= vw) & (c > vw) & (c > o) & up200, (h >= vw) & (c < vw) & (c < o) & ~up200)
    vs = ((hlc - vw) ** 2 * v).groupby(dk).cumsum().div(v.groupby(dk).cumsum().replace(0, N)) ** .5
    S["VWAP باند 2 ارتداد"] = two((c > vw - 2 * vs) & (c.shift() <= (vw - 2 * vs).shift()), (c < vw + 2 * vs) & (c.shift() >= (vw + 2 * vs).shift()))
    if b.attrs["step"] <= pd.Timedelta("1h"):
        S["كسر مدى آسيا بلندن"] = range_break(b, "Europe/London", (0, 0), (7, 0), 16)
        S["كسر مدى آسيا + فلتر عرض"] = range_break(b, "Europe/London", (0, 0), (7, 0), 16, .3, 1.6)
        S["كسر أول ساعة لندن"] = range_break(b, "Europe/London", (8, 0), (9, 0), 16)
        S["كسر أول ساعة نيويورك"] = range_break(b, "America/New_York", (8, 0), (9, 0), 15)
        if b.attrs["step"] <= pd.Timedelta("15min"):
            S["كسر افتتاح نيويورك 9:30"] = range_break(b, "America/New_York", (9, 30), (10, 0), 15)
            S["كسر نيويورك 8:45"] = range_break(b, "America/New_York", (8, 45), (9, 15), 16)
        for nm, tz, hh in (("شراء فتح آسيا", "America/New_York", 18), ("شراء فتح طوكيو", "Asia/Tokyo", 9)):
            _, _, q = session(b, tz, 0, 0, 24, 0)
            S[nm] = ser(((q >= hh * 60) & (q < hh * 60 + b.attrs["step"].total_seconds() / 60)).astype(int))
        _, _, q = session(b, "Europe/London", 0, 0, 24, 0)
        S["بيع فتح لندن"] = -ser(((q >= 480) & (q < 480 + b.attrs["step"].total_seconds() / 60)).astype(int))
    # --- شموع
    body = (c - o).abs()
    S["ابتلاع"] = two((c > o) & (c.shift() < o.shift()) & (c > o.shift()) & (o <= c.shift()) & (body > a14 * .5), (c < o) & (c.shift() > o.shift()) & (c < o.shift()) & (o >= c.shift()) & (body > a14 * .5))
    S["ابتلاع ويه الاتجاه"] = two((S["ابتلاع"] > 0) & up200, (S["ابتلاع"] < 0) & ~up200)
    lw, uw = pd.concat([o, c], axis=1).min(axis=1) - l, h - pd.concat([o, c], axis=1).max(axis=1)
    S["Pin Bar ويه الاتجاه"] = two((lw > .6 * rng) & (rng > a14) & up200, (uw > .6 * rng) & (rng > a14) & ~up200)
    ib = (h.shift() < h.shift(2)) & (l.shift() > l.shift(2))
    S["كسر Inside Bar"] = two(ib & (c > h.shift(2)), ib & (c < l.shift(2)))
    nr = (h - l).shift() == (h - l).shift().rolling(7).min()
    S["كسر NR7"] = two(nr & (c > h.shift()), nr & (c < l.shift()))
    S["شمعة زخم قوية"] = two((c - o > 2 * a14.shift()) & (c - l > .8 * rng), (o - c > 2 * a14.shift()) & (h - c > .8 * rng))
    S["حجم انفجاري"] = two((v > 3 * sma(v, 50)) & (c - l > .7 * rng) & (c > o), (v > 3 * sma(v, 50)) & (h - c > .7 * rng) & (c < o))
    cmf = (((c - l) - (h - c)) / rng * v).rolling(20).sum() / v.rolling(20).sum()
    S["Chaikin Money Flow"] = two((cmf > .1) & (cmf.shift() <= .1), (cmf < -.1) & (cmf.shift() >= -.1))
    ob_ = (np.sign(c.diff()) * v).cumsum()
    S["OBV"] = cross(ob_, ema(ob_, 50))
    # --- أفكار من المستودعات
    red = (c < o).astype(int)
    pb = lambda col: (col.shift(1) + col.shift(2)) >= 1
    ang = e[20].diff(5) / a14
    S["Pullback Window (GitHub)"] = two((ang > .3) & (e[20] > e[50]) & (c > e[100]) & pb(red) & (c > h.shift().rolling(3).max()), (ang < -.3) & (e[20] < e[50]) & (c < e[100]) & pb((c > o).astype(int)) & (c < l.shift().rolling(3).min()))
    if b.attrs["step"] >= pd.Timedelta("15min"):
        Fm = np.column_stack([r14.fillna(50) / 100, (w1.fillna(0) / 100), (cci.fillna(0) / 200), adx.fillna(20) / 50, rsi(c, 9).fillna(50) / 100]).astype(float)
        y = np.sign((c.shift(-4) - c).fillna(0)).to_numpy()
        kn = ser(_knn(Fm, y, 8, 2000, 4))
        S["Lorentzian Classification"] = flip(kn.where(kn.abs() >= 1, 0))
        S["Lorentzian + EMA200"] = two((flip(kn) > 0) & up200, (flip(kn) < 0) & ~up200)
    return {k: s.fillna(0).astype(np.int8).to_numpy() for k, s in S.items()}
