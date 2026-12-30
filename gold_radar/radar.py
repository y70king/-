#!/usr/bin/env python3
"""رادار الذهب: فحص كامل للسوق كل ربع ساعة. يكتب dashboard/data.json ويحدّث state.json.

المخرجات سطور قصيرة:
  PUSH|نص        → إشعار لازم ينرسل
  INFO|نص        → حدث ينكتب بالمحادثة بس
  STATE_CHANGED  → لازم ينحفظ state.json بالمستودع
  CLOSED|نص      → السوق مسكّر، ماكو شغل
تحليل تعليمي مو توصية.
"""
import fcntl
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

import council as K
import shapes
import wave as V
import factors as F
import setups as S
import sources
import targets

HERE = os.path.dirname(os.path.abspath(__file__))
STATE, OUT = os.path.join(HERE, "state.json"), os.path.join(HERE, "dashboard", "data.json")
BGD, NY = timezone(timedelta(hours=3)), ZoneInfo("America/New_York")
# عطل يسكّر بيها الذهب (نيويورك): من، إلى
HOLIDAYS = [(datetime(2026, 12, 24, 13, 45, tzinfo=NY), datetime(2026, 12, 27, 18, 0, tzinfo=NY)),
            (datetime(2026, 12, 31, 17, 0, tzinfo=NY), datetime(2027, 1, 3, 18, 0, tzinfo=NY))]
LAST_DAY = [(2026, 11, 27), (2027, 1, 28), (2027, 3, 30), (2027, 5, 27), (2027, 7, 29), (2027, 11, 29)]  # نهاية كل عقد أمامي تقريباً
UP, DN = "شراء", "بيع"


def clock(t):
    d = datetime.fromtimestamp(t, BGD)
    return f"{d.hour % 12 or 12}:{d.minute:02d} {'ص' if d.hour < 12 else 'م'}"


def day(t):
    d = datetime.fromtimestamp(t, BGD)
    return ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"][d.weekday()] + f" {d.day}/{d.month}"


def p(x):
    return f"{x:,.1f}".rstrip("0").rstrip(".")


def shut(t):
    n = datetime.fromtimestamp(t, NY)
    if any(a <= n < b for a, b in HOLIDAYS):
        return True
    w, h = n.weekday(), n.hour
    return h == 17 or w == 5 or (w == 4 and h >= 17) or (w == 6 and h < 18)


def overlay(q, bars, at, step):
    """يحط أسعار TradingView على شموع Dukascopy: شارت TradingView ما ينطي وقت الشمعة، فنعرفه بمطابقة أسعارها.
    إذا القراءة فوّتت شمعة، تبقى من Dukascopy. يرجع (الشموع، عدد اللي من TradingView)."""
    known = {int(t.timestamp()) - step: v for t, v in zip(q.index[-300:], q[["open", "high", "low", "close"]].to_numpy()[-300:])}

    def err(bar, c):
        """فرق شمعة TradingView عن شمعة Dukascopy. آخر شمعة عند Dukascopy تتأخر ثواني (إغلاقها ومداها ناقصين)، فنقارن فتحها ومداها بس."""
        o, h, l, _ = known[c]
        d = [abs(bar[0] - o), max(0, h - bar[1]), max(0, bar[2] - l)] if c + 2 * step > at else np.abs(np.array(bar) - known[c])
        return float(np.mean(d))

    # الشموع بالترتيب، فنختار أرخص ترتيب كامل مو شمعة شمعة: شمعة وحدة مختلفة (مثل أول شمعة بعد الفتح) ما تزحّف الباقي
    slots, u = [], at // step * step
    while len(slots) < len(bars) * 2 + 4:
        if not shut(u) or not slots:
            slots.append(int(u))
        u -= step
    rows, best = bars[::-1], None
    for k in (0, 1):  # بأول ثواني الشمعة ممكن بعدها ما مبينة بالشارت
        paths = {k: (0.0, [k])}  # آخر مكان وصلناه: (الكلفة، الأماكن)
        for i, bar in enumerate(rows):
            if i:
                step_to = {}
                for j, (cost, path) in paths.items():
                    for skip in range(3):
                        n = j + 1 + skip
                        if n < len(slots) and (n not in step_to or cost + .4 * skip < step_to[n][0]):
                            step_to[n] = (cost + .4 * skip, path + [n])
                paths = step_to
            paths = {n: (cost + (min(err(bar, slots[n]), 5) if slots[n] in known else 0), path) for n, (cost, path) in paths.items()}
        path = min(paths.values(), key=lambda v: v[0])[1]
        e = [err(bar, slots[n]) if slots[n] in known else None for bar, n in zip(rows, path)]
        got = {}
        for i, (bar, n) in enumerate(zip(rows, path)):
            # أول شمعة بعد الفتح تختلف بين المصدرين، فنقبلها إذا جيرانها بمكانهم
            sure = shut(slots[n] - step) and (i == 0 or path[i - 1] == n - 1) and (i + 1 == len(path) or path[i + 1] == n + 1)
            if slots[n] + step <= at and (e[i] is None or e[i] < (4 if sure else 1.2)):  # اللي ما تطابق نخليها من Dukascopy
                got[slots[n] + step] = bar
        errs = [v for v in e if v is not None]
        score = float(np.median(errs)) if len(errs) >= 8 else math.inf
        if best is None or (round(score, 1), -len(got)) < best[0]:
            best = ((round(score, 1), -len(got)), score, got)
    _, score, got = best
    if score > 1.5:
        raise ValueError(f"شموع TradingView ما تطابقت (فرق {score:.1f}$)")
    tv = pd.DataFrame.from_dict(got, "index", columns=["open", "high", "low", "close"], dtype=float)
    tv.index = pd.to_datetime(tv.index, unit="s", utc=True)
    return pd.concat([q[~q.index.isin(tv.index)], tv]).sort_index(), len(tv)


def market(now):
    """(مفتوح؟، وقت الإغلاق الجاي أو الفتح الجاي)."""
    s, t = shut(now), now
    while shut(t) == s:
        t = (t // 900 + 1) * 900
    # الاستراحة اليومية (ساعة) ما نحسبها إغلاق
    if not s and not shut(t + 3700):
        u = t + 3700
        while not shut(u) or not shut(u + 3700):
            u = (u // 900 + 1) * 900
        t = u
    return not s, int(t)


def days_left(t):
    """كم يوم باقي للعقد الأمامي، لأن فرق سعر العقد عن الفوري ينزل بخط مستقيم للصفر."""
    d = pd.DatetimeIndex(t).tz_localize(None)
    ends = pd.to_datetime([f"{y}-{m:02d}-{x:02d}" for y, m, x in LAST_DAY]) + pd.Timedelta("1D")
    i = np.searchsorted(ends, d)
    return (ends[i] - d) / pd.Timedelta("1D")


def to_spot(b, carry):
    """يحول شموع العقد الآجل لسعر فوري."""
    k = carry * np.asarray(days_left(b.index), float)
    o = b.copy()
    for c in ("open", "high", "low", "close"):
        o[c] = b[c] - k
    return o


def gold_history(raw, carry):
    """شموع ساعة فورية: Dukascopy لحد 3/11/2026، وبعدها العقد الآجل بعد التصحيح."""
    m = pd.read_csv(os.path.join(HERE, "../evolution/data/XAUUSD_5m_dukascopy.csv.gz"), index_col=0, parse_dates=True)
    m = m[m.index >= m.index[-1] - pd.Timedelta("760D")]
    a = m.resample("1h").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    a.index += pd.Timedelta("1h")
    a["volume"] = raw.volume.reindex(a.index)
    return pd.concat([a, to_spot(raw[raw.index > a.index[-1]], carry)])


def lens(title, items, note):
    v = [x["v"] for x in items if x["v"] is not None]
    return {"title": title, "v": round(float(np.mean(v)), 2) if v else None, "items": items, "note": note}


def item(name, v, text):
    v = None if v is None or pd.isna(v) else round(float(v), 2)
    return {"name": name, "v": v, "text": text}


def pct24(s, t):
    s = s.dropna()
    a = s[:t - pd.Timedelta("24h")]
    return (float(s[:t].iloc[-1] / a.iloc[-1] - 1) * 100) if len(a) else np.nan


def attribution(g, m, t, live):
    """يوزّع حركة آخر 24 ساعة على اللي حركها (انحدار حركات 4 ساعات لآخر 90 يوم)."""
    names = {"dxy": "الدولار", "us10y": "عوائد السندات", "spx": "الأسهم", "oil": "النفط"}
    idx = g.index[g.index > t - pd.Timedelta("90D")]
    lv = pd.DataFrame({k: F.on(np.log(m[k].close), idx, "5D") for k in names})
    X, y = lv.diff(4), np.log(g.close[idx]).diff(4)
    q = pd.concat([X, y.rename("y")], axis=1).dropna()
    A = q[list(names)]
    B = np.linalg.lstsq(np.c_[A, np.ones(len(A))], q.y, rcond=None)[0]
    r2 = 1 - ((q.y - np.c_[A, np.ones(len(A))] @ B) ** 2).sum() / ((q.y - q.y.mean()) ** 2).sum()
    i0 = idx[idx <= t - pd.Timedelta("24h")][-1]
    px, tot = live, live - float(g.close[i0])
    parts = [{"name": n, "usd": round(float(B[i] * (lv[k][t] - lv[k][i0])) * px, 1),
              "move": round(float(np.expm1(lv[k][t] - lv[k][i0])) * 100, 2)} for i, (k, n) in enumerate(names.items())]
    parts.append({"name": "الذهب نفسه", "usd": round(tot - sum(x["usd"] for x in parts), 1), "move": None})
    return {"total": round(tot, 1), "parts": parts, "r2": round(float(r2) * 100)}


def forecast(x, bt):
    X = S.range_features(x).iloc[-1]
    c = bt["range"]
    r = math.exp(sum(X[k] * v for k, v in c["coef"].items()))
    px = float(x.close.iloc[-1])
    typ = c["typical"]
    return {"range": round(r * px, 1), "hi": round(px * (1 + c["up"] * r), 1), "lo": round(px * (1 - c["dn"] * r), 1),
            "ratio": round(r / typ, 2), "inside": c["inside_test"]}


def make_plans(x, px, d, quick=False):
    """الخطط بأسعارها الحالية: شنو لازم يصير حتى تتفعل كل قاعدة."""
    r, side, out = x.iloc[-1], DN if d < 0 else UP, []
    k_ = 1 if quick else S.LOOSE["k"]
    far = {"break24": r.lo24 if d < 0 else r.hi24, "squeeze": r.lo55 if d < 0 else r.hi55}
    zone = {"pull_h1": r.e20, "prevday": r.pdh if d < 0 else r.pdl, "pull_h4": r.e20h4}
    a, b = r.trend_d1 * d, r.trend_h4 * d
    ready = {"break24": a > .1 * k_, "squeeze": r.sqz > 0, "pull_h1": b > .3 * k_, "prevday": a > 0, "pull_h4": a > .2 * k_ and b > .1 * k_}
    why = {"break24": "الاتجاه ضعف", "squeeze": "السوق طلع من الانضغاط", "pull_h1": "اتجاه الأربع ساعات ضعف",
           "prevday": "الاتجاه اليومي ضعف", "pull_h4": "الاتجاه صار مو متفق"}
    cndl, end = ("حمرة", "وبنصها الأسفل") if d < 0 else ("خضرة", "وبنصها الأعلى")  # شرط شكل الشمعة q بـ setups.signals
    fr = "ربع ساعة" if quick else "ساعة"
    for k, (name, kr) in (S.QUICK if quick else S.SETUPS).items():
        lvl = float(far.get(k, zone.get(k)))
        risk = kr * float(r.atr4)
        if k in far:
            cond = f"شمعة {fr} تسكّر {'تحت' if d < 0 else 'فوق'} {p(lvl)}"
        elif (lvl - px) * d > 0:
            cond = f"شمعة {fr} {cndl} تسكّر {'تحت' if d < 0 else 'فوق'} {p(lvl)} {end}"
        else:
            cond = f"السعر يوصل {p(lvl)} وتسكّر شمعة {fr} {cndl} {'تحته' if d < 0 else 'فوگه'} {end}"
        out.append({"id": ("q_" if quick else "") + k, "name": name, "side": side, "d": d, "grade": "quick" if quick else S.grade(k, d), "level": round(lvl, 1),
                    "cond": cond, "stop": round(lvl - d * risk, 1),
                    "risk": round(risk, 1), "ready": bool(ready[k]), "why": None if ready[k] else why[k], "dist": round(lvl - px, 1)})
    return out


def repeats(me, key, d, price, risk, grade, ct, skip=None):
    """هل هذا تكرار لإشارة انرسلت وصفقتها بعدها مفتوحة؟ يعني نفس الجهة وقريبة: أقل من مسافة ستوب لنفس العائلة (كسر أو رفض)، ونصها إذا العائلة غير.
    يرجع (الصفقة القديمة، بلا جديد). إذا القوة أعلى (سريعة ثم متوسطة مثلاً) تنرسل كتأكيد."""
    brk, lv = lambda k: k.endswith(("break24", "squeeze")), lambda g, c: 0 if c else {"quick": 1, "medium": 2, "strong": 3}.get(g, 0)
    old = [q for q in me["open"] if q is not skip and q["d"] == d and abs(price - q["entry"]) < (1 if brk(q["id"]) == brk(key) else .5) * min(risk, q["risk"])]
    top = max(old, key=lambda q: lv(q["grade"], q.get("ct")), default=None)
    return top, bool(top) and lv(grade, ct) <= lv(top["grade"], top.get("ct"))


def plan_changes(st, plans, now, say, dup=()):
    """يقارن الخطط ويه الفحص السابق: ينطي الملغية والجديدة. dup = خطط تكرر صفقة مفتوحة، بلا إشعار."""
    old, new = st.get("plans"), {q["id"]: q for q in plans if q["ready"]}
    if old is not None:
        for k, name in old.items():
            if k not in new:
                q = next((q for q in plans if q["id"] == k), None)
                why = q["why"] if q and q["why"] and q["side"] in name else "الاتجاه العام تغيّر"
                st["changes"].append({"t": now, "kind": "del", "text": f"{name}: {why}"})
                was_near = now - st["near"].pop(k, 0) < 43200 and k not in st.get("dup", ())
                say.append(f"{'PUSH' if was_near else 'INFO'}|❌ انلغت خطة {name}: {why}")
        for k, q in new.items():
            if k not in old:
                st["changes"].append({"t": now, "kind": "add", "text": f"{q['side']} {q['name']} ({TF(q['grade'])}، {kind(q)}) عند {p(q['level'])}"})
                loud = k not in dup and now - st["told"].get(k, 0) > 21600  # كل خطة جديدة، حتى الأكبر من الرصيد والضعيفة
                if loud:
                    st["told"][k] = now
                say.append(f"{'PUSH' if loud else 'INFO'}|➕ خطة جديدة {q['side']}، {TF(q['grade'])} ({kind(q)}): {q['name']}. تتفعل إذا {q['cond']}{'' if q['fit'] else '. ' + BIG}")
    st["plans"] = {k: f"{q['side']} {q['name']} ({TF(q['grade'])}{'، ' + kind(q) if q.get('ct') else ''})" for k, q in new.items()}
    st["changes"] = st["changes"][-12:]


GR = {"strong": "قوية", "medium": "متوسطة", "weak": "ضعيفة", "quick": "سريعة", "zone": "ضعيفة"}
TF = lambda gr: "فريم الربع" if gr in ("quick", "zone") else "فريم الساعة"  # الشمعة اللي تتفعل عليها الخطة
kind = lambda q: "عكس الاتجاه" if q.get("ct") else GR[q["grade"]]
RANK = ["strong", "medium", "quick", "zone", "weak"]
BIG = "⚠️ أكبر من رصيدك"
hold = lambda slot: S.QUICK_HOLD if slot in ("quick", "zone") else S.HOLD


def zones(x15, h4, live, d, n=S.Z["n"]):
    """مناطق فيها 3 قمم (d=1) فوق السعر أو 3 قيعان (d=-1) تحته، من الأقرب. نفس حساب قاعدة الرفض."""
    now, a, pv = int(x15.index[-1].timestamp()), float(x15.atr_z.iloc[-1]), S.pivots(h4)
    lv = live + d * np.arange(-2 * a, 6 * a, .5)
    lv.sort()
    on, out = S.zone_count(pv, np.full(len(lv), now), lv, np.full(len(lv), a), d) >= n, []
    for v in lv[on]:
        if out and v - out[-1][1] <= 2:
            out[-1][1] = v
        else:
            out.append([v, v])
    pv, w = pv[(pv[:, 2] == d) & (pv[:, 0] >= now - S.Z["days"] * 86400) & (pv[:, 0] <= now)], S.Z["w"] * a
    out = [{"lo": round(u, 1), "hi": round(v, 1), "d": d, "points": [{"t": int(t) - S.Z["k"] * 14400, "p": round(q, 1)} for t, q, _ in pv if u - w <= q <= v + w]}
           for u, v in out if (v if d > 0 else -u) > d * live]
    return sorted(out, key=lambda z: abs((z["lo"] if d > 0 else z["hi"]) - live))[:2]


def zone_plan(x15, z, live, d, ct=False):
    """خطة الرفض من أقرب منطقة ويه الاتجاه."""
    word, risk = "قمم" if d < 0 else "قيعان", S.ZONES["zone"][1] * float(x15.atr4.iloc[-1])
    # القاعدة تحتاج شمعة أوطى (أو أعلى) سعر بـ12 شمعة داخل المنطقة، فإذا السعر دخلها من الجهة الثانية ما تتفعل
    edge = x15.high.iloc[-11:].max() if d < 0 else x15.low.iloc[-11:].min()
    near, z = bool(z), next((q for q in z if (edge <= q["hi"] if d < 0 else edge >= q["lo"])), None)
    r, bad = x15.iloc[-1], None
    if ct and z:  # عكس الاتجاه: ما تنعرض إلا إذا الاتجاه القصير قلب والمنطقة قريبة
        far = abs((max(z["lo"], live) if d < 0 else min(z["hi"], live)) - live) > S.SURE["near"] * r.atr_z
        bad = "الاتجاه القصير بعده مو وياها" if r.trend_h4 * d <= 0 or (live - r.e20h4) * d <= 0 else "المنطقة بعيدة" if far else None
        z = None if bad else z
    lvl = live if z is None else max(z["lo"], live) if d < 0 else min(z["hi"], live)
    return {"id": "zone", "name": f"رفض من منطقة {word}", "side": DN if d < 0 else UP, "d": d, "grade": "zone", "level": round(lvl, 1),
            "cond": z and f"السعر {'يصعد' if d < 0 else 'ينزل'} لمنطقة {p(z['lo'])} - {p(z['hi'])} ({'أعلى' if d < 0 else 'أوطى'} سعر بـ3 ساعات) وتسكّر شمعة ربع ساعة {'حمرة' if d < 0 else 'خضرة'} {'بربعها' if ct else 'بنصها'} {'الأسفل' if d < 0 else 'الأعلى'}"
            + (f" و{'تحت' if d < 0 else 'فوگ'} {p(float(r.e20h4))}" if ct else ""),
            "stop": round(lvl - d * risk, 1), "risk": round(risk, 1),
            "ready": z is not None, "why": None if z else bad or f"السعر دخل المنطقة من {'فوگ' if d < 0 else 'جوّه'}" if near else f"ماكو منطقة {word} قريبة", "dist": round(lvl - live, 1)}


def periods(g):
    """قمة وقاع الأسبوع والشهر، الحالي والسابق. اليوم يبدي 5:00 م بتوقيت نيويورك."""
    t = (g.index - pd.Timedelta("1min")).tz_convert("America/New_York").tz_localize(None) + pd.Timedelta("7h")
    out = []
    for name, f in (("الأسبوع", "W"), ("الشهر", "M")):
        q = g.groupby(t.to_period(f)).agg({"high": "max", "low": "min"})
        out += [{"name": f"{name} {w}", "hi": round(float(q.high.iloc[i]), 1), "lo": round(float(q.low.iloc[i]), 1)} for w, i in (("الحالي", -1), ("السابق", -2))]
    return out


def follow(tr, b5, hours):
    """يمشّي صفقة على شموع 5 دقايق الجديدة، ويسكّرها إذا خلص وقتها."""
    ev = {}
    for t, q in b5[b5.index > pd.Timestamp(tr["seen"], unit="s", tz="UTC")].iterrows():
        tr["seen"] = int(t.timestamp())
        ev.update(dict(S.step(tr, q.high, q.low)))
        if not tr.get("done") and tr["seen"] - tr["t"] > hours * 3600:
            g = (q.close - tr["entry"]) * tr["d"] / tr["risk"]
            tr["R"] = .5 * S.PARTIAL + .5 * g if tr["half"] else g
            tr["done"], tr["stop"] = True, float(q.close)
        if tr.get("done"):
            break
    return ev


def follow_mine(me, b5, say):
    """كل إشارة انرسلت، تناسب حجم الحساب أو أكبر منه (fit): تنغلق كلها وتنشال من المتابعة أول ما توصل الهدف الأول أو الستوب."""
    for tr in list(me["open"]):
        out = why = None
        for t, q in b5[b5.index > pd.Timestamp(tr["seen"], unit="s", tz="UTC")].iterrows():
            tr["seen"] = int(t.timestamp())
            out = S.full_step(tr, float(q.open), float(q.high), float(q.low))
            if out is None and tr["seen"] - tr["t"] > hold(tr["grade"]) * 3600:
                out, why = float(q.close), "خلص وقتها"
            if out is not None:
                break
        if out is None:
            continue
        g = (out - tr["entry"]) * tr["d"]
        why = why or ("وصلت الهدف الأول" if out == tr["target"] else "انضرب الستوب")
        say.append(f"PUSH|{'✅' if g > 0 else '🛑'} انغلقت: {UP if tr['d'] > 0 else DN} الذهب من {p(tr['entry'])}، {TF(tr['grade'])}. {why} عند {p(out)}، "
                   f"{'ربح' if g > 0 else 'خسارة'} حوالي {p(abs(g))}$ بلوت 0.01.{'' if why == 'انضرب الستوب' else ' سكّرها إذا بعدها مفتوحة عندك'}")
        me["log"].append({k: tr[k] for k in ("t", "id", "d", "grade", "entry", "risk", "count")} | {"ct": tr.get("ct", False), "fit": tr.get("fit", True), "exit": round(out, 1), "usd": round(g - .00012 * tr["entry"], 2), "end": tr["seen"]})
        me["open"].remove(tr)


def council_watch(st, b15, g, b5, live, now, extra, say):
    """مجلس المؤشرات (council.py): تصويت كل فريم للوحة، وإشارة شراء لما يتفقون واليومي وياهم. الخروج بالستوب، أو لما التصويت ينقلب."""
    me = st.setdefault("council", {"open": {}, "log": [], "last": {}})
    h4, d1 = F.resample(g, "4h"), F.resample(g, "1D")
    votes = {"15min": K.states(b15), "1h": K.states(g), "4h": K.states(h4[h4.index <= g.index[-1]]), "1D": K.states(d1[d1.index <= g.index[-1]])}
    up = lambda q: int((q > 0).sum())
    for tf, b, name, wait in (("15min", b15, "فريم الربع", 2700), ("1h", g, "فريم الساعة", 7200)):
        v, tr, last = votes[tf].mean(axis=1), me["open"].get(tf), me["last"].get(tf)
        me["last"][tf] = int(b.index[-1].timestamp())
        if tr:
            since = pd.Timestamp(tr["t"], unit="s", tz="UTC")
            flip = v.index[(v.index > since) & (v < 0)]
            flip, end = int(flip[0].timestamp()) if len(flip) else None, tr["t"] + K.RULE["hold"][tf] * 3600
            out = why = None
            for t, q in b5[b5.index > pd.Timestamp(tr["seen"], unit="s", tz="UTC")].iterrows():
                ts = int(t.timestamp())
                if q.low <= tr["stop"]:
                    out, why = min(float(q.open), tr["stop"]), "انضرب الستوب"
                elif flip and ts >= flip:
                    out, why = float(q.close), "المجلس انقلب"
                elif ts >= end:
                    out, why = float(q.close), "خلص وقتها"
                tr["seen"] = ts
                if out is not None:
                    break
            if out is not None:
                usd = out - tr["entry"]
                say.append(f"{'PUSH' if tr.get('sent', tr['fit']) else 'INFO'}|🏛️ {'✅' if usd > 0 else '🛑'} شراء المجلس من {p(tr['entry'])}، {name}: {why} عند {p(out)}، "
                           f"{'ربح' if usd > 0 else 'خسارة'} حوالي {p(abs(usd))}$ بلوت 0.01.{'' if why == 'انضرب الستوب' else ' سكّرها إذا بعدها مفتوحة'}")
                me["log"].append({"t": tr["t"], "tf": tf, "entry": tr["entry"], "risk": tr["risk"], "exit": round(out, 1), "usd": round(usd - K.COST * tr["entry"], 2), "why": why, "end": tr["seen"]})
                del me["open"][tf]
        on = K.entries(v, F.on(votes["1D"].mean(axis=1), b.index).fillna(0))
        for i in np.nonzero(on & (b.index.as_unit("s").asi8 > last))[0][-1:] if last else []:
            ts, risk = int(b.index[i].timestamp()), round(K.RULE["stop"] * float(F.atr(b).iloc[i]), 1)
            late = live - float(b.close.iloc[i])
            if tf in me["open"] or v.iloc[-1] < 0:
                continue
            if now - ts > wait or not -.8 * risk < late < .5 * risk:
                say.append(f"INFO|إشارة شراء المجلس، {name}، من شمعة {clock(ts)} فاتت. لا تلحقها")
                continue
            fit = S.fits(risk, live)
            me["open"][tf] = dict(t=now, seen=now, entry=round(live, 1), risk=risk, stop=round(live - risk, 1), fit=fit, sent=True)
            say.append(f"PUSH|🏛️ إشارة شراء من المجلس، {name}: {up(votes[tf].iloc[i])} من {len(votes[tf].columns)} مؤشر متفقين. دخول {p(live)}، ستوب {p(live - risk)} "
                       f"(تخسر {p(risk)}$ بلوت 0.01). ماكو هدف، يوصلك وقت الخروج.{'' if fit else ' ' + BIG + '.'}{extra}")
    try:
        test = json.load(open(os.path.join(HERE, "council.json")))
    except FileNotFoundError:
        test = None
    return {"names": list(votes["1h"].columns), "tf": [{"name": n, "seats": votes[k].iloc[-1].astype(int).tolist(), "t": int(votes[k].index[-1].timestamp())}
                                                       for k, n in (("15min", "ربع ساعة"), ("1h", "ساعة"), ("4h", "4 ساعات"), ("1D", "يومي"))],
            "need": math.ceil(12 * (1 + K.RULE["agree"]) - 1e-9), "day": math.ceil(12 * (1 + K.RULE["daily"]) - 1e-9),
            "open": me["open"], "log": me["log"][-20:], "test": test and {k: {a: v[a] for a in ("n", "avgR", "win", "pf", "dd", "streak")} for k, v in test.items()}}


def wave_watch(st, b15, g, b5, live, now, extra, say):
    """صيّاد الموجات (wave.py): البوابة اليومية، والدخول بكسر مدى 100 شمعة ربع، والستوب المتحرك."""
    me = st.setdefault("wave", {"open": None, "log": [], "last": 0, "dir": None})
    g_ = V.gate(g)
    d, tr = int(g_.dir.iloc[-1]), me["open"]
    s, hi, lo = V.breaks(b15)
    if me["dir"] is not None and d != me["dir"]:
        say.append("PUSH|🌊 صيّاد الموجات: " + (f"البوابة انفتحت لل{UP if d > 0 else DN}، الشروط الأربعة اتفقت" if d else "البوابة تسكّرت، ماكو دخول جديد منه") + ("" if not tr else ". الصفقة المفتوحة تبقى على ستوبها"))
    me["dir"] = d
    if tr:
        side, out = UP if tr["d"] > 0 else DN, None
        for t, q in b5[b5.index > pd.Timestamp(tr["seen"], unit="s", tz="UTC")].iterrows():
            tr["seen"] = int(t.timestamp())
            out = V.step(tr, float(q.open), float(q.high), float(q.low), tr["seen"])
            if out is not None:
                break
        lock = (tr["stop"] - tr["entry"]) * tr["d"]
        if out is not None:
            usd = (out - tr["entry"]) * tr["d"]
            say.append(f"{'PUSH' if tr.get('sent', tr['fit']) else 'INFO'}|🌊 {'✅' if usd > 0 else '🛑'} خلصت موجة ال{side} من {p(tr['entry'])}: طلعت عند {p(out)}، {'ربح' if usd > 0 else 'خسارة'} حوالي {p(abs(usd))}$ بلوت 0.01")
            me["log"].append({k: tr[k] for k in ("t", "d", "entry", "risk")} | {"exit": round(out, 1), "usd": round(usd, 1), "end": tr["seen"]})
            me["open"] = tr = None
        elif lock - tr["told"] >= tr["risk"] - 1e-9:
            tr["told"] = lock
            say.append(f"{'PUSH' if tr.get('sent', tr['fit']) else 'INFO'}|🌊 حرّك ستوب موجة ال{side} (من {p(tr['entry'])}) لـ {p(tr['stop'])}. " + (f"هسه ربح {p(lock)}$ مضمون بلوت 0.01 إذا ما صارت فجوة" if lock > 0 else f"صار أقصى خسارة {p(-lock)}$ بلوت 0.01"))
    last, me["last"] = me["last"], int(b15.index[-1].timestamp())
    for i in np.nonzero((s.to_numpy() == d) & (d != 0) & (b15.index.as_unit("s").asi8 > last))[0][-1:] if last and not tr else []:
        ts, risk = int(b15.index[i].timestamp()), round(V.RULE["stop"] * float(F.atr(b15).iloc[i]), 1)
        late, ny = (live - float(b15.close.iloc[i])) * d, pd.Timestamp(now, unit="s", tz="America/New_York").hour
        if now - ts > 2700 or not -.8 * risk < late < .5 * risk or ny in (17, 18):
            say.append(f"INFO|إشارة صيّاد الموجات من شمعة {clock(ts)} فاتت، يا متأخرة يا السوق توه فاتح. لا تلحقها")
            continue
        fit, side = S.fits(risk, live), UP if d > 0 else DN
        me["open"] = tr = dict(t=now, seen=now, d=d, entry=round(live, 1), risk=risk, stop=round(live - d * risk, 1), best=0., told=-risk, fit=fit, sent=True)
        say.append(f"PUSH|🌊 إشارة {side}، صيّاد الموجات، فريم الربع: دخول {p(live)}، ستوب {p(tr['stop'])} (تخسر {p(risk)}$ بلوت 0.01). ماكو هدف، يوصلك وين تحرّك الستوب.{'' if fit else ' ' + BIG + '.'}{extra}")
    level = float((lo if d < 0 else hi).iloc[-1])
    try:
        test = json.load(open(os.path.join(HERE, "wave.json")))
    except FileNotFoundError:
        test = None
    return {"dir": d, "gates": [{"name": n, "v": int(g_[k].iloc[-1])} for n, k in zip(V.GATES, ("vote", "e200", "m60", "m250"))], "level": round(level, 1) if d else None,
            "hi": round(float(hi.iloc[-1]), 1), "lo": round(float(lo.iloc[-1]), 1), "risk": round(V.RULE["stop"] * float(F.atr(b15).iloc[-1]), 1), "open": tr, "log": me["log"][-20:], "test": test}


TH = ("أول", "ثاني", "ثالث")
goal_list = lambda q: " / ".join(f"{p(g['p'])} ({g['pct']}%)" for g in q["goals"])


def brief(st, plans, now, live, say, bar=None):
    """رسالة التليگرام: إشارة بأرقامها، أو "لا توجد إشارة" ويه السعر واللي ننتظره. bar = شمعة ساعة سكّرت هسه: كل الخطط، والجديدة عليها 🆕."""
    o, dot = [], lambda d: f"{'🟢' if d > 0 else '🔴'} إشارة {UP if d > 0 else DN}"
    fired = [q for q in st["mine"]["open"] if q["t"] == now]
    for tr in fired:
        o += [f"{'✅ تأكدت أكثر: ' + (UP if tr['d'] > 0 else DN) if tr.get('sure') else dot(tr['d'])} ({kind(tr)}، {TF(tr['grade'])})", f"دخول: {p(tr['entry'])}", f"ستوب: {p(tr['stop'])}"]
        o += [f"هدف {n}: {p(g['p'])}، يوصل {g['pct']}% ({g['why']})" for n, g in zip(TH, tr["goals"])]
        o += [f"لوت 0.01: تخسر {p(tr['risk'])}$، تربح {' / '.join(p(abs(g['p'] - tr['entry'])) for g in tr['goals'])}$"]
        o += ["⚠️ أكبر من رصيدك"] * (not tr["fit"]) + ["⚠️ عكس الاتجاه، اطلع بالهدف الأول" if tr.get("ct") else "⚠️ ضعيفة، الأحسن تعبرها"] * (tr["grade"] in ("weak", "zone") or bool(tr.get("ct"))) + [tr["vs"]] * bool(tr.get("vs"))
        old = [q for q in st["mine"]["open"] if q["d"] == tr["d"] and q["t"] < now]
        if tr.get("sure"):
            o += [f"🔁 نفس صفقتك المفتوحة ({tr['sure']}). إذا أنت داخل بيها، لا تدخل مرة ثانية"]
        elif old:
            o += [f"🔁 نفس اتجاه صفقتك المفتوحة ({UP if tr['d'] > 0 else DN} من {p(old[-1]['entry'])}). إذا أنت داخل بيها، لا تدخل هاي"]
        o += [""]
    big = [("المجلس، " + ("فريم الربع" if k == "15min" else "فريم الساعة"), q | {"d": 1}) for k, q in st["council"]["open"].items()]
    big += [("صيّاد الموجات، فريم الربع", st["wave"]["open"])] if st["wave"]["open"] else []
    for name, tr in [q for q in big if q[1]["t"] == now]:
        o += [f"{dot(tr['d'])} ({name})", f"دخول: {p(tr['entry'])}", f"ستوب: {p(tr['stop'])}", "هدف: مفتوح، يوصلك وقت الخروج", f"لوت 0.01: تخسر {p(tr['risk'])}$"]
        o += ["⚠️ أكبر من رصيدك"] * (not tr["fit"]) + [""]
    new = bool(o)
    note = [v[5:] for v in say if v.startswith("PUSH|") and not v.startswith(("PUSH|🔔", "PUSH|👀", "PUSH|➕", "PUSH|🏛️ إشارة", "PUSH|🌊 إشارة"))]
    o = [v for q in note for v in (q, "")] + o
    mark = lambda q: "، عكس الاتجاه" if q.get("ct") else "، ضعيفة" if q["grade"] in ("weak", "zone") else ""
    brk = lambda q: q["id"].endswith(("break24", "squeeze"))
    known, near = st.get("hour"), sorted(plans, key=lambda q: abs(q["dist"]))
    fresh = {q["id"] for q in plans if known is not None and q["id"] not in known}

    def row(q):
        what = f"كسر {p(q['level'])}" if brk(q) else f"رفض عند {p(q['level'])}"
        return (f"{'🆕' if q['id'] in fresh else '•'} {q['side']} {what} ({TF(q['grade'])}{mark(q)}): ستوب {p(q['stop'])}، أهداف {goal_list(q)}"
                f"{'' if q['fit'] else f' ⚠️ أكبر من رصيدك، تخسر {p(q["risk"])}$'}")
    gone = [f"❌ انلغت: {v}" for k, v in (known or {}).items() if k not in st["plans"] and k not in st.get("dup", ())] if bar else []
    if new:
        return o + [row(q) for q in near if q["id"] in fresh] + gone if fresh or gone else o[:-1]
    o += ["⚪ لا توجد إشارة" + " جديدة" * bool(st["mine"]["open"]), f"السعر: {p(live)}"]
    if bar:
        o += [f"📋 الخطط بعد إغلاق ساعة {clock(bar)}:"] + [row(q) for q in near] + gone
    wait = []
    for f in (lambda q: brk(q) and not q.get("ct"), lambda q: not brk(q) and not q.get("ct"), lambda q: q.get("ct")):
        q = min((q for q in plans if f(q)), key=lambda q: abs(q["dist"]), default=None)
        if q and brk(q):
            wait.append(f"• كسر {p(q['level'])} لل{q['side']} (إغلاق شمعة {TF(q['grade'])[5:]} {'تحته' if q['d'] < 0 else 'فوگه'}{mark(q)})")
        elif q:
            wait.append(f"• شمعة رفض عند {p(q['level'])} لل{q['side']} ({TF(q['grade'])}{mark(q)})")
    o += (["بانتظار:"] * bool(wait) + wait + [row(q) for q in near if q["id"] in fresh]) if not bar else []
    for tr in st["mine"]["open"]:
        g = (live - tr["entry"]) * tr["d"]
        o.append(f"📌 {UP if tr['d'] > 0 else DN} مفتوحة من {p(tr['entry'])}: {'ربح' if g >= 0 else 'خسارة'} {p(abs(g))}$، ستوب {p(tr['stop'])}، هدف {p(tr['target'])}")
    return o


def cached(name, fn, age=3000):
    """مصادر بطيئة التغير (تقويم، أخبار، COT): نجيبها مرة بالساعة حتى ما نثقل على مواقعها."""
    f = os.path.join(HERE, "cache", name + ".pkl")
    try:
        if time.time() - os.path.getmtime(f) < age:
            return pd.read_pickle(f)
    except OSError:
        pass
    try:
        v = fn()
        os.makedirs(os.path.dirname(f), exist_ok=True)
        pd.to_pickle(v, f)
        return v
    except Exception:
        return pd.read_pickle(f) if os.path.exists(f) else None


def signature(st):
    """اللي يستاهل ينحفظ بالمستودع: الصفقات والسجل والخطط، مو العدادات اللي تتغير كل فحص."""
    trades = {k: {a: b for a, b in v.items() if a not in ("seen", "best")} for k, v in st["trades"].items()}
    me = st.get("mine", {"open": [], "log": []})
    trades["mine"] = [[(q["id"], q["t"]) for q in me["open"]], me["log"]]
    cn = st.get("council", {"open": {}, "log": []})
    trades["council"] = [sorted((k, v["t"]) for k, v in cn["open"].items()), cn["log"]]
    wv = st.get("wave", {"open": None, "log": []})
    trades["wave"] = [wv["open"] and [wv["open"]["t"], round(wv["open"]["stop"], 1)], wv["log"]]
    return json.dumps([trades, st["log"], st["regime"], st["near"], st.get("news_t"), st.get("plans")], sort_keys=True)


def main():
    now = int(time.time())
    live_file = STATE.replace("state.json", "state.live.json")  # يتحدث كل فحص ومو بالمستودع
    try:
        st = max((json.load(open(f)) for f in (STATE, live_file) if os.path.exists(f)), key=lambda q: q.get("saved", 0))
    except ValueError:
        st = {"carry": .41, "samples": [], "trades": {}, "log": [], "last_bar": 0, "near": {}, "regime": 0}
    before = signature(st)
    for k, v in (("changes", []), ("told", {}), ("last_q", 0), ("mine", {"open": [], "log": []})):
        st.setdefault(k, v)
    st.pop("trial", None), st["mine"].pop("again", None)  # عكس الاتجاه صار إشارات عادية بعلامتها من 29/12/2026
    is_open, nxt = market(now)
    if not is_open and "--force" not in sys.argv:
        print(f"CLOSED|السوق مسكّر، يفتح {day(nxt)} {clock(nxt)}")
        return
    say = []
    m = sources.fetch_all("1h", "730d")
    bad = [k for k, v in m.items() if isinstance(v, Exception)]
    if "gold" in bad:
        print(f"ERROR|ما وصلت بيانات الذهب: {m['gold']}")
        sys.exit(1)
    raw5 = sources.yahoo("GC=F", "5m", "5d")
    raw15 = sources.yahoo("GC=F", "15m", "30d")
    live, live_t = sources.spot()
    # معايرة فرق العقد عن الفوري من عينات الفحوصات السابقة (بيانات العقد متأخرة 10 دقايق)
    keep = []
    for t, s in st["samples"]:
        T = pd.Timestamp((t // 300 + 1) * 300, unit="s", tz="UTC")
        if T in raw5.index and raw5.index[-1] > T:
            st.setdefault("basis", []).append(round((float(raw5.close[T]) - s) / float(days_left([T])[0]), 4))
        elif now - t < 7200:
            keep.append([t, s])
    st["samples"] = keep + [[int(live_t), round(live, 2)]]
    st["basis"] = st.get("basis", [])[-48:]
    if len(st["basis"]) >= 6 and days_left([pd.Timestamp(now, unit="s", tz="UTC")])[0] > 5:
        st["carry"] = round(float(np.median(st["basis"])), 4)
    feeds, src = sources.gold_live(), {}
    if not isinstance(feeds[300][1], Exception) and abs(feeds[300][1][0][-1][3] - live) < 15:
        live = feeds[300][1][0][-1][3]  # سعر TradingView هسه

    def fresh(b, step):
        """TradingView أول، ويكمله Dukascopy، وإذا وگف الاثنين نبقى على Yahoo المتأخر."""
        d, tv = feeds[step]
        if isinstance(d, Exception):
            src[step] = "Yahoo"
            return b
        src[step] = "Dukascopy"
        try:
            if isinstance(tv, Exception):
                raise tv
            d, _ = overlay(d, *tv, step)
            src[step] = "TradingView"
        except Exception as e:
            print(f"قراءة TradingView فشلت بفريم {step // 60} دقيقة: {str(e)[:150]}")
        return pd.concat([b[b.index < d.index[0]], d])

    raw = m["gold"]
    lt = pd.Timestamp(raw.attrs["last_trade"], unit="s", tz="UTC")
    raw = raw[raw.index <= lt]  # الشموع المسكّرة بس
    g = gold_history(raw, st["carry"])
    b5, b15 = to_spot(raw5, st["carry"]), to_spot(raw15, st["carry"])
    b15 = b15[b15.index <= lt]
    yend, vol = int(raw5.index[-1].timestamp()), g.volume
    b5, b15, g = fresh(b5, 300), fresh(b15, 900), fresh(g, 3600)
    g["volume"] = vol.reindex(g.index)
    # إذا كل المصادر واگفة أكثر من نص ساعة والسوق مفتوح
    end5, blind = int(b5.index[-1].timestamp()), False
    stale = yend if now - yend > 3600 and not shut(now - 3600) else None  # Yahoo يخص الدولار والفوائد والباقي
    if now - end5 > 1800 and not shut(now - 1800):
        blind = True
        b5 = pd.concat([b5, pd.DataFrame([[live] * 4], [pd.Timestamp(now, unit="s", tz="UTC")], ["open", "high", "low", "close"])])  # على الأقل نفحص الستوب بالسعر الفوري
        if not st.get("blind"):
            say.append(f"PUSH|⚠️ شموع الذهب واگفة من {clock(end5)}. الرادار هسه يتابع الستوب بالسعر الفوري بس، وما يگدر يطلع إشارات جديدة. راقب منصتك")
    st["blind"] = blind
    T = g.index[-1]
    gap = live - float(b5.close.iloc[-1])
    if abs(gap) > 25:
        say.append(f"INFO|تنبيه بيانات: السعر الفوري يبعد {gap:+.1f}$ عن آخر شمعة، يا حركة سريعة يا خلل بالمصدر")
    m["gold"] = g
    bt = json.load(open(os.path.join(HERE, "backtest.json")))
    x, tech = S.frame(g)
    sg = S.signals(x, **S.LOOSE)
    x15 = S.frame15(b15[["open", "high", "low", "close"]], g)
    sg15 = S.signals(x15)[list(S.QUICK)]
    lv = targets.build(g, b15)
    r = x.iloc[-1]
    d = int(r.regime)
    if st["regime"] and d != st["regime"]:
        say.append(f"PUSH|⚠️ الاتجاه العام قلب {'صاعد' if d > 0 else 'نازل'}: السعر اليومي سكّر {'فوق' if d > 0 else 'تحت'} متوسط 100 يوم {p(r.e100d)}. هسه نبحث عن {UP if d > 0 else DN}")
    st["regime"] = d
    cal, news, cot = cached("cal", sources.calendar), cached("news", sources.news) or [], cached("cot", sources.cot, 21600)
    soon = [e for e in cal or [] if e["impact"] == "High" and -1800 < e["t"] - now < 5400]

    follow_mine(st["mine"], b5, say)
    # ---- سجل الرادار لكل الإشارات (نص عند الهدف الأول، وستوب متحرك). بدون إشعار، لأن الإشعارات بس للي يناسب حجم الحساب
    for slot, tr in list(st["trades"].items()):
        side = UP if tr["d"] > 0 else DN
        tag = f" ({TF(tr['grade'])}، {GR[tr['grade']]})"
        ev = follow(tr, b5, hold(slot))
        if tr.get("done"):
            usd = tr["R"] * tr["risk"]
            say.append(f"INFO|سجل الرادار: انتهت صفقة {side}{tag} من {p(tr['entry'])}: طلعت {p(tr['stop'])}، {'ربح' if usd > 0 else 'خسارة'} حوالي {p(abs(usd))}$ لكل 0.01 لوت")
            st["log"].append({k: tr[k] for k in ("t", "id", "d", "grade", "entry", "risk")} | {"exit": round(tr["stop"], 1), "R": round(tr["R"], 2), "end": tr["seen"]})
            del st["trades"][slot]
        elif "half" in ev:
            say.append(f"INFO|سجل الرادار: {side}{tag} وصل الهدف الأول {p(ev['half'])}")

    # ---- إشارات الشموع الجديدة: ساعة وبعدها ربع
    held, extra = st["trades"], ""
    if soon:
        extra += f" ⚠️ خبر قوي {clock(soon[0]['t'])}"
    if nxt - now < 4 * 3600:
        extra += f" ⚠️ السوق يسكّر {clock(nxt)}"

    seats = council_watch(st, b15, g, b5, live, now, extra, say)
    ups = [sum(v > 0 for v in q["seats"]) for q in seats["tf"]]
    wv = wave_watch(st, b15, g, b5, live, now, extra, say)
    figs = [q | {"tf": "فريم الساعة"} for q in shapes.recent(g[-1200:], 24)] + [q | {"tf": "فريم الربع"} for q in shapes.recent(b15[-1200:], 32)]

    def mine(X, t, hit, kinds, fast, wait, ct=False):
        """إشعار كل إشارة، وحدة لكل شمعة: غير الضعيفة أول، وبعدها اللي تناسب حجم الحساب. الأكبر من الحساب والضعيفة تنرسل بعلامتها وما تنحسب بسجل الرصيد."""
        me, ts = st["mine"], int(t.timestamp())
        better = lambda gr, fit, ct_: (not ct_, gr not in ("weak", "zone"), fit)
        ok = lambda h: S.fits(round(kinds[h[0]][1] * float(X.atr4[t]), 1), live)
        power = lambda h: fast or ("weak" if ct else S.grade(*h))
        for k, dd in sorted(hit, key=lambda h: better(power(h), ok(h), ct), reverse=True):
            gr, risk = power((k, dd)), round(kinds[k][1] * float(X.atr4[t]), 1)
            late, key = (live - float(X.close[t])) * dd, ("c_" if ct else "") + ("q_" if fast == "quick" else "") + k
            fit, weak, same = ok((k, dd)), gr in ("weak", "zone"), next((q for q in me["open"] if q["t"] == now), None)
            if now - ts > wait or late > risk or late < -.8 * risk:
                continue
            if same and better(gr, fit, ct) <= better(same["grade"], same["fit"], same.get("ct", False)):
                continue
            old, dup = repeats(me, key, dd, live, risk, gr, ct, same)
            if dup:  # نفس الإشارة وبلا تأكيد أقوى: ما تنرسل مرة ثانية
                say.append(f"INFO|إشارة مكررة ما انرسلت: {UP if dd > 0 else DN} {kinds[k][0]} ({TF(gr)})، نفس المفتوحة من {p(old['entry'])}")
                continue
            foe = next((q for q in me["open"] if q is not same and q["d"] == -dd), None)
            vs = f"🔀 عكس صفقتك المفتوحة ({DN if dd > 0 else UP} من {p(foe['entry'])}). إذا أنت داخل بيها، سكّرها أول أو لا تدخل هاي" if foe else ""
            if same:  # الأقوى بنفس الشمعة ياخذ مكان الضعيفة، حتى ما يوصل إشعارين
                me["open"].remove(same)
                say[:] = [v for v in say if not v.startswith("PUSH|🔔")]
            first = all(q["grade"] in ("weak", "zone") for q in me["open"])
            tr = dict(id=key, name=kinds[k][0], d=dd, grade=gr, t=now, seen=now, entry=round(live, 1), risk=risk, stop=round(live - dd * risk, 1),
                      goals=targets.goals(lv, now, live, dd, risk, gr, ct), fit=fit, ct=ct, vs=vs, count=fit and not weak and not ct and not any(q["count"] for q in me["open"]))
            tr["target"] = tr["goals"][0]["p"]  # المتابعة تخلص بالهدف الأول
            goal = f"دخول {p(live)}، ستوب {p(tr['stop'])}، أهداف {goal_list(tr)}"
            me["open"].append(tr)
            if old:  # نفس الإشارة بس تأكدت أكثر
                tr["sure"] = f"{UP if dd > 0 else DN} من {p(old['entry'])}، {kind(old)}"
                say.append(f"PUSH|🔔 نفس إشارة ال{UP if dd > 0 else DN} من {p(old['entry'])} تأكدت أكثر، {TF(gr)} ({kind(tr)}). إذا أنت داخل، لا تدخل مرة ثانية. "
                           f"دخول {p(live)}، ستوب {p(tr['stop'])}، أهداف {' / '.join(p(g['p']) for g in tr['goals'])}.{'' if fit else ' ' + BIG + '.'}")
                return
            note = f" 🔀 عكس {DN if dd > 0 else UP} مفتوحة من {p(foe['entry'])}، سكّرها أول." if foe else " اطلع بالأول." if ct else " الأحسن تعبرها." if weak else "" if first else " إذا السابقة بعدها مفتوحة، لا تدخل."
            if dd > 0 and not ct and not fast and ups[1] >= 22 and ups[3] >= seats["day"]:
                note += f" المجلس موافق ({ups[1]} من 24)."
            say.append(f"PUSH|🔔 إشارة {UP if dd > 0 else DN} {'تناسب رصيدك، ' if fit else ''}{TF(gr)} ({kind(tr)}): {goal}. "
                       f"تخسر {p(risk)}$ أو تربح {p(abs(tr['goals'][0]['p'] - live))}$ بالأول.{'' if fit else ' ' + BIG + '.'}{note}{extra}")
            return

    def signal(X, G, last, kinds, fast=None, ct=False):
        quick = fast is not None
        for t in G.index[G.index.as_unit("s").asi8 > last][-3:] if last else []:
            ts = int(t.timestamp())
            hit = sorted(((k, int(v)) for k, v in G.loc[t].items() if v), key=lambda h: 0 if quick else RANK.index(S.grade(*h)))
            if not hit:
                continue
            wait = 2700 if quick else 7200
            mine(X, t, hit, kinds, fast, wait, ct)
            if ct:  # سجل الرادار بس لإشارات ويه الاتجاه
                continue
            k, dd = hit[0]
            name, gr = kinds[k][0], fast if quick else S.grade(k, dd)
            side, risk = UP if dd > 0 else DN, kinds[k][1] * float(X.atr4[t])
            mains = [q for n, q in held.items() if n.startswith("main")]
            if quick:
                slot = fast if fast not in held else None
            elif gr == "weak":
                slot = "weak" if not mains and "weak" not in held else None
            else:
                slot = next((n for n in ("main", "main2") if n not in held), None) if all(q["id"] != k for q in mains) else None
            fr = "ربع ساعة" if quick else "ساعة"
            if not slot:
                say.append(f"INFO|تأكيد إضافي: {side} {name} (شمعة {fr} {clock(ts)})، وأكو صفقة مفتوحة من نفس النوع")
                continue
            late = (live - float(X.close[t])) * dd
            if now - ts > wait or late > risk or late < -.8 * risk:
                say.append(f"INFO|إشارة {side} ({name}) من شمعة {clock(ts)} فاتت. لا تلحقها")
                continue
            held[slot] = tr = dict(id=k, name=name, d=dd, grade=gr, t=now, seen=now, entry=round(live, 1), risk=round(risk, 1),
                                   stop=round(live - dd * risk, 1), best=0., half=False)

    bar = int(T.timestamp()) if st["last_bar"] and int(T.timestamp()) > st["last_bar"] else None  # شمعة ساعة سكّرت من آخر فحص
    signal(x, sg, st["last_bar"], S.SETUPS)
    signal(x15, sg15, st["last_q"], S.QUICK, "quick")
    signal(x15, S.zone_signals(x15), st["last_q"], S.ZONES, "zone")
    signal(x15, S.against(x15), st["last_q"], S.ZONES, "zone", ct=True)  # عكس الاتجاه: المؤكدة بس
    st["last_bar"], st["last_q"] = int(T.timestamp()), int(b15.index[-1].timestamp())

    h4z = F.resample(g, "4h")
    zn = {k: zones(x15, h4z[h4z.index <= T], live, k) for k in (1, -1)}
    plans = make_plans(x, live, d) + make_plans(x15, live, d, True) + [zone_plan(x15, zn[-d], live, d)]
    plans.append(zone_plan(x15, zones(x15, h4z[h4z.index <= T], live, d, S.SURE["n"]), live, -d, True) | {"ct": True, "id": "c_zone"})
    for q in plans:
        q["fit"], q["goals"] = S.fits(q["risk"], live), targets.goals(lv, now, q["level"], q["d"], q["risk"], q["grade"], q.get("ct", False))
    busy = {q["id"] for q in plans if repeats(st["mine"], q["id"], q["d"], q["level"], q["risk"], q["grade"], q.get("ct", False))[1]}  # تفعيلها يكرر صفقة مفتوحة
    st["dup"] = sorted(busy | {t["id"] for t in st["mine"]["open"]})  # إلغاؤها مو خبر: مكررة أو صفقتها مفتوحة
    plan_changes(st, plans, now, say, busy)
    plans = [q for q in plans if q["ready"] and q["id"] not in busy]  # الملغية والمكررة تنشال من اللوحة
    for a, b in [(c + "break24", c + "squeeze") for c in ("", "q_")]:  # نفس المستوى لقاعدتين = خطة وحدة بتأكيدين
        a, b = (next((q for q in plans if q["id"] == k), None) for k in (a, b))
        if a and b and a["level"] == b["level"]:
            a["name"] += " + انضغاط"
            plans.remove(b)
    plans.sort(key=lambda q: (q.get("ct", False), not q["fit"], RANK.index(q["grade"]), abs(q["dist"])))
    # تنبيه القرب: مرة وحدة كل 12 ساعة لكل خطة ساعة
    for q in plans:
        if q["grade"] in ("strong", "medium") and abs(q["dist"]) < max(8, .2 * r.atr4) and now - st["near"].get(q["id"], 0) > 43200:
            st["near"][q["id"]] = now
            say.append(f"PUSH|👀 استعد: الذهب {p(live)} قريب من خطة {q['side']}، {TF(q['grade'])} ({q['name']}). تتفعل إذا {q['cond']}{'' if q['fit'] else '. ⚠️ أكبر من رصيدك'}")
            break
    if soon and st.get("news_t") != soon[0]["t"] and soon[0]["t"] > now:
        st["news_t"] = soon[0]["t"]
        say.append(f"PUSH|📰 خبر أمريكي قوي {clock(soon[0]['t'])}: {soon[0]['title']}. لا تدخل صفقة جديدة قبله بنص ساعة")

    # ---- وجوه السوق
    dv = F.drivers({k: v for k, v in m.items() if not isinstance(v, Exception)}, g.index, cot) if not set(bad) - {"platinum"} else pd.DataFrame(np.nan, g.index, ["x"])
    D = lambda k: dv[k].iloc[-1] if k in dv else None
    chg = lambda k: pct24(m[k].close, T) if k not in bad else np.nan
    tt = tech.iloc[-1]
    h4, d1 = F.resample(g, "4h"), F.resample(g, "1D")
    h4, d1 = h4[h4.index <= T], d1[d1.index <= T]
    t15 = F.sq((F.ema(b15.close, 20) - F.ema(b15.close, 50)) / F.atr(b15)).iloc[-1]
    word = lambda v: "صاعد" if v > .25 else "نازل" if v < -.25 else "بالنص"
    rs4, rsd, ax = F.rsi(h4.close).iloc[-1], F.rsi(d1.close).iloc[-1], F.adx(h4)[0].iloc[-1]
    mv = lambda k, n=2: f"{chg(k):+.{n}f}% بآخر 24 ساعة"
    last = lambda k: float(m[k].close.iloc[-1]) if k not in bad else np.nan
    lenses = [
        lens("الاتجاه", [item("الاتجاه العام", d, f"السعر {'فوق' if d > 0 else 'تحت'} متوسط 100 يوم ({p(r.e100d)})"),
                         item("يومي", tt.trend_d1, word(tt.trend_d1)), item("4 ساعات", tt.trend_h4, word(tt.trend_h4)),
                         item("ساعة", tt.trend_h1, word(tt.trend_h1)), item("ربع ساعة", t15, word(t15))], "وين ماشي السعر على كل فريم"),
        lens("الزخم", [item("RSI أربع ساعات", F.sq((rs4 - 50) / 15), f"{rs4:.0f}"), item("RSI يومي", F.sq((rsd - 50) / 15), f"{rsd:.0f}"),
                       item("MACD أربع ساعات", tt.macd_h4, "يتحسن" if tt.macd_h4 > 0 else "يضعف"),
                       item("ADX قوة الاتجاه", tt.adx_h4, f"{ax:.0f} ({'قوي' if ax > 25 else 'ضعيف'})")], "الحركة تتسارع لو تتعب"),
        lens("الدولار والفوائد", [item("مؤشر الدولار", D("dollar"), f"{last('dxy'):.2f}، {mv('dxy')}"),
                                  item("عائد 10 سنوات", D("yield10"), f"{last('us10y'):.2f}%"), item("عائد 5 سنوات", D("yield5"), f"{last('us5y'):.2f}%"),
                                  item("العائد الحقيقي", D("real_yield"), "ينزل" if (D("real_yield") or 0) > 0 else "يصعد"),
                                  item("الين", D("yen"), f"{last('usdjpy'):.1f}، {mv('usdjpy')}")], "أكبر ضغط على الذهب: دولار وفوائد أعلى يعني ذهب أضعف"),
        lens("أسواق قريبة", [item("الفضة", D("silver"), mv("silver")), item("شركات التعدين", D("miners_lead"), "تسبق الذهب" if (D("miners_lead") or 0) > 0 else "أضعف من الذهب"),
                             item("مؤشر الخوف VIX", D("fear"), f"{last('vix'):.1f}"), item("النفط", D("oil"), mv("oil"))], "الفضة والتعدين يأكدون حركة الذهب أو يكذبوها"),
        lens("السيولة", [item("متوسط الأسبوع VWAP", tt.vwap_week, "السعر فوگه" if tt.vwap_week > 0 else "السعر جوّاه"),
                         item("تدفق الحجم", tt.volume_flow, "شراء أكثر" if tt.volume_flow > 0 else "بيع أكثر")]
             + ([item("الصناديق الكبيرة COT", F.sq(cot.net.diff(4).iloc[-1] / cot.net.diff(4).std()), f"صافي شراء {cot.net.iloc[-1] / 1000:.0f} ألف عقد")] if cot is not None else []), "منو ديدخل ومنو ديطلع"),
    ]
    c1 = g[-130:]
    past = [e for e in cal or [] if e["t"] > now - 3600 and e["impact"] in ("High", "Medium", "Holiday")]
    try:
        notes = json.load(open(os.path.join(HERE, "notes.json")))
    except FileNotFoundError:
        notes = None
    fc = forecast(x, bt)
    for q in plans:  # خارج المدى المتوقع لـ12 ساعة = بعيدة
        q["far"] = not fc["lo"] <= q["level"] <= fc["hi"]
    data = {
        "now": now, "price": round(live, 1), "chg24": round(live - float(g.close[:T - pd.Timedelta("24h")].iloc[-1]), 1), "bar": int(T.timestamp()),
        "regime": d, "e100": round(float(r.e100d), 1), "atr4": round(float(r.atr4), 1), "sqz": bool(r.sqz > 0), "bw": round(float(r.bw_pct) * 100),
        "candles": [[int(t.timestamp())] + [round(float(v), 1) for v in q] for t, q in zip(c1.index, c1[["open", "high", "low", "close"]].to_numpy())],
        "forecast": fc, "plans": plans, "levels": {str(k): sorted({(round(float(v), 1), w, n) for v, w, n in targets.levels(lv, now, live, k) if abs(v - live) < 5 * r.atr4}) for k in (1, -1)}, "curve": targets.CURVE, "zones": zn[1] + zn[-1], "periods": periods(g), "counter": targets.COUNTER, "changes": st["changes"][::-1], "trades": st["trades"], "bal": S.BAL, "mine": st["mine"], "council": seats, "wave": wv, "shapes": figs[:14], "log": st["log"][-30:], "lenses": lenses,
        "why": attribution(g, m, T, live) if not {"dxy", "us10y", "spx", "oil"} & set(bad) else None,
        "calendar": past[:8] if cal is not None else None, "news": news[:6], "notes": notes, "market": {"closes": nxt}, "stale": stale, "src": src[900],
        "test": {k: bt[k] for k in ("from", "to", "per_week", "quick_week", "weak_week", "all", "buy", "sell", "weak_sell", "quick", "both", "years", "against", "zone_buy", "zone_sell", "small")}, "missing": bad,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    clean = lambda o: {k: clean(v) for k, v in o.items()} if isinstance(o, dict) else [clean(v) for v in o] if isinstance(o, list) else None if isinstance(o, float) and not math.isfinite(o) else o
    json.dump(clean(data), open(OUT, "w"), ensure_ascii=False, separators=(",", ":"), default=float)
    msg = brief(st, plans, now, live, say, bar)
    if bar or "hour" not in st:
        st["hour"] = dict(st["plans"])  # حتى نعرف شنو الجديد والملغي بالساعة الجاية
    st["saved"], changed = now, signature(st) != before or not os.path.exists(STATE)
    for f in [live_file] + [STATE] * changed:
        json.dump(st, open(f, "w"), ensure_ascii=False, indent=1, default=float)
    f = data["forecast"]
    print(f"{day(now)} {clock(now)} | الذهب {p(live)} ({data['chg24']:+.1f}$ بـ24 ساعة) | الاتجاه العام {'صاعد' if d > 0 else 'نازل'} | مدى متوقع 12س {p(f['lo'])}-{p(f['hi'])} | شمعة {clock(data['bar'])} | المصدر {src[900]} لحد {clock(b15.index[-1].timestamp())}")
    c15 = b15.iloc[-1]
    print(f"شمعة الربع {clock(b15.index[-1].timestamp())}: {'خضرة' if c15.close > c15.open else 'حمرة'}، فتح {p(c15.open)}، أعلى {p(c15.high)}، أوطى {p(c15.low)}، إغلاق {p(c15.close)} | أعلى وأوطى آخر 6 ساعات {p(b15.high[-24:].max())} / {p(b15.low[-24:].min())} | RSI ربع {F.rsi(b15.close).iloc[-1]:.0f}، ساعة {F.rsi(g.close).iloc[-1]:.0f}")
    print("وجوه: " + "، ".join(f"{q['title']} {q['v']:+.2f}" for q in lenses if q["v"] is not None))
    ok = sum(q["v"] == (wv["dir"] or np.sign(sum(z["v"] for z in wv["gates"]))) for q in wv["gates"])
    if wv["open"]:
        q = wv["open"]
        print(f"صيّاد الموجات: {UP if q['d'] > 0 else DN} مفتوحة من {p(q['entry'])}، ستوب {p(q['stop'])}، هسه {p((live - q['entry']) * q['d'])}$ بلوت 0.01")
    elif wv["dir"]:
        print(f"صيّاد الموجات: البوابة مفتوحة لل{UP if wv['dir'] > 0 else DN}. يدخل إذا شمعة ربع سكّرت {'فوق' if wv['dir'] > 0 else 'تحت'} {p(wv['level'])} (يبعد {p(abs(wv['level'] - live))}$)، ستوبه حوالي {p(wv['risk'])}$ بلوت 0.01")
    else:
        print(f"صيّاد الموجات: البوابة مسكّرة، {ok} من 4 شروط متفقة")
    for q in figs[:4]:
        print(f"شكل: {q['name']} {q['tf']}، {'صعود' if q['d'] > 0 else 'نزول'}، اكتمل {clock(q['t'])} عند {p(q['at'])}{'، ويه الاتجاه الكبير' if q['d'] == wv['dir'] else ''}")
    print("المجلس (كم من 24 يگولون صعود): " + "، ".join(f"{q['name']} {sum(v > 0 for v in q['seats'])}" for q in seats["tf"]) + f". الشراء يحتاج {seats['need']} بالربع أو الساعة و{seats['day']} باليومي")
    for q in plans[:12]:
        print(f"{'✅ تناسب' if q['fit'] else '❌ أكبر من'} رصيد {S.BAL}$ | خطة {q['side']} {kind(q)}، {TF(q['grade'])}: {q['cond']} (يبعد {q['dist']:+.1f}${'، بعيدة' if q['far'] else ''}، تخسر {p(q['risk'])}$، أهداف {goal_list(q)})")
    print("مناطق: " + "، ".join(f"{'قمم' if z['d'] > 0 else 'قيعان'} {p(z['lo'])}-{p(z['hi'])} ({len(z['points'])})" for z in data["zones"]) + " | " + "، ".join(f"{q['name']} {p(q['hi'])}/{p(q['lo'])}" for q in data["periods"]))
    for tr in st["mine"]["open"]:
        print(f"إشارة{' رصيدك' if tr.get('fit', True) else ' (أكبر من رصيدك)'} مفتوحة {kind(tr)}: {UP if tr['d'] > 0 else DN} من {p(tr['entry'])}، ستوب {p(tr['stop'])}، هدف {p(tr['target'])}، هسه {(live - tr['entry']) * tr['d']:+.1f}$")
    for k, tr in st["council"]["open"].items():
        print(f"شراء المجلس مفتوحة، {'فريم الربع' if k == '15min' else 'فريم الساعة'}: من {p(tr['entry'])}، ستوب {p(tr['stop'])}، هسه {live - tr['entry']:+.1f}$")
    for tr in st["trades"].values():
        print(f"سجل الرادار، مفتوحة {GR[tr['grade']]}: {UP if tr['d'] > 0 else DN} من {p(tr['entry'])}، ستوب {p(tr['stop'])}")
    if news:
        print("أخبار: " + " || ".join(n["title"][:110] for n in news[:4]))
    if stale:
        print(f"بيانات Yahoo واگفة من {clock(stale)} (الدولار والفوائد والفضة وغيرها قديمة)")
    if bad:
        print("مصادر ناقصة: " + ", ".join(bad))
    print("\n".join(say) or "ماكو حدث جديد")
    print("\n".join("TG|" + v for v in msg))
    if changed:
        print("STATE_CHANGED")


if __name__ == "__main__":
    lock = open(os.path.join(HERE, ".lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)  # فحص الساعة وفحص الربع ما يكتبون سوا
    main()
