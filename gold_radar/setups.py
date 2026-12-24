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
# إشارات الربع السريعة: بس القاعدتين اللي طلعن موجبات قبل 2023 وبعدها. الستوب نسبة من ATR الساعة.
QUICK = {"break24": ("كسر مدى 6 ساعات", 1.5), "squeeze": ("انفجار ربع ساعة بعد انضغاط", 1.5)}
QUICK_HOLD = 24
LOOSE = dict(q=.5, k=.5)  # شروط أخف حتى تطلع صفقات أكثر (المعدل بالاختبار بقى تقريباً نفسه)
SLOTS = 2                 # صفقتين ساعة سوا كحد أقصى، بشرط تكون القاعدة مختلفة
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


def signals(x, q=.6, k=1.):
    """جدول +1 شراء / -1 بيع / 0 لكل قاعدة عند إغلاق كل شمعة. q شكل الشمعة المطلوب، k شدة شرط الاتجاه (أقل = أسهل)."""
    c, rng = x.close, x.high - x.low
    bull = (c > x.open) & (c - x.low >= q * rng)
    bear = (c < x.open) & (x.high - c >= q * rng)
    p = x.shift()
    up = {
        "break24": (c > p.hi24) & (p.close <= x.hi24.shift(2)) & (x.trend_d1 > .1 * k),
        "squeeze": (c > p.hi55) & (p.sqz > 0),
        "pull_h1": (x.trend_h4 > .3 * k) & (x.low <= x.e20) & (c > x.e20) & bull,
        "prevday": (x.low <= x.pdl) & (c > x.pdl) & bull & (x.trend_d1 > 0),
        "pull_h4": (x.trend_d1 > .2 * k) & (x.trend_h4 > .1 * k) & (x.low <= x.e20h4 + .2 * x.atr4) & (c > x.e20h4) & bull,
    }
    dn = {
        "break24": (c < p.lo24) & (p.close >= x.lo24.shift(2)) & (x.trend_d1 < -.1 * k),
        "squeeze": (c < p.lo55) & (p.sqz > 0),
        "pull_h1": (x.trend_h4 < -.3 * k) & (x.high >= x.e20) & (c < x.e20) & bear,
        "prevday": (x.high >= x.pdh) & (c < x.pdh) & bear & (x.trend_d1 < 0),
        "pull_h4": (x.trend_d1 < -.2 * k) & (x.trend_h4 < -.1 * k) & (x.high >= x.e20h4 - .2 * x.atr4) & (c < x.e20h4) & bear,
    }
    return pd.DataFrame({k: np.where(up[k] & (x.regime > 0), 1, np.where(dn[k] & (x.regime < 0), -1, 0)) for k in SETUPS}, x.index)


def frame15(b, h):
    """مستويات الربع ساعة: b شموع ربع، h شموع ساعة لنفس الفترة وأقدم."""
    idx, c = b.index, b.close
    d1, h4 = F.resample(h, "1D"), F.resample(h, "4h")
    d1, h4 = d1[d1.index <= h.index[-1]], h4[h4.index <= h.index[-1]]
    on = lambda s: F.on(s, idx)
    tr = lambda z: F.sq((F.ema(z.close, 20) - F.ema(z.close, 50)) / F.atr(z)) * .5 + F.sq((z.close - F.ema(z.close, 20)) / F.atr(z) / 1.5) * .5
    x = pd.DataFrame({"open": b.open, "high": b.high, "low": b.low, "close": c})
    x["atr4"], x["e20"], x["e20h4"] = on(F.atr(h)), F.ema(c, 20), on(F.ema(h.close, 20))
    x["regime"] = on(np.sign(d1.close - F.ema(d1.close, 100)))
    x["trend_d1"], x["trend_h4"], x["pdh"], x["pdl"] = on(tr(h4)), on(tr(h)), on(d1.high), on(d1.low)
    for n in (24, 55):
        x[f"hi{n}"], x[f"lo{n}"] = b.high.rolling(n).max(), b.low.rolling(n).min()
    bw = c.rolling(20).std() / c
    x["sqz"] = (bw.rolling(200).rank(pct=True) < .25).rolling(8).max()
    return x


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
