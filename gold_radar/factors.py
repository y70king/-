"""المؤشرات والعوامل. كل عامل يطلع رقم من -1 (ضد الذهب) لـ +1 (ويه الذهب)، من شموع مسكّرة بس."""
import numpy as np
import pandas as pd


def ema(s, n):
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def rma(s, n):
    return s.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(c, n=14):
    d = c.diff()
    up, dn = rma(d.clip(lower=0), n), rma(-d.clip(upper=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(b, n=14):
    pc = b.close.shift()
    tr = pd.concat([b.high - b.low, (b.high - pc).abs(), (b.low - pc).abs()], axis=1).max(axis=1)
    return rma(tr, n)


def adx(b, n=14):
    up, dn = b.high.diff(), -b.low.diff()
    p = pd.Series(np.where((up > dn) & (up > 0), up, 0.0), b.index)
    m = pd.Series(np.where((dn > up) & (dn > 0), dn, 0.0), b.index)
    a = atr(b, n)
    pdi, mdi = 100 * rma(p, n) / a, 100 * rma(m, n) / a
    dx = 100 * (pdi - mdi).abs() / (pdi + mdi).replace(0, np.nan)
    return rma(dx, n), pdi, mdi


def macd_hist(c):
    m = ema(c, 12) - ema(c, 26)
    return m - m.ewm(span=9, adjust=False, min_periods=9).mean()


def supertrend(b, n=10, k=3.0):
    a, mid = atr(b, n).to_numpy(), ((b.high + b.low) / 2).to_numpy()
    c = b.close.to_numpy()
    up, dn, d = mid + k * a, mid - k * a, np.ones(len(b))
    for i in range(1, len(b)):
        if np.isnan(a[i - 1]):
            continue
        if c[i - 1] <= up[i - 1]:
            up[i] = min(up[i], up[i - 1])
        if c[i - 1] >= dn[i - 1]:
            dn[i] = max(dn[i], dn[i - 1])
        d[i] = 1 if c[i] > up[i - 1] else -1 if c[i] < dn[i - 1] else d[i - 1]
    return pd.Series(d, b.index), pd.Series(np.where(d > 0, dn, up), b.index)


def resample(b, rule):
    """شموع أكبر من شموع الساعة. الفهرس وقت الإغلاق. اليوم يسكّر 22:00 UTC (17:00 نيويورك شتاءً)."""
    kw = dict(closed="right", label="right")
    if rule == "1D":
        kw["offset"] = "22h"
    if rule == "4h":
        kw["offset"] = "2h"
    agg = {"open": "first", "high": "max", "low": "min", "close": "last"}
    if "volume" in b:
        agg["volume"] = "sum"
    return b.resample(rule, **kw).agg(agg).dropna(subset=["close"])


def on(s, idx, max_age="4D"):
    """ينقل سلسلة لفهرس الساعة: آخر قيمة معروفة بذاك الوقت، بدون نظرة للمستقبل."""
    return s.dropna().reindex(idx, method="ffill", tolerance=pd.Timedelta(max_age))


def sq(x):
    return np.tanh(x)


def z(s, n):
    return (s - s.rolling(n, min_periods=n // 2).mean()) / s.rolling(n, min_periods=n // 2).std()


def move(s, idx, n, vol=500):
    """حركة آخر n شمعة مقسومة على تذبذبها المعتاد."""
    r = np.log(s).diff(n)
    return on(r / r.rolling(vol, min_periods=vol // 3).std(), idx)


def technical(b):
    """عوامل من شارت الذهب نفسه. b شموع ساعة."""
    idx, c = b.index, b.close
    h4, d1 = resample(b, "4h"), resample(b, "1D")
    done = idx[-1]
    h4, d1 = h4[h4.index <= done], d1[d1.index <= done]
    a1, a4, ad = atr(b), atr(h4), atr(d1)
    f = pd.DataFrame(index=idx)
    f["trend_d1"] = on(sq((ema(d1.close, 20) - ema(d1.close, 50)) / ad / 1.5) * .5 + sq((d1.close - ema(d1.close, 20)) / ad) * .5, idx)
    f["trend_h4"] = on(sq((ema(h4.close, 20) - ema(h4.close, 50)) / a4) * .5 + sq((h4.close - ema(h4.close, 20)) / a4 / 1.5) * .5, idx)
    f["trend_h1"] = sq((ema(c, 20) - ema(c, 50)) / a1) * .5 + sq((c - ema(c, 20)) / a1 / 1.5) * .5
    x, pdi, mdi = adx(h4)
    f["adx_h4"] = on(((pdi - mdi) / (pdi + mdi)) * (x / 30).clip(upper=1.3), idx).clip(-1, 1)
    f["supertrend_h4"] = on(supertrend(h4)[0], idx)
    f["macd_h4"] = on(sq(macd_hist(h4.close) / a4 * 4), idx)
    f["macd_h1"] = sq(macd_hist(c) / a1 * 4)
    f["rsi_mom_h4"] = on((rsi(h4.close) - 50) / 25, idx).clip(-1, 1)
    r1 = rsi(c)
    f["rsi_rev_h1"] = (((30 - r1).clip(lower=0) - (r1 - 70).clip(lower=0)) / 12).clip(-1, 1)
    f["boll_rev_h1"] = -((c - c.rolling(20).mean()) / (2 * c.rolling(20).std())).clip(-1.5, 1.5) / 1.5
    hi, lo = b.high.rolling(55).max(), b.low.rolling(55).min()
    f["breakout_h1"] = (2 * (c - lo) / (hi - lo) - 1) ** 3
    if "volume" in b:
        tp, v = (b.high + b.low + c) / 3, b.volume.fillna(0) + 1e-9
        vw = (tp * v).rolling(115).sum() / v.rolling(115).sum()
        f["vwap_week"] = sq((c - vw) / a1 / 4)
        fl = (np.sign(c.diff()) * v).rolling(46).sum() / v.rolling(46).sum()
        f["volume_flow"] = sq(fl * 3)
    f["prev_24h"] = sq(np.log(c).diff(23) / np.log(c).diff(23).rolling(500, min_periods=200).std())
    return f


def drivers(m, idx, cot=None):
    """عوامل من الأسواق اللي تحرك الذهب. m قاموس جداول ساعة."""
    f = pd.DataFrame(index=idx)
    c = {k: v.close for k, v in m.items()}
    g = c["gold"]
    f["dollar"] = -sq(on(sq(move(c["dxy"], idx, 24)) + sq(move(c["dxy"], idx, 5)), idx) / 1.3)
    f["dollar_trend"] = -on(sq((c["dxy"] - ema(c["dxy"], 120)) / c["dxy"].diff(24).rolling(500, min_periods=200).std()), idx)
    f["euro"] = sq(move(c["eurusd"], idx, 24))
    f["yen"] = -sq(move(c["usdjpy"], idx, 24))
    f["yield10"] = -sq(move(c["us10y"], idx, 7, 350))
    f["yield5"] = -sq(move(c["us5y"], idx, 7, 350))
    f["real_yield"] = sq(move(c["tip"], idx, 7, 350))
    f["silver"] = sq(move(c["silver"], idx, 24))
    rel = lambda a, n, v=500: on((np.log(c[a]).diff(n) - np.log(on(g, c[a].index)).diff(n)), c[a].index)
    r = rel("silver", 24)
    f["silver_lead"] = on(sq(r / r.rolling(500, min_periods=200).std()), idx)
    r = rel("gdx", 7, 350)
    f["miners_lead"] = on(sq(r / r.rolling(350, min_periods=150).std()), idx)
    f["fear"] = sq(move(c["vix"], idx, 14))
    f["stocks"] = sq(move(c["spx"], idx, 24))
    f["oil"] = sq(move(c["oil"], idx, 24))
    f["btc"] = sq(move(c["btc"], idx, 24))
    f["copper"] = sq(move(c["copper"], idx, 24))
    # السعر العادل: انحدار متحرك لحركة الذهب على الدولار واليورو والين والعوائد، والفرق المتراكم
    x = pd.DataFrame({k: on(np.log(c[k]), idx) for k in ("dxy", "eurusd", "usdjpy", "us10y")}).diff(4)
    y = np.log(on(g, idx)).diff(4)
    ok = x.notna().all(axis=1) & y.notna()
    n, B = 750, np.full((len(idx), 4), np.nan)
    X, Y = x.where(ok, 0).to_numpy(), y.where(ok, 0).to_numpy()
    xx = np.cumsum(X[:, :, None] * X[:, None, :], axis=0)
    xy = np.cumsum(X * Y[:, None], axis=0)
    for i in range(n, len(idx)):
        B[i] = np.linalg.solve(xx[i] - xx[i - n] + np.eye(4) * 1e-7, xy[i] - xy[i - n])
    h = pd.DataFrame({k: on(np.log(c[k]), idx) for k in x.columns}).diff(24).to_numpy()
    gap = np.log(on(g, idx)).diff(24) - np.nansum(h * B, axis=1)
    f["fair_gap"] = -sq(gap / gap.rolling(500, min_periods=200).std())
    if cot is not None:
        s = cot["net_oi"].copy()
        s.index = s.index + pd.Timedelta("4D")  # التقرير ينزل الجمعة عن مراكز الثلاثاء
        p = s.rolling(156, min_periods=52).rank(pct=True)
        f["cot_level"] = -on((p - .5) * 2, idx, "20D")
        f["cot_flow"] = on(sq(s.diff(4) / s.diff(4).rolling(104, min_periods=40).std()), idx, "20D")
    return f
