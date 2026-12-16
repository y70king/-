#!/usr/bin/env python3
"""تقرير حالة الذهب بالعراقي، نفس منطق مؤشر gold_plans_alerts.pine (تقريبي).

مصدر البيانات: شموع ساعة لعقود الذهب GC=F من Yahoo، مزاحة بفرق السعر
(العقود − السبوت) حتى تقرب من XAUUSD. الفرق ويه OANDA ممكن يكون كم دولار،
فالتنبيه الدقيق هو تنبيه TradingView. تحليل تعليمي مو توصية.
"""
import json
import math
import os
import statistics
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

BALANCE = 1000.0
RISK_PCT = 1.0
NEAR = 10.0
BGD = timezone(timedelta(hours=3))
ET = timezone(timedelta(hours=-5))  # نيويورك بالشتاء
NEWS = [  # (الاسم، الوقت ببغداد، الدقائق)
    ("بنك إنجلترا", datetime(2026, 12, 17, 15, 0, tzinfo=BGD), 30),
    ("المركزي الأوروبي", datetime(2026, 12, 17, 16, 15, tzinfo=BGD), 30),
    ("المؤتمر الصحفي", datetime(2026, 12, 17, 16, 45, tzinfo=BGD), 30),
    ("بنك اليابان (تقريبي)", datetime(2026, 12, 18, 6, 0, tzinfo=BGD), 30),
]
UA = {"User-Agent": "Mozilla/5.0"}
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".gold_data.json")
TRIGGERS = [3635, 3655, 3705, 3724, 3727, 3740, 3748, 3760, 3780, 3790, 3800, 3815]


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
        return json.load(r)


def yahoo(sym, rng="10d"):
    d = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?interval=1h&range={rng}")["chart"]["result"][0]
    q = d["indicators"]["quote"][0]
    bars = []
    for i, t in enumerate(d["timestamp"]):
        o, h, l, c = q["open"][i], q["high"][i], q["low"][i], q["close"][i]
        if None not in (o, h, l, c):
            bars.append({"t": t, "o": o, "h": h, "l": l, "c": c})
    return d["meta"], bars


def live_spot():
    """سعر الذهب الفوري هسه: Swissquote (وسيط فوركس، بدون حساب)، وإذا فشل gold-api."""
    try:
        q = get("https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD")
        pr = q[0]["spreadProfilePrices"][0]
        return (pr["bid"] + pr["ask"]) / 2, "Swissquote"
    except Exception:
        pass
    try:
        return get("https://api.gold-api.com/price/XAU")["price"], "gold-api"
    except Exception:
        return None, None


def load_data():
    try:
        with open(DATA) as f:
            return json.load(f)
    except Exception:
        return {"samples": [], "state": {}}


def save_data(d):
    with open(DATA, "w") as f:
        json.dump(d, f)


def stable_basis(spot, data, meta):
    """فرق العقود عن السبوت. Yahoo متأخر 10 دقايق، فنقارن كل قراءة سبوت قديمة
    ويه دقيقة العقود بنفس وقتها بالضبط، وناخذ الوسيط (median) لآخر 24 قراءة."""
    now = time.time()
    if spot:
        data["samples"].append([now, spot])
    data["samples"] = [x for x in data["samples"] if now - x[0] < 72 * 3600]
    try:
        r = get("https://query1.finance.yahoo.com/v8/finance/chart/GC=F?interval=1m&range=5d")["chart"]["result"][0]
        m = {t: c for t, c in zip(r["timestamp"], r["indicators"]["quote"][0]["close"]) if c is not None}
        vals = [m[int(t // 60 * 60)] - sp for t, sp in data["samples"] if int(t // 60 * 60) in m]
        if vals:
            return statistics.median(vals[-24:]), len(vals[-24:])
    except Exception:
        pass
    return (meta["regularMarketPrice"] - spot if spot else 0.0), 0


SHOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tv_chart.png")


def oanda_bars(ybars):
    """يقرا شموع OANDA:XAUUSD من شارت TradingView (tv_bars.js)، ويعطيها أوقات
    من شموع Yahoo (نفس أوقات التداول) بعد ما يطابق الإغلاقات. يرجع None إذا فشل."""
    import subprocess
    try:
        r = subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tv_bars.js"), SHOT],
                           capture_output=True, text=True, timeout=240)
        ob = json.loads(r.stdout.strip().splitlines()[-1])["bars"]
    except Exception:
        return None
    best = None
    # Yahoo متأخر ~10 دقايق، فبأول دقايق الساعة شارت TradingView يكون عنده شمعة
    # جديدة (مفتوحة) ما موجودة بـ Yahoo: j يشيل هالشموع الزايدة من آخر OANDA.
    for j in range(3):
        for k in range(4):
            n = min(len(ob) - j, len(ybars) - k, 48)
            if n < 24:
                continue
            diffs = [ybars[-1 - k - i]["c"] - ob[-1 - j - i][3] for i in range(n)]
            med = statistics.median(diffs)
            mad = statistics.mean(abs(x - med) for x in diffs)
            if best is None or mad < best[0]:
                best = (mad, k, j)
    if best is None or best[0] > 3:
        return None
    k, j = best[1], best[2]
    if j:
        ob = ob[:-j]
    out = []
    for i in range(1, min(len(ob), len(ybars) - k) + 1):
        y, o = ybars[-k - i], ob[-i]
        out.append({"t": y["t"], "o": o[0], "h": o[1], "l": o[2], "c": o[3]})
    out.reverse()
    return out


def p(x):
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def bull_rej(b):
    rng, body = b["h"] - b["l"], abs(b["c"] - b["o"])
    w = min(b["o"], b["c"]) - b["l"]
    return rng > 0 and w >= 2 * body and w >= 0.45 * rng and b["c"] - b["l"] >= 0.55 * rng


def bear_rej(b):
    rng, body = b["h"] - b["l"], abs(b["c"] - b["o"])
    w = b["h"] - max(b["o"], b["c"])
    return rng > 0 and w >= 2 * body and w >= 0.45 * rng and b["h"] - b["c"] >= 0.55 * rng


def lot(dist, half=False):
    risk = BALANCE * RISK_PCT / 100 * (0.5 if half else 1)
    v = math.floor(risk / (dist * 100) * 100 + 1e-9) / 100 if dist > 0 else 0
    if v >= 0.01:
        return f"{v:.2f}" + (" (نص الحجم)" if half else "")
    return f"الرصيد ما يكفي لـ 0.01 لوت ضمن نسبة المخاطرة (0.01 لوت يخسر ≈ ${p(dist)})"


def blocked(b):
    s = datetime.fromtimestamp(b["t"], BGD)
    e = s + timedelta(hours=1)
    for name, t, m in NEWS:
        if s < t + timedelta(minutes=m) and e > t:
            return name
    if b.get("week_open"):
        return "افتتاح الأسبوع"
    return None


def h4_key(t):
    # شموع 4 ساعات تبدي 17:00 بتوقيت نيويورك (مثل OANDA)
    et = datetime.fromtimestamp(t, ET) - timedelta(hours=17)
    return (et.date(), et.hour // 4)


def main():
    meta, bars = yahoo("GC=F")
    data = load_data()
    spot, src = live_spot()
    basis, nmatch = stable_basis(spot, data, meta)
    ob = oanda_bars(bars)
    if ob:
        # شموع OANDA الحقيقية من شارت TradingView
        real_now = datetime.now(timezone.utc).timestamp()
        bars = [b for b in ob if b["t"] + 3600 <= real_now]
        data_src = "OANDA"
    else:
        # Yahoo متأخر ~10 دقايق، فالشمعة تعتبر مسكّرة بس إذا البيانات غطّت نهايتها
        now = min(datetime.now(timezone.utc).timestamp(), meta.get("regularMarketTime") or 1e12)
        bars = [b for b in bars if b["t"] + 3600 <= now]  # بس الشموع المسكّرة
        for b in bars:
            for k in "ohlc":
                b[k] -= basis
        data_src = "GC=F"
    for i, b in enumerate(bars):
        b["week_open"] = i > 0 and b["t"] - bars[i - 1]["t"] > 24 * 3600

    # شموع 4 ساعات مسكّرة
    h4 = []
    for b in bars:
        k = h4_key(b["t"])
        if h4 and h4[-1]["k"] == k:
            x = h4[-1]
            x["h"], x["l"], x["c"], x["end"] = max(x["h"], b["h"]), min(x["l"], b["l"]), b["c"], b["t"] + 3600
        else:
            h4.append({"k": k, "o": b["o"], "h": b["h"], "l": b["l"], "c": b["c"], "end": b["t"] + 3600})
    if h4 and h4_key(bars[-1]["t"] + 3600) == h4[-1]["k"]:
        h4_closed = h4[:-1]  # آخر 4 ساعات بعدها مفتوحة
    else:
        h4_closed = h4

    events = []  # (وقت الشمعة، نص)
    trades = []
    st = dict(p1armed=False, p1brk=False, p1brkt=None, p1rt=False, p2=False, p3armed=False, p3t=None,
              p3=False, p4=False, p4below=None, p5=False, x=False)
    h4i = 0
    last_h4 = None
    prev_h4 = None
    for b in bars:
        ev = []
        new_trades = []
        # متابعة الصفقات اللي طلعت إشاراتها: وصول الأهداف أو ضرب الستوب
        for tr in trades:
            if tr.get("confirm") and not tr.get("confirmed") and b["c"] > tr["confirm"]:
                tr["confirmed"] = True
                ev.append(f"✅ تأكيد {tr['name']}: شمعة ساعة سكّرت فوق {p(tr['confirm'])} (إغلاقها {p(b['c'])})")
            for i, tp in enumerate(tr["tps"]):
                if i not in tr["hits"] and (b["l"] <= tp if tr["sell"] else b["h"] >= tp):
                    tr["hits"].append(i)
                    ev.append(f"🎯 {tr['name']} وصلت الهدف {i + 1} ({p(tp)})" + (" وهذا آخر هدف" if i == len(tr["tps"]) - 1 else ""))
            if b["h"] >= tr["sl"] if tr["sell"] else b["l"] <= tr["sl"]:
                ev.append(f"🛑 {tr['name']} ضربت الستوب ({p(tr['sl'])})" + (f" بعد ما وصلت {len(tr['hits'])} هدف" if tr["hits"] else ""))
                tr["done"] = True
            if len(tr["hits"]) == len(tr["tps"]):
                tr["done"] = True
        trades = [t for t in trades if not t.get("done")]
        new_h4 = False
        while h4i < len(h4_closed) and h4_closed[h4i]["end"] <= b["t"]:
            prev_h4, last_h4 = last_h4, h4_closed[h4i]
            h4i += 1
            new_h4 = True
        c, h, l = b["c"], b["h"], b["l"]
        # الخطة 1
        if st["p1brk"] and c > 3655:
            ev.append("❌ الخطة 1 تلغت (إغلاق فوق 3,655)")
            st["p1brk"] = False
        elif st["p1brk"] and l <= 3510:
            st["p1brk"] = False
        if not st["p1brk"] and c >= 3635:
            st["p1armed"] = True
        if st["p1armed"] and not st["p1brk"] and c < 3635:
            st.update(p1armed=False, p1brk=True, p1brkt=b["t"], p1rt=False)
            ev.append(f"🔔 الخطة 1 بيع كسر: إغلاق ساعة تحت 3,635. دخول 3,630-3,635 أو ارتداد 3,635-3,645 | ستوب 3,672 (أو 3,665) | أهداف 3,600/3,560/3,510 | لوت {lot(42)}")
            new_trades.append(dict(name="الخطة 1", sell=True, sl=3672, tps=[3600, 3560, 3510], hits=[]))
        elif st["p1brk"] and not st["p1rt"] and b["t"] > st["p1brkt"] and h >= 3635 and l <= 3650:
            st["p1rt"] = True
            ev.append(f"🔔 الخطة 1 ارتداد بعد الكسر: لمس 3,635-3,650. دخول 3,635-3,645 | ستوب 3,665 | لوت {lot(30)}")
            new_trades.append(dict(name="الخطة 1 (ارتداد)", sell=True, sl=3665, tps=[3600, 3560, 3510], hits=[]))
        # الخطة 2
        p2off = last_h4 is not None and last_h4["c"] > 3800
        if st["p2"]:
            if new_h4 and last_h4["c"] > 3800:
                ev.append("❌ الخطة 2 تلغت (إغلاق 4 ساعات فوق 3,800)")
                st["p2"] = False
            elif h >= 3825 or c < 3740:
                st["p2"] = False
        p2h1 = 3780 <= h <= 3815 and c < 3790 and bear_rej(b)
        p2h4 = new_h4 and 3780 <= last_h4["h"] <= 3815 and last_h4["c"] < 3790 and bear_rej(last_h4) and h < 3825 and c < 3790
        if not st["p2"] and not p2off and (p2h1 or p2h4):
            st["p2"] = True
            ev.append(f"🔔 الخطة 2 بيع من المقاومة ({'ساعة' if p2h1 else '4 ساعات'}): رفض من فوق. دخول قريب {p(c)} | ستوب 3,825 | أهداف 3,740/3,690/3,645 | لوت {lot(3825 - c)}")
            new_trades.append(dict(name="الخطة 2", sell=True, sl=3825, tps=[3740, 3690, 3645], hits=[]))
        # الخطة 3
        if st["p3"] and (l <= 3748 or c > 3830):
            st["p3"] = False
        if new_h4:
            if last_h4["c"] > 3800 and prev_h4 is not None and prev_h4["c"] <= 3800:
                st.update(p3armed=True, p3t=b["t"])
            elif last_h4["c"] <= 3800:
                st["p3armed"] = False
        if st["p3armed"] and (l <= 3748 or b["t"] - st["p3t"] > 48 * 3600):
            st["p3armed"] = False
        if st["p3armed"] and not st["p3"] and l <= 3790 and c >= 3780:
            st.update(p3armed=False, p3=True)
            ev.append(f"🔔 الخطة 3 شراء اختراق: رجوع لـ 3,790 بعد إغلاق 4 ساعات فوق 3,800. دخول 3,780-3,790 | ستوب 3,748 | أهداف 3,830/3,852/3,870 | لوت {lot(42, True)}")
            new_trades.append(dict(name="الخطة 3", sell=False, sl=3748, tps=[3830, 3852, 3870], hits=[]))
        # الخطة 4
        if st["p4"] and (l <= 3615 or c < 3635 or c > 3700):
            st["p4"] = False
        clean = st["p4below"] is None or b["t"] - st["p4below"] >= 24 * 3600
        if not st["p4"] and clean and 3630 <= l <= 3655 and c > 3635 and bull_rej(b):
            st["p4"] = True
            ev.append(f"🔔 الخطة 4 شراء ارتداد: رفض من تحت. دخول قريب {p(c)} | ستوب 3,615 | أهداف 3,700/3,740 | لوت {lot(c - 3615, True)} | الأفضل تنتظر شمعة ساعة تسكّر فوق 3,655")
            new_trades.append(dict(name="الخطة 4", sell=False, sl=3615, tps=[3700, 3740], hits=[], confirm=3655))
        if c < 3635:
            st["p4below"] = b["t"]
        # الخطة 5
        if st["p5"]:
            if c > 3724:
                ev.append("❌ الخطة 5 تلغت (إغلاق فوق 3,724)")
                st["p5"] = False
            elif h >= 3732 or c < 3689:
                st["p5"] = False
        if not st["p5"] and 3705 <= h <= 3724 and c < 3705 and bear_rej(b):
            st["p5"] = True
            ev.append(f"🔔 الخطة 5 بيع ارتداد فاشل: رفض من فوق. دخول 3,705-3,710 | ستوب 3,732 | أهداف 3,689/3,655/3,642 | لوت {lot(27)}")
            new_trades.append(dict(name="الخطة 5", sell=True, sl=3732, tps=[3689, 3655, 3642], hits=[]))
        # الإضافية
        if st["x"] and (h >= 3770 or c < 3700):
            st["x"] = False
        if not st["x"] and 3740 <= h <= 3760 and c < 3740 and bear_rej(b):
            st["x"] = True
            ev.append(f"🔔 إشارة إضافية بيع صغير: رفض من فوق. دخول قريب {p(c)} | ستوب 3,770 | أهداف 3,700/3,690 | لوت {lot(3770 - c, True)}")
            new_trades.append(dict(name="الإشارة الإضافية", sell=True, sl=3770, tps=[3700, 3690], hits=[]))
        # إنذارات تغيّر الصورة (معلومة، مو دخول)
        if c <= 3727:
            st["w1"] = True
        elif st.get("w1"):
            st["w1"] = False
            ev.append("🚦 إنذار: شمعة ساعة سكّرت فوق 3,727 (آخر قمة أوطى). البيع من الخطة 5 صار خطر")
        if new_h4:
            if last_h4["c"] <= 3748:
                st["w2"] = True
            elif st.get("w2"):
                st["w2"] = False
                ev.append(f"🚦 إنذار: شمعة 4 ساعات سكّرت فوق 3,748 (سقف النطاق، إغلاقها {p(last_h4['c'])}). الهدف الجاي 3,780-3,800، والبيع من خ5 والإضافية صار خطر")
        trades += new_trades
        blk = blocked(b)
        if blk:
            ev = [e + f" (⛔ وقت ممنوع: {blk})" if e.startswith("🔔") else e for e in ev]
        if ev:
            events.append((b["t"], ev))

    last = bars[-1]
    t_last = datetime.fromtimestamp(last["t"] + 3600, BGD).strftime("%Y-%m-%d %H:%M")
    out = [f"🕐 آخر شمعة ساعة مسكّرة: {t_last} بغداد"]
    out.append(f"💰 الذهب ({'OANDA' if data_src == 'OANDA' else 'تقريبي XAUUSD'}): إغلاق {p(last['c'])} | أعلى {p(last['h'])} | أدنى {p(last['l'])}"
               + (f" | السبوت هسه {p(spot)}" if spot else ""))
    if h4_closed:
        last_h4 = h4_closed[-1]
    if last_h4:
        out.append(f"🕓 آخر شمعة 4 ساعات مسكّرة: إغلاق {p(last_h4['c'])}")
    try:
        dmeta, _ = yahoo("DX-Y.NYB", "2d")
        out.append(f"💵 DXY: {p(dmeta['regularMarketPrice'])}")
    except Exception:
        pass
    blk = blocked(last)
    if blk:
        out.append(f"⛔ آخر شمعة بوقت ممنوع: {blk}")

    status = {}
    status["خ1 بيع كسر"] = ("صار كسر، فعّالة" + (" (لمس الارتداد)" if st["p1rt"] else "")) if st["p1brk"] else "تنتظر إغلاق ساعة تحت 3,635"
    p2off = last_h4 is not None and last_h4["c"] > 3800
    status["خ2 بيع مقاومة"] = "ملغاة (4س فوق 3,800)" if p2off else "إشارة فعّالة" if st["p2"] else "تنتظر شمعة رفض توصل 3,780-3,815 وتسكّر تحت 3,790"
    status["خ3 شراء اختراق"] = "إشارة فعّالة" if st["p3"] else "صار اختراق، تنتظر رجوع لـ 3,790" if st["p3armed"] else "تنتظر إغلاق 4 ساعات فوق 3,800"
    clean = st["p4below"] is None or last["t"] - st["p4below"] >= 24 * 3600
    status["خ4 شراء ارتداد"] = "إشارة فعّالة" if st["p4"] else "تنتظر شمعة رفض تنزل لـ 3,630-3,655 وتسكّر فوق 3,635" if clean else "موقوفة (إغلاق تحت 3,635 خلال 24س)"
    status["خ5 بيع ارتداد فاشل"] = "إشارة فعّالة" if st["p5"] else "تنتظر شمعة رفض توصل 3,705-3,724 وتسكّر تحت 3,705"
    status["إضافية بيع صغير"] = "إشارة فعّالة" if st["x"] else "تنتظر شمعة رفض توصل 3,740-3,760 وتسكّر تحت 3,740"
    if trades:
        out.append("\n📈 إشارات بعدها مفتوحة: " + "، ".join(f"{t['name']} (وصلت {len(t['hits'])} من {len(t['tps'])} أهداف، الستوب {p(t['sl'])})" for t in trades))
    out.append("\n📋 حالة الخطط:")
    out += [f"• {k}: {v}" for k, v in status.items()]

    near, near_keys = [], []
    for lv, up, nm in [(3635, True, "خ1"), (3655, True, "خ4"), (3705, False, "خ5"), (3740, False, "الإضافية"), (3780, False, "خ2"), (3800, False, "خ3")]:
        d = last["c"] - lv if up else lv - last["c"]
        if 0 <= d <= NEAR:
            near.append(f"{p(lv)} ({nm}) على بعد {p(d)}$ {'فوق' if up else 'تحت'}")
            near_keys.append(lv)
    out.append("\n📡 قريب من: " + ("، ".join(near) if near else "ماكو مستوى ضمن 10$"))
    edge = [lv for lv in TRIGGERS if abs(last["c"] - lv) <= 3]
    if edge:
        out.append("⚠️ الإغلاق على حافة " + "، ".join(p(x) for x in edge) + " (ضمن 3$)" + ("، تأكد من الشارت قبل أي قرار" if data_src == "OANDA" else "، تأكد من شارت OANDA لأن أرقامي تقريبية"))

    # شنو الجديد من آخر تشغيل
    prev = data.get("state", {})
    last_seen = prev.get("last_bar_t", last["t"] - 1)
    new = []
    for t, ev in events:
        if t > last_seen:
            new += [f"{datetime.fromtimestamp(t + 3600, BGD).strftime('%d/%m %H:%M')}: {e}" for e in ev]
    for k, v in status.items():
        if prev.get("status", {}).get(k) not in (None, v):
            new.append(f"تغيّرت حالة {k}: {v}")
    for lv in near_keys:
        if lv not in prev.get("near", []):
            new.append(f"📡 السعر صار قريب من {p(lv)}")
    data["state"] = {"last_bar_t": last["t"], "status": status, "near": near_keys}
    save_data(data)

    if new:
        out.insert(0, "🆕 الجديد:\n" + "\n".join(new) + "\n")
    if data_src == "OANDA":
        out.append(f"\nℹ️ الشموع من شارت TradingView الحقيقي (OANDA:XAUUSD)، وصورة الشارت محفوظة بـ {SHOT}.")
    else:
        out.append(f"\nℹ️ ما گدرت أقرا شارت OANDA، فالشموع من عقود الذهب GC=F منزّلة بفرق {p(basis)}$ عن السعر الفوري ({src or 'ماكو مصدر'}، وسيط {nmatch} قراءة). ممكن تفرق كم دولار عن OANDA.")
    out.append("⚠️ تحليل تعليمي مو توصية، القرار والمخاطرة عليك")
    if not new and "--full" not in sys.argv:
        print(f"NO_CHANGE | {datetime.now(BGD).strftime('%H:%M')} | السبوت {p(spot) if spot else '?'} | آخر إغلاق {p(last['c'])}")
    else:
        print("\n".join(out))


if __name__ == "__main__":
    main()
