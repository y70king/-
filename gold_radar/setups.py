"""قواعد الدخول. نفس الكود بالضبط يستعمله الباكتست والمراقبة المباشرة.

الاتجاه العام = السعر اليومي فوق/تحت متوسط 100 يوم. ما ندخل إلا وياه (ضده كان سالب بالاختبار).
"""
import numpy as np
import pandas as pd

import factors as F

# الاسم، الستوب كنسبة من ATR أربع ساعات
SETUPS = {
    "break24": ("كسر مدى 24 ساعة", .75),
    "squeeze": ("انفجار بعد انضغاط", .75),
    "pull_h1": ("ارتداد لمتوسط الساعة", .75),
    "prevday": ("رفض من قمة/قاع أمس", 1.5),
    "pull_h4": ("ارتداد لمتوسط 4 ساعات", 1.5),
}
# قواعد البيع اللي نتيجتها بالاختبار موجبة. الباقي (pull_h1 و prevday) بيعهم طلع صفر أو أقل، فينعرض "ضعيف".
SELL_OK = ("break24", "squeeze", "pull_h4")
PARTIAL, TRAIL, HOLD = 1.5, 2.0, 72  # نسكّر نص عند 1.5 مخاطرة، والباقي ستوب متحرك بعيد 2 مخاطرة، لحد 72 ساعة


def frame(b):
    """كل المستويات والحسابات اللي تحتاجها القواعد، لكل ساعة."""
    idx, c = b.index, b.close
    h4, d1 = F.resample(b, "4h"), F.resample(b, "1D")
    h4, d1 = h4[h4.index <= idx[-1]], d1[d1.index <= idx[-1]]
    t = F.technical(b)
    x = pd.DataFrame({"open": b.open, "high": b.high, "low": b.low, "close": c})
    x["atr"], x["atr4"] = F.atr(b), F.on(F.atr(h4), idx)
    x["e20"], x["e20h4"] = F.ema(c, 20), F.on(F.ema(h4.close, 20), idx)
    x["e100d"] = F.on(F.ema(d1.close, 100), idx)
    x["regime"] = F.on(np.sign(d1.close - F.ema(d1.close, 100)), idx)
    x["trend_d1"], x["trend_h4"] = t.trend_d1, t.trend_h4
    x["pdh"], x["pdl"] = F.on(d1.high, idx), F.on(d1.low, idx)
    x["hi24"], x["lo24"] = b.high.rolling(24).max(), b.low.rolling(24).min()
    x["hi55"], x["lo55"] = b.high.rolling(55).max(), b.low.rolling(55).min()
    bw = c.rolling(20).std() / c
    x["bw_pct"] = bw.rolling(200).rank(pct=True)
    x["sqz"] = (x.bw_pct < .25).rolling(8).max()
    return x, t


def signals(x):
    """جدول +1 شراء / -1 بيع / 0 لكل قاعدة عند إغلاق كل ساعة."""
    c, rng = x.close, x.high - x.low
    bull = (c > x.open) & (c - x.low >= .6 * rng)
    bear = (c < x.open) & (x.high - c >= .6 * rng)
    p = x.shift()
    up = {
        "break24": (c > p.hi24) & (p.close <= x.hi24.shift(2)) & (x.trend_d1 > .1),
        "squeeze": (c > p.hi55) & (p.sqz > 0),
        "pull_h1": (x.trend_h4 > .3) & (x.low <= x.e20) & (c > x.e20) & bull,
        "prevday": (x.low <= x.pdl) & (c > x.pdl) & bull & (x.trend_d1 > 0),
        "pull_h4": (x.trend_d1 > .2) & (x.trend_h4 > .1) & (x.low <= x.e20h4 + .2 * x.atr4) & (c > x.e20h4) & bull,
    }
    dn = {
        "break24": (c < p.lo24) & (p.close >= x.lo24.shift(2)) & (x.trend_d1 < -.1),
        "squeeze": (c < p.lo55) & (p.sqz > 0),
        "pull_h1": (x.trend_h4 < -.3) & (x.high >= x.e20) & (c < x.e20) & bear,
        "prevday": (x.high >= x.pdh) & (c < x.pdh) & bear & (x.trend_d1 < 0),
        "pull_h4": (x.trend_d1 < -.2) & (x.trend_h4 < -.1) & (x.high >= x.e20h4 - .2 * x.atr4) & (c < x.e20h4) & bear,
    }
    return pd.DataFrame({k: np.where(up[k] & (x.regime > 0), 1, np.where(dn[k] & (x.regime < 0), -1, 0)) for k in SETUPS}, x.index)


def grade(k, d):
    """القوة حسب نتائج الاختبار: الشراء ويه الاتجاه موجب بكل الفترات، والبيع أضعف."""
    return "strong" if d > 0 else "medium" if k in SELL_OK else "weak"


def range_features(x):
    """مدخلات توقع مدى الـ12 ساعة الجاية."""
    X = pd.DataFrame({"r24": np.log((x.hi24 - x.lo24) / x.close), "a4": np.log(x.atr4 / x.close), "k": 1.0})
    for i in range(1, 24):
        X[f"h{i}"] = (x.index.hour == i) * 1.0
    for i in range(1, 5):
        X[f"d{i}"] = (x.index.dayofweek == i) * 1.0
    return X


def step(tr, hi, lo):
    """يمشّي صفقة مفتوحة شمعة وحدة. يرجع قائمة أحداث (نوع، سعر). الستوب قبل الهدف إذا صارن سوا."""
    d, e, r, ev = tr["d"], tr["entry"], tr["risk"], []
    if (lo <= tr["stop"]) if d > 0 else (hi >= tr["stop"]):
        g = (tr["stop"] - e) * d / r
        tr["R"] = .5 * PARTIAL + .5 * g if tr["half"] else g
        tr["done"] = True
        return [("stop", tr["stop"])]
    tr["best"] = max(tr["best"], ((hi - e) if d > 0 else (e - lo)) / r)
    if tr["best"] >= PARTIAL:
        if not tr["half"]:
            tr["half"] = True
            ev.append(("half", e + d * PARTIAL * r))
        s = e + d * max(0., tr["best"] - TRAIL) * r
        if (s - tr["stop"]) * d > 1e-9:
            if ev or abs(s - tr["stop"]) > .25 * r:
                ev.append(("trail", s))
            tr["stop"] = s
    return ev
