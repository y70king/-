"""أهداف من الشارت: قيعان وقمم سابقة (ربع، ساعة، 4 ساعات، يومي)، قاع/قمة أمس والأسبوع والشهر، والأرقام المدورة.
كل هدف إله نسبة وصول قبل الستوب، محسوبة من إشارات 2017 وبعدها (targets.json، يكتبه gold_lab/targets_test.py)."""
import json
import os

import numpy as np
import pandas as pd

import factors as F

HERE = os.path.dirname(os.path.abspath(__file__))
# (وزن المستوى، شكد يوم يبقى مهم، شموع التأكيد من كل جهة)
SWING = {"15": (1., 5, 4), "1h": (1.5, 20, 4), "4h": (2., 90, 3), "1d": (3., 720, 2)}
NAMES = {"15": "على الربع", "1h": "على الساعة", "4h": "على 4 ساعات", "1d": "يومي"}
MIN, STEP, PICK, MAX, NEAR, EDGE = .4, .4, .5, 3., .15, .04  # كلها نسبة من الستوب
CT = (.25, .25, .2, 1.)  # MIN, STEP, PICK, MAX لإشارات عكس الاتجاه: أهداف قريبة


def swings(b, k):
    """قمم وقيعان مؤكدة: وقت التأكيد، السعر، 1 قمة / -1 قاع."""
    t, out = b.index.as_unit("s").asi8, []
    for s, best, d in ((b.high, "max", 1), (b.low, "min", -1)):
        i = np.nonzero((s == getattr(s.rolling(2 * k + 1, center=True), best)()).to_numpy())[0]
        out.append(np.c_[t[i + k], s.to_numpy()[i], np.full(len(i), d)])
    out = np.concatenate(out)
    return out[out[:, 0].argsort(kind="stable")]


def build(g, b15):
    """يحضّر المستويات من شموع الساعة والربع المسكّرة."""
    fr = {"15": b15, "1h": g} | {n: (lambda z: z[z.index <= g.index[-1]])(F.resample(g, r)) for n, r in (("4h", "4h"), ("1d", "1D"))}
    ny = (g.index - pd.Timedelta("1min")).tz_convert("America/New_York").tz_localize(None) + pd.Timedelta("7h")
    keys = {}
    for n, f in (("day", "D"), ("week", "W"), ("month", "M")):
        q = pd.DataFrame({"k": ny.to_period(f).asi8, "h": g.high.to_numpy(), "l": g.low.to_numpy()})
        z = q.groupby("k").agg(h=("h", "max"), l=("l", "min"))
        keys[n] = (q.k.to_numpy(), z.index.to_numpy(), z.h.to_numpy(), z.l.to_numpy())
    return {"sw": {n: swings(b, SWING[n][2]) for n, b in fr.items()}, "t": g.index.as_unit("s").asi8, "h": g.high.to_numpy(), "l": g.low.to_numpy(), "keys": keys}


def levels(B, when, px, d):
    """كل المستويات المعروفة بهالوقت: (السعر، الوزن، الاسم)."""
    out = []
    for n, pv in B["sw"].items():
        w, days, _ = SWING[n]
        i, j = np.searchsorted(pv[:, 0], when - days * 86400), np.searchsorted(pv[:, 0], when, side="right")
        out += [(v, w, f"{'قمة' if s > 0 else 'قاع'} {'يومية' if n == '1d' and s > 0 else NAMES[n]}") for _, v, s in pv[i:j]]
    e = np.searchsorted(B["t"], when, side="right")
    word = "قمة" if d > 0 else "قاع"
    for n, now_, old, w in (("day", "اليوم", "أمس", 2.), ("week", "هالأسبوع", "الأسبوع السابق", 3.), ("month", "هالشهر", "الشهر السابق", 3.)):
        k, zi, zh, zl = B["keys"][n]
        cur = k[e - 1]
        a = np.searchsorted(k, cur)
        out.append((B["h"][a:e].max() if d > 0 else B["l"][a:e].min(), w, f"{word} {now_}"))
        p = np.searchsorted(zi, cur) - 1
        if p >= 0:
            out.append((zh[p] if d > 0 else zl[p], w, f"{word} {old}"))
    step = min((5, 10, 25, 50, 100), key=lambda s: abs(np.log(s / (.012 * px))))
    for q, w in ((step, 1.), (step / 2, .5)):
        a = np.floor(px / q)
        out += [(float(v * q), w, f"رقم مدور {v * q:,.{0 if v * q % 1 == 0 else 1}f}") for v in np.arange(a - 12, a + 14)]
    return out


def pick(B, when, px, d, risk, n=3, lim=(MIN, STEP, PICK, MAX)):
    """أقرب مستويات مهمة باتجاه الصفقة. الهدف قبل المستوى بشوية، لأن السعر هواية يرجع قبل ما يلمسه."""
    lo_, step, near, hi_ = lim
    lv = sorted(((v - px) * d / risk, w, name) for v, w, name in levels(B, when, px, d))
    cl = []
    for x, w, name in lv:
        if x < lo_ + EDGE or x > hi_ + EDGE:
            continue
        if cl and x - cl[-1][0] <= NEAR:
            cl[-1][1] += w
            if w > cl[-1][3]:
                cl[-1][2], cl[-1][3] = name, w
        else:
            cl.append([x, w, name, w])
    out, lo = [], lo_ + EDGE
    while len(out) < n:
        q = [c for c in cl if c[0] >= lo]
        if not q:
            break
        q = [c for c in q if c[0] <= max(q[0][0], lo + near)]
        c = max(q, key=lambda c: c[1])
        out.append({"x": c[0] - EDGE, "why": c[2], "w": c[1]})
        lo = c[0] + step
    return out


with open(os.path.join(HERE, "targets.json")) as f_:
    CURVE, COUNTER = (lambda q: (q["curve"], q.get("counter")))(json.load(f_))


def chance(x, grade, d, ct=False):
    """كم مرة من 100 وصلت هالمسافة (بأضعاف الستوب) قبل الستوب، بنفس نوع الإشارة: خلال 24 ساعة للربع و72 للساعة."""
    a, b = CURVE[("c_" if ct else "") + (grade if grade in ("quick", "zone") else "main") + ("+" if d > 0 else "-")]
    return round(100 / (1 + np.exp(-(a + b * np.log(x)))))


def goals(B, when, px, d, risk, grade, ct=False):
    """أهداف الصفقة من الأقرب: السعر، نسبة الوصول، وشنو موجود هناك. عكس الاتجاه (ct): هدفين قريبين بس."""
    q = (pick(B, when, px, d, risk, 2, CT) or [{"x": .5, "why": "نص مسافة الستوب"}]) if ct else pick(B, when, px, d, risk) or [{"x": 1., "why": "بگد مسافة الستوب"}]
    return [{"p": round(float(px + d * v["x"] * risk), 1), "pct": chance(v["x"], grade, d, ct), "why": v["why"]} for v in q]
