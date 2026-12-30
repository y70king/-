"""قواعد الدخول. نفس الكود بالضبط يستعمله الباكتست والمراقبة المباشرة.

الاتجاه العام = السعر اليومي فوق/تحت متوسط 100 يوم. الأساس ندخل وياه، وعكسه بس إشارة مؤكدة وحدة بأهداف قريبة (against).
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
# رفض من منطقة: بيع من 3 قمم (4 ساعات) أو أكثر بنفس المكان بآخر 30 يوم، أو شراء من 3 قيعان، وشمعة ربع ترفضها.
ZONES = {"zone": ("رفض من منطقة قمم/قيعان", 1.5)}
Z = dict(k=3, days=30, w=.5, n=3)
SURE = dict(n=2, q=.75, near=.6)  # عكس الاتجاه: قاعين/قمتين بالمنطقة، إغلاق الشمعة بربعها القوي، والخطة تنعرض إذا المنطقة أقرب من .6 ATR أربع ساعات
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


def pivots(h4):
    """قمم وقيعان الأربع ساعات: (وقت التأكيد، السعر، 1 قمة / -1 قاع)، مرتبة بالوقت."""
    k, t, out = Z["k"], h4.index.as_unit("s").asi8, []
    for s, best, d in ((h4.high, "max", 1), (h4.low, "min", -1)):
        i = np.nonzero((s == getattr(s.rolling(2 * k + 1, center=True), best)()).to_numpy())[0]
        out.append(np.c_[t[i + k], s.to_numpy()[i], np.full(len(i), d)])
    out = np.concatenate(out)
    return out[out[:, 0].argsort(kind="stable")]


def zone_count(pv, when, level, atr, d):
    """عدد القمم (d=1) أو القيعان (d=-1) المؤكدة قرب كل مستوى بآخر أيام."""
    pv = pv[pv[:, 2] == d]
    a, b = np.searchsorted(pv[:, 0], when - Z["days"] * 86400), np.searchsorted(pv[:, 0], when, side="right")
    return np.array([(np.abs(pv[i:j, 1] - v) <= Z["w"] * r).sum() for i, j, v, r in zip(a, b, level, atr)], int)


def zone_signals(x, n=Z["n"], q=.5):
    c, rng = x.close, x.high - x.low
    dn = (x.high >= x.high.rolling(12).max()) & (c < x.open) & (x.high - c >= q * rng) & (x.zn_hi >= n) & (x.regime < 0)
    up = (x.low <= x.low.rolling(12).min()) & (c > x.open) & (c - x.low >= q * rng) & (x.zn_lo >= n) & (x.regime > 0)
    return pd.DataFrame({"zone": np.where(up, 1, np.where(dn, -1, 0))}, x.index)


def against(x):
    """عكس الاتجاه العام: بس رفض من منطقة، والاتجاه القصير (trend_h4) قلب، والإغلاق ورا متوسط الساعة، وشمعة قوية. الباقي خسر بالاختبار (30/12/2026)."""
    s, d = zone_signals(x.assign(regime=-x.regime), SURE["n"], SURE["q"]), -x.regime
    return s.where((x.trend_h4 * d > 0) & ((x.close - x.e20h4) * d > 0), 0).astype(int)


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
    x["atr_z"], pv, when = on(F.atr(h4)), pivots(h4), idx.as_unit("s").asi8
    x["zn_hi"], x["zn_lo"] = (zone_count(pv, when, s.to_numpy(), x.atr_z.to_numpy(), k) for s, k in ((b.high, 1), (b.low, -1)))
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


BAL = 25  # حجم الحساب الصغير اللي تنحسب عليه الإشعارات: حساب عادي ولوت 0.01 (حركة 1$ = 1$)


def fits(risk, px):
    """الرصيد يتحمل الستوب، ويبقى فوگه هامش حتى الوسيط ما يسكّرها قبله (نص دولار سبريد، ونص هامش رافعة 1:500). نفس قاعدة اللوحة."""
    return risk > 0 and round(risk, 1) + .5 + px / 1000 <= BAL


def full_step(tr, o, hi, lo):
    """لوت 0.01 ما ينقسم: تطلع كلها بالستوب لو بالهدف الأول. إذا الشمعة فتحت ورا الستوب، نطلع بسعر الفتح. يرجع سعر الخروج لو None."""
    d = tr["d"]
    if (lo <= tr["stop"]) if d > 0 else (hi >= tr["stop"]):
        return min(o, tr["stop"]) if d > 0 else max(o, tr["stop"])
    if (hi >= tr["target"]) if d > 0 else (lo <= tr["target"]):
        return tr["target"]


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
