#!/usr/bin/env python3
"""تقرير حالة الذهب بالعراقي، نفس منطق مؤشر gold_plans_alerts.pine (تقريبي).

مصدر البيانات: شارت TradingView الحقيقي (OANDA:XAUUSD فريم ساعة) بس. السكربت يفتح
الشارت بمتصفح مخفي ويقرا كل شمعة منه، ويقرا الدولار من شارت CAPITALCOM:DXY.
تحليل تعليمي مو توصية.
"""
import json
import math
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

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
    ("PCE والناتج المحلي GDP والسلع المعمرة", datetime(2026, 12, 23, 16, 30, tzinfo=BGD), 60),
    ("مبيعات المنازل الجديدة", datetime(2026, 12, 23, 18, 0, tzinfo=BGD), 30),
    ("طلبات إعانة البطالة", datetime(2026, 12, 24, 16, 30, tzinfo=BGD), 30),
]
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".gold_data.json")
RETIRE_FROM = 1797451200  # 17/12 00:00 بغداد (شمعة إلغاء الخطة 1)
BOX_FROM = 1797465600  # 17/12 03:00 بغداد
BOX_TO = 1797548400    # 18/12 02:00 بغداد
P11_FROM = 1797562800  # 18/12 06:00 بغداد: بعد فشل اختراق الصندوق
P13_FROM = 1797836400  # 21/12 10:00 بغداد: بعد رفض 3,690 وقاع 3,644
MANUAL_RETIRE_T = 1797890400  # 22/12 01:00 بغداد: المستخدم طلب نشيل الخطط البعيدة (100-200$ عن السعر)
MANUAL_RETIRE = ("p2", "p3", "x", "p10")
MANUAL_RETIRE2_T = 1797933600  # 22/12 13:00 بغداد: المستخدم طلب نحذف اللي انتهت (خ5 بعيدة 120$، وخ15 صندوقها انكسر لتحت)
MANUAL_RETIRE2 = ("p5", "p15")
USER_CLOSED_T = 1797962400  # 22/12 21:00 بغداد: المستخدم سكّر صفقتي خ7 وخ18 بربح، فالخطتين خلصن
USER_CLOSED = ("الخطة 7", "الخطة 18")
P16_FROM = 1797933600  # 22/12 13:00 بغداد: بعد كسر قيعان الأسبوع ونزول لـ 3,583
P18_FROM = 1797951600  # 22/12 18:00 بغداد: ارتداد لـ 3,622 وانرفض، خ16 تلغت
P19_FROM = 1797973200  # 23/12 12:00 ص بغداد
P21_FROM = 1798016400  # 23/12 12:00 م بغداد (بدل خ13 اللي انتهى وقتها)
ZONES = [("p21", "خ21 بيع", 3642, 3658), ("p19", "خ19 شراء", 3618, 3632), ("p20", "خ20 بيع", 3543, 3560), ("p18", "خ18 بيع", 3612, 3628), ("p16", "خ16 بيع", 3584, 3598), ("p17", "خ17 شراء", 3545, 3562), ("p13", "خ13 بيع", 3680, 3692), ("p15", "خ15 شراء", 3685, 3695), ("p14", "خ14 شراء", 3613, 3630),
         ("p5", "خ5 بيع", 3705, 3724), ("p8", "خ8 شراء", 3585, 3595)]
TRIGGERS = [3632, 3541, 3610, 3630, 3586, 3580, 3584, 3603, 3562, 3538, 3595, 3670, 3692, 3605, 3627, 3643, 3680, 3698, 3612, 3635, 3645, 3655, 3672, 3686, 3705, 3713, 3724, 3727, 3740, 3748, 3760, 3780, 3790, 3800, 3815]


def tv_run(sym="OANDA:XAUUSD", only_last=False):
    """يفتح شارت TradingView بمتصفح مخفي (tv_bars.js) ويرجع {bars, last}. يحاول مرتين."""
    import subprocess
    cmd = ["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "tv_bars.js"), SHOT, sym]
    if only_last:
        cmd.append("last")
    err = "?"
    for _ in range(2):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
            d = json.loads(r.stdout.strip().splitlines()[-1])
            if d.get("last"):
                return d
            err = d.get("error", "ماكو بيانات")
        except Exception as e:
            err = str(e)
    raise RuntimeError(err)


NY = ZoneInfo("America/New_York")


def is_open(t):
    """هل شمعة الساعة اللي تبدي بـ t موجودة بـ OANDA؟ الذهب مسكّر يومياً 17:00-18:00
    بتوقيت نيويورك، وبالأسبوع من الجمعة 17:00 للأحد 18:00 (نيويورك)."""
    n = datetime.fromtimestamp(t, NY)
    wd, h = n.weekday(), n.hour  # الاثنين = 0
    if h == 17:
        return False
    if wd == 5 or (wd == 4 and h >= 17) or (wd == 6 and h < 18):
        return False
    return True


def next_open(t, step):
    t += step
    while not is_open(t):
        t += step
    return t


def chart_bars(anchors=None):
    """شموع OANDA من الشارت ويه أوقاتها. الشارت ما يعطي الوقت، فنثبّت الأوقات على شمعة
    مسكّرة نعرف وقتها من فحص سابق (نفس الأرقام بالضبط)، ونعد منها لقدام ولورا بساعات التداول.
    إذا ما لگينا وحدة، نعد لورا من الساعة الحالية (آخر شمعة = الشمعة المفتوحة)."""
    d = tv_run()
    ob = d["bars"]
    j = tj = None
    for at, aohlc in (anchors or []):
        for i in range(len(ob) - 1, -1, -1):
            if [round(x, 3) for x in ob[i]] == [round(x, 3) for x in aohlc]:
                j, tj = i, at
                break
        if j is not None:
            break
    if j is None:
        j = len(ob) - 1
        tj = int(time.time() // 3600 * 3600)
        while not is_open(tj):
            tj -= 3600
    times = [0] * len(ob)
    times[j] = tj
    for i in range(j + 1, len(ob)):
        times[i] = next_open(times[i - 1], 3600)
    for i in range(j - 1, -1, -1):
        times[i] = next_open(times[i + 1], -3600)
    bars = [{"t": tt, "o": o[0], "h": o[1], "l": o[2], "c": o[3]} for tt, o in zip(times, ob)]
    # الشمعة المفتوحة ما تنحسب ولا يصير وقتها بالمستقبل
    now = time.time()
    bars = [b for b in bars if b["t"] <= now]
    return bars, d["last"][3]


def load_data():
    try:
        with open(DATA) as f:
            return json.load(f)
    except Exception:
        return {"samples": [], "state": {}}


def save_data(d):
    with open(DATA, "w") as f:
        json.dump(d, f)


SHOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tv_chart.png")


def fmt_signal(e):
    """إشارة 🔔 بسطور واضحة: النوع، والسبب، والدخول، والستوب، والأهداف، واللوت."""
    if not e.startswith("🔔") or " | " not in e:
        return e
    parts = e.split(" | ")
    head = parts[0]
    # نفصل الدخول عن السبب (الدخول يبدي بعد آخر ". " بالجزء الأول)
    entry = None
    for key in (". الأفضل دخول", ". دخول", ". منطقة الدخول"):
        i = head.rfind(key)
        if i != -1:
            head, entry = head[:i], head[i + 2:]
            break
    name, _, reason = head.partition(": ")
    side = "🔴 بيع" if "بيع" in name else "🟢 شراء" if "شراء" in name else ""
    out = [f"🔔 🕐 فريم الساعة | {name[2:].strip()}" + (f"  ({side})" if side else "")]
    if reason:
        out.append(f"   📌 السبب: {reason}")
    rest = parts[1:]
    if entry:
        rest = [entry] + rest
    labels = [("الأفضل دخول", "▶️ الدخول:"), ("منطقة الدخول", "▶️ الدخول:"), ("دخول", "▶️ الدخول:"),
              ("ستوب", "🛑 الستوب:"), ("أهداف", "🎯 الأهداف:"), ("لوت", "📦 اللوت:")]
    for x in rest:
        for pre, lab in labels:
            if x.startswith(pre + " "):
                v = x[len(pre) + 1:]
                out.append(f"   {lab} {v.replace('/', ' ← ') if pre == 'أهداف' else v}")
                break
        else:
            out.append(f"   {x}" if x.startswith("💪") else f"   📝 {x}")
    return "\n".join(out)


def p(x):
    return f"{x:,.2f}".rstrip("0").rstrip(".")


# منطقة الدخول لكل خطة ساعة (تستعملها متابعة الصفقات). اللي مو هنا دخولها على إغلاق شمعة الإشارة.
ENTRY = {"الخطة 1": (3630, 3635), "الخطة 1 (ارتداد)": (3635, 3645), "الخطة 3": (3780, 3790), "الخطة 5": (3705, 3710),
         "الخطة 6": (3650, 3655), "الخطة 7": (3615, 3625), "الخطة 9": (3693, 3697), "الخطة 10": (3722, 3728),
         "الخطة 11": (3684, 3690), "الخطة 12": (3643, 3650), "الخطة 13": (3676, 3682), "الخطة 14": (3630, 3636),
         "الخطة 15": (3692, 3698), "الخطة 16": (3584, 3592), "الخطة 17": (3558, 3564), "الخطة 18": (3606, 3612),
         "الخطة 19": (3626, 3632), "الخطة 20": (3543, 3550),
         "الخطة 21": (3640, 3646)}
WAIT_BARS = 12  # إذا السعر ما وصل منطقة الدخول خلال 12 شمعة، الإشارة تنتهي


def open_trade(tr, c, zone=None):
    """يحدد سعر الدخول: إغلاق شمعة الإشارة إذا داخل المنطقة أو أحسن منها، وإلا أمر معلّق على أقرب حافة."""
    if zone is None:
        tr["fill"], tr["limit"] = c, c
    else:
        tr["limit"] = zone[0] if tr["sell"] else zone[1]
        good = c >= tr["limit"] if tr["sell"] else c <= tr["limit"]
        tr["fill"] = c if good else None
    tr["age"] = 0
    return tr


def pnl(tr, x):
    v = tr["fill"] - x if tr["sell"] else x - tr["fill"]
    return f"{'ربح' if v >= 0 else 'خسارة'} ~{p(round(abs(v), 1))}$ لكل 0.01 لوت من دخول {p(tr['fill'])}"


def advance(tr, b):
    """يمشّي الصفقة شمعة وحدة ويرجع الأحداث. ما يحسب ربح ولا خسارة إلا إذا السعر وصل الدخول فعلاً،
    وإذا الستوب والهدف بنفس الشمعة نحسبها ستوب (ما نعرف ياهو صار أول)."""
    ev, sell, nm = [], tr["sell"], tr["name"]
    reach = (lambda x: b["l"] <= x) if sell else (lambda x: b["h"] >= x)
    just = False
    if tr["fill"] is None:
        tr["age"] += 1
        if b["h"] >= tr["limit"] if sell else b["l"] <= tr["limit"]:
            tr["fill"] = max(tr["limit"], b["o"]) if sell else min(tr["limit"], b["o"])
            just = True
            ev.append(f"▶️ {nm}: السعر وصل الدخول ({p(tr['fill'])})، والصفقة تنحسب من هسه")
        elif reach(tr["tps"][0]):
            tr["done"] = True
            return [f"⌛ {nm} فاتت: السعر راح للهدف {p(tr['tps'][0])} بدون ما يرجع للدخول {p(tr['limit'])}. ما تنحسب ربح"]
        elif tr["age"] >= WAIT_BARS:
            tr["done"] = True
            return [f"⌛ {nm} انتهت: السعر ما وصل الدخول {p(tr['limit'])} خلال {WAIT_BARS} شمعة. ما تنحسب"]
        else:
            return ev
    if b["h"] >= tr["sl"] if sell else b["l"] <= tr["sl"]:
        tr["done"] = True
        ev.append(f"🛑 {nm} ضربت الستوب {p(tr['sl'])}" + (f" بعد ما وصلت {len(tr['hits'])} هدف" if tr["hits"] else "") + f" ({pnl(tr, tr['sl'])})")
        return ev
    for i, tp in enumerate(tr["tps"]):
        # بشمعة الدخول نفسها، الهدف ينحسب بس إذا الشمعة سكّرت وراه (يعني صار بعد الدخول)
        ok = (b["c"] <= tp if sell else b["c"] >= tp) if just else reach(tp)
        if i not in tr["hits"] and ok:
            tr["hits"].append(i)
            ev.append(f"🎯 {nm} وصلت الهدف {i + 1} ({p(tp)})" + (" وهذا آخر هدف" if i == len(tr["tps"]) - 1 else "") + f" ({pnl(tr, tp)})")
    if len(tr["hits"]) == len(tr["tps"]):
        tr["done"] = True
    return ev


def bull_rej(b):
    rng, body = b["h"] - b["l"], abs(b["c"] - b["o"])
    w = min(b["o"], b["c"]) - b["l"]
    return rng > 0 and w >= 2 * body and w >= 0.45 * rng and b["c"] - b["l"] >= 0.55 * rng


def strong_bull(b):
    """شمعة رفض من تحت، أو خضرة ذيلها السفلي ≥ جسمها وتسكّر بأعلى 40% من مداها."""
    rng, body = b["h"] - b["l"], abs(b["c"] - b["o"])
    return bull_rej(b) or (b["c"] > b["o"] and min(b["o"], b["c"]) - b["l"] >= body and rng > 0 and b["c"] - b["l"] >= 0.6 * rng)


def bear_rej(b):
    rng, body = b["h"] - b["l"], abs(b["c"] - b["o"])
    w = b["h"] - max(b["o"], b["c"])
    return rng > 0 and w >= 2 * body and w >= 0.45 * rng and b["h"] - b["c"] >= 0.55 * rng


def strong_bear(b):
    """شمعة رفض من فوق، أو حمرة ذيلها العلوي ≥ جسمها وتسكّر بأوطى 40% من مداها."""
    rng, body = b["h"] - b["l"], abs(b["c"] - b["o"])
    return bear_rej(b) or (b["c"] < b["o"] and b["h"] - max(b["o"], b["c"]) >= body and rng > 0 and b["h"] - b["c"] >= 0.6 * rng)


def loose_bear(b):
    """شمعة بيع مقبولة: قوية، أو حمرة عادية (المستخدم طلب شروط مو صارمة كلش)."""
    return strong_bear(b) or b["c"] < b["o"]


def loose_bull(b):
    """شمعة شراء مقبولة: قوية، أو خضرة ذيلها السفلي ≥ نص جسمها. أشد شوية من البيع لأنها عكس الاتجاه."""
    return strong_bull(b) or (b["c"] > b["o"] and b["o"] - b["l"] >= 0.5 * (b["c"] - b["o"]))


def power(strong):
    return "💪 القوة: قوية (شمعة رفض واضحة)" if strong else "💪 القوة: عادية (الشرط تحقق بس الشمعة مو رفض واضح)"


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
    data = load_data()
    data.pop("samples", None)
    try:
        allbars, spot = chart_bars(data.get("state", {}).get("anchors"))
    except Exception as e:
        print(f"ERROR | ما گدرت أفتح شارت TradingView: {e}")
        return
    bars = [b for b in allbars if b["t"] + 3600 <= time.time()]  # بس الشموع المسكّرة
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
              p3=False, p4=False, p4below=None, p5=False, x=False, p6armed=False, p6t=None, p6=False,
              p7armed=False, p7=False, p7t=None, p7rt=False, p8=False,
              p9armed=False, p9t=None, p9=False, p10armed=False, p10t=None, p10=False, p11=False, p12armed=False, p12t=None, p12=False)
    # الخطط اللي تلغت تنحذف نهائياً: ما تنفحص بعد ولا تنعرض، وإشاراتها المفتوحة تنشال
    retired = dict(data.get("state", {}).get("retired", {}))
    for k in MANUAL_RETIRE:
        retired.setdefault(k, MANUAL_RETIRE_T)
    for k in MANUAL_RETIRE2:
        retired.setdefault(k, MANUAL_RETIRE2_T)
    for k in ("p7", "p18"):
        retired.setdefault(k, USER_CLOSED_T)
    PLAN_NAME = {"p1": "الخطة 1", "p2": "الخطة 2", "p3": "الخطة 3", "p4": "الخطة 4", "p5": "الخطة 5",
                 "p6": "الخطة 6", "p7": "الخطة 7", "p8": "الخطة 8", "p9": "الخطة 9", "p10": "الخطة 10", "p11": "الخطة 11", "p12": "الخطة 12", "p13": "الخطة 13", "p14": "الخطة 14", "p15": "الخطة 15", "p16": "الخطة 16", "p17": "الخطة 17", "p18": "الخطة 18", "p19": "الخطة 19", "p20": "الخطة 20", "p21": "الخطة 21",
                 "x": "الإشارة الإضافية"}

    def on(k, b):
        return not (k in retired and b["t"] > retired[k])

    def retire(k, b):
        if b["t"] < RETIRE_FROM:  # إلغاءات قبل ما نبدي نحذف الخطط ما تنحسب
            return
        retired.setdefault(k, b["t"])
        dropped.add(PLAN_NAME[k])

    h4i = 0
    last_h4 = None
    prev_h4 = None
    for b in bars:
        ev = []
        new_trades = []
        dropped = set()
        # متابعة الصفقات اللي طلعت إشاراتها: وصول الأهداف أو ضرب الستوب
        for tr in trades:
            if tr.get("confirm") and not tr.get("confirmed") and b["c"] > tr["confirm"]:
                tr["confirmed"] = True
                ev.append(f"✅ تأكيد {tr['name']}: شمعة ساعة سكّرت فوق {p(tr['confirm'])} (إغلاقها {p(b['c'])})")
            ev += advance(tr, b)
            if b["t"] >= USER_CLOSED_T and tr["name"] in USER_CLOSED:
                tr["done"] = True
        trades = [t for t in trades if not t.get("done")]
        new_h4 = False
        while h4i < len(h4_closed) and h4_closed[h4i]["end"] <= b["t"] + 3600:  # الـ 4 ساعات تنحسب أول ما تسكّر آخر شمعة ساعة بيها
            prev_h4, last_h4 = last_h4, h4_closed[h4i]
            h4i += 1
            new_h4 = True
        c, h, l = b["c"], b["h"], b["l"]
        # الخطة 1
        if on("p1", b):
            if st["p1brk"] and c > 3655:
                ev.append("❌ الخطة 1 تلغت (إغلاق فوق 3,655). هذا كسر كاذب، والخطة 6 (شراء) تنتظر رجوع لـ 3,645-3,655")
                retire("p1", b)
                st["p1brk"] = False
                st.update(p6armed=True, p6t=b["t"], p6=False)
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
                ev.append(f"🔔 الخطة 1 بيع ارتداد بعد الكسر: لمس 3,635-3,650. دخول 3,635-3,645 | ستوب 3,665 | أهداف 3,600/3,560/3,510 | لوت {lot(30)}")
                new_trades.append(dict(name="الخطة 1 (ارتداد)", sell=True, sl=3665, tps=[3600, 3560, 3510], hits=[]))
        # الخطة 2
        if on("p2", b):
            p2off = last_h4 is not None and last_h4["c"] > 3800
            if st["p2"]:
                if new_h4 and last_h4["c"] > 3800:
                    ev.append("❌ الخطة 2 تلغت (إغلاق 4 ساعات فوق 3,800)")
                    retire("p2", b)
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
        if on("p3", b):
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
        if on("p4", b):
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
        if on("p5", b):
            if st["p5"]:
                if c > 3724:
                    ev.append("❌ الخطة 5 تلغت (إغلاق فوق 3,724)")
                    retire("p5", b)
                    st["p5"] = False
                elif h >= 3732 or c < 3689:
                    st["p5"] = False
            elif c > 3724 and b["t"] >= RETIRE_FROM:
                ev.append("❌ الخطة 5 تلغت (إغلاق ساعة فوق 3,724 قبل ما تطلع إشارة رفض)")
                retire("p5", b)
            if not st["p5"] and 3705 <= h <= 3724 and c < 3705 and bear_rej(b):
                st["p5"] = True
                ev.append(f"🔔 الخطة 5 بيع ارتداد فاشل: رفض من فوق. دخول 3,705-3,710 | ستوب 3,732 | أهداف 3,689/3,655/3,642 | لوت {lot(27)}")
                new_trades.append(dict(name="الخطة 5", sell=True, sl=3732, tps=[3689, 3655, 3642], hits=[]))
        # الخطة 6: شراء بعد كسر كاذب (عكس الاتجاه، نص الحجم)، بفلاتر قوية:
        # 1) الخطة 1 تلغت بإغلاق فوق 3,655  2) خلال 24 ساعة شمعة ساعة ترجع لـ 3,645-3,655
        # وتسكّر فوق 3,652، وتكون شمعة رفض من تحت (أو خضرة ذيلها السفلي ≥ جسمها وتسكّر بأعلى 40% من مداها)
        # 3) آخر شمعة 4 ساعات مسكّرة فوق 3,642 (رجع لداخل النطاق).
        if on("p6", b):
            if st["p6"] and (l <= 3628 or c < 3635 or h >= 3705):
                st["p6"] = False
            if st["p6armed"] and (c < 3635 or b["t"] - st["p6t"] > 24 * 3600):
                if c < 3635:
                    ev.append("❌ الخطة 6 تلغت (إغلاق تحت 3,635)")
                    retire("p6", b)
                st["p6armed"] = False
            if st["p6armed"] and b["t"] > st["p6t"]:
                rng, body = h - l, abs(c - b["o"])
                strong = bull_rej(b) or (c > b["o"] and min(b["o"], c) - l >= body and rng > 0 and c - l >= 0.6 * rng)
                h4ok = last_h4 is not None and last_h4["c"] > 3642
                if 3645 <= l <= 3655 and c > 3652 and strong and h4ok:
                    st.update(p6armed=False, p6=True)
                    ev.append(f"🔔 الخطة 6 شراء بعد كسر كاذب: رجوع لـ 3,645-3,655 ورفض من تحت، و4 ساعات فوق 3,642. دخول 3,650-3,655 (قريب {p(c)}) | ستوب 3,628 | أهداف 3,690/3,705 | لوت {lot(c - 3628, True)} | عكس الاتجاه")
                    new_trades.append(dict(name="الخطة 6", sell=False, sl=3628, tps=[3690, 3705], hits=[]))
        # الخطة 7: بيع إذا كسر قاع اليوم (ويه الاتجاه): إغلاق ساعة تحت 3,612
        if on("p7", b):
            if st["p7"] and (c > 3635 or l <= 3560 or h >= 3642):
                if c > 3635:
                    ev.append("❌ الخطة 7 تلغت (إغلاق فوق 3,635)")
                    retire("p7", b)
                st["p7"] = False
            if not st["p7"] and c >= 3612:
                st["p7armed"] = True
            if st["p7armed"] and not st["p7"] and c < 3612:
                st.update(p7armed=False, p7=True, p7t=b["t"], p7rt=False)
                ev.append(f"🔔 الخطة 7 بيع كسر قاع اليوم: إغلاق ساعة تحت 3,612 ({p(c)}). الأفضل دخول على ارتداد 3,615-3,625 | ستوب 3,642 | أهداف 3,590/3,560 | لوت {lot(22)}")
                new_trades.append(dict(name="الخطة 7", sell=True, sl=3642, tps=[3590, 3560], hits=[]))
            elif st["p7"] and not st["p7rt"] and b["t"] > st["p7t"] and h >= 3615:
                st["p7rt"] = True
                ev.append(f"🔔 الخطة 7 بيع ارتداد بعد الكسر: لمس 3,615. منطقة الدخول 3,615-3,625 | ستوب 3,642 | أهداف 3,590/3,560 | لوت {lot(22)}")
        # الخطة 8: شراء من دعم اليومي 3,585-3,595 (عكس الاتجاه، نص الحجم)
        if on("p8", b):
            if st["p8"] and (l <= 3568 or c > 3655):
                st["p8"] = False
            if not st["p8"] and b["t"] >= P16_FROM and c < 3580:
                ev.append("❌ الخطة 8 تلغت (إغلاق ساعة تحت 3,580، دعم اليومي انكسر)")
                retire("p8", b)
            elif not st["p8"] and 3585 <= l <= 3595 and c > 3595 and bull_rej(b):
                st["p8"] = True
                ev.append(f"🔔 الخطة 8 شراء من دعم اليومي: رفض من تحت على 3,585-3,595. دخول قريب {p(c)} | ستوب 3,568 | أهداف 3,625/3,655 | لوت {lot(c - 3568, True)} | عكس الاتجاه")
                new_trades.append(dict(name="الخطة 8", sell=False, sl=3568, tps=[3625, 3655], hits=[]))
        # الخطة 9: شراء ارتداد لسقف الصندوق المكسور 3,690 (نص الحجم، عكس الاتجاه الكبير)
        if on("p9", b) and b["t"] >= BOX_FROM:
            if st["p9"] and (l <= 3678 or h >= 3724):
                st["p9"] = False
                if l <= 3678:  # ضربت الستوب: الخطة خلصت وتنحذف
                    retire("p9", b)
            if st["p9armed"]:
                if c < 3680:
                    ev.append("❌ الخطة 9 تلغت (إغلاق تحت 3,680)")
                    st["p9armed"] = False
                    retire("p9", b)
                elif b["t"] - st["p9t"] > 24 * 3600:
                    ev.append("❌ الخطة 9 انتهى وقتها (24 ساعة بدون رجوع لـ 3,688-3,695)")
                    st["p9armed"] = False
                    retire("p9", b)
                elif b["t"] > st["p9t"] and 3688 <= l <= 3695 and c > 3695 and strong_bull(b):
                    st.update(p9armed=False, p9=True)
                    ev.append(f"🔔 الخطة 9 شراء ارتداد لسقف الصندوق: رجوع لـ 3,688-3,695 ورفض من تحت. دخول 3,693-3,697 (قريب {p(c)}) | ستوب 3,678 | أهداف 3,712/3,724 | لوت {lot(c - 3678, True)} | عكس الاتجاه الكبير، نص الحجم")
                    new_trades.append(dict(name="الخطة 9", sell=False, sl=3678, tps=[3712, 3724], hits=[]))
            elif not st["p9"] and "p9" not in retired and c > 3690 and st.get("p9seen") is None:
                st.update(p9armed=True, p9t=b["t"], p9seen=True)
        # الخطة 10: شراء اختراق القمة الأوطى 3,726.7 (نص الحجم، عكس الاتجاه الكبير)
        if on("p10", b) and b["t"] >= BOX_FROM:
            if st["p10"] and (l <= 3705 or h >= 3760):
                st["p10"] = False
            if st["p10armed"]:
                if c < 3710:
                    ev.append("❌ الخطة 10 تلغت (إغلاق تحت 3,710)")
                    st["p10armed"] = False
                    retire("p10", b)
                elif b["t"] - st["p10t"] > 48 * 3600:
                    ev.append("❌ الخطة 10 انتهى وقتها (48 ساعة بدون رجوع لـ 3,720-3,728)")
                    st["p10armed"] = False
                    retire("p10", b)
                elif b["t"] > st["p10t"] and 3720 <= l <= 3728 and c > 3720:
                    st.update(p10armed=False, p10=True)
                    ev.append(f"🔔 الخطة 10 شراء بعد اختراق القمة الأوطى: رجوع لـ 3,720-3,728 بعد إغلاق فوق 3,728. دخول 3,722-3,728 (قريب {p(c)}) | ستوب 3,705 | أهداف 3,745/3,760 | لوت {lot(c - 3705, True)} | عكس الاتجاه الكبير، نص الحجم")
                    new_trades.append(dict(name="الخطة 10", sell=False, sl=3705, tps=[3745, 3760], hits=[]))
            elif not st["p10"] and c > 3728 and st.get("p10seen") is None:
                st.update(p10armed=True, p10t=b["t"], p10seen=True)
        # الخطة 11: بيع ارتداد لسقف الصندوق بعد فشل الاختراق (ويه الاتجاه، قمم أوطى 3,726.7 ← 3,719.3 ← 3,712.6 ← 3,710.6)
        if on("p11", b) and b["t"] >= P11_FROM:
            if st["p11"] and (h >= 3713 or l <= 3650):
                st["p11"] = False
            if not st["p11"]:
                if c > 3713:
                    ev.append("❌ الخطة 11 تلغت (إغلاق ساعة فوق 3,713، القمة الأوطى انكسرت)")
                    retire("p11", b)
                elif b["t"] - P11_FROM > 48 * 3600:
                    ev.append("❌ الخطة 11 انتهى وقتها (48 ساعة بدون إشارة)")
                    retire("p11", b)
                elif 3686 <= h <= 3700 and c < 3686 and strong_bear(b):
                    st["p11"] = True
                    ev.append(f"🔔 الخطة 11 بيع ارتداد لسقف الصندوق: رجوع لـ 3,686-3,700 ورفض من فوق بعد فشل الاختراق. دخول 3,684-3,690 (قريب {p(c)}) | ستوب 3,713 | أهداف 3,661/3,650/3,640 | لوت {lot(3713 - c)} | ويه الاتجاه")
                    new_trades.append(dict(name="الخطة 11", sell=True, sl=3713, tps=[3661, 3650, 3640], hits=[]))
        # الخطة 12: بيع كسر قاعدة المثلث 3,650 (قيعان 3,652/3,654/3,653 وقمم أوطى) بإغلاق 4 ساعات
        if on("p12", b) and b["t"] >= P11_FROM:
            if st["p12"] and (h >= 3672 or l <= 3592):
                st["p12"] = False
                if h >= 3672:
                    retire("p12", b)
            if st["p12armed"]:
                if c > 3672:
                    ev.append("❌ الخطة 12 تلغت (إغلاق ساعة فوق 3,672، الكسر طلع كاذب)")
                    st["p12armed"] = False
                    retire("p12", b)
                elif b["t"] - st["p12t"] > 48 * 3600:
                    ev.append("❌ الخطة 12 انتهى وقتها (48 ساعة بدون رجوع لـ 3,645-3,658)")
                    st["p12armed"] = False
                    retire("p12", b)
                elif b["t"] > st["p12t"] and 3645 <= h <= 3660 and c < 3645 and strong_bear(b):
                    st.update(p12armed=False, p12=True)
                    ev.append(f"🔔 الخطة 12 بيع بعد كسر قاعدة المثلث: رجوع لـ 3,645-3,658 ورفض من فوق بعد إغلاق 4 ساعات تحت 3,645. دخول 3,643-3,650 (قريب {p(c)}) | ستوب 3,672 | أهداف 3,615/3,592 | لوت {lot(3672 - c)} | ويه الاتجاه")
                    new_trades.append(dict(name="الخطة 12", sell=True, sl=3672, tps=[3615, 3592], hits=[]))
            elif not st["p12"] and new_h4 and last_h4["c"] < 3645 and st.get("p12seen") is None:
                st.update(p12armed=True, p12t=b["t"], p12seen=True)
                ev.append(f"🚦⬇️ قاعدة المثلث انكسرت: إغلاق 4 ساعات تحت 3,645 ({p(last_h4['c'])}). خطط الشراء خ4 وخ6 تلغت، وخ12 تنتظر رجوع لـ 3,645-3,658 للبيع")
                for k in ("p4", "p6"):
                    if on(k, b):
                        retire(k, b)
        # الخطة 13: بيع من القمة الأوطى 3,680-3,692 (ويه الاتجاه، قمم يومية أوطى 3,726.7 ← 3,719.3 ← 3,712.6 ← 3,690.3)
        if on("p13", b) and b["t"] >= P13_FROM:
            if st.get("p13") and (h >= 3698 or l <= 3628):
                st["p13"] = False
                if h >= 3698:
                    retire("p13", b)
            if not st.get("p13") and on("p13", b):
                if c > 3698:
                    ev.append("❌ الخطة 13 تلغت (إغلاق ساعة فوق 3,698، القمة الأوطى انكسرت)")
                    retire("p13", b)
                elif b["t"] - P13_FROM > 48 * 3600:
                    ev.append("❌ الخطة 13 انتهى وقتها (48 ساعة بدون إشارة)")
                    retire("p13", b)
                elif 3676 <= h < 3698 and c < 3680 and loose_bear(b):
                    st["p13"] = True
                    ev.append(f"🔔 الخطة 13 بيع من القمة الأوطى: رجوع لـ 3,680-3,692 ورفض من فوق. دخول 3,676-3,682 (قريب {p(c)}) | ستوب 3,698 | أهداف 3,655/3,644/3,628 | لوت {lot(3698 - c)} | ويه الاتجاه | {power(strong_bear(b))}")
                    new_trades.append(dict(name="الخطة 13", sell=True, sl=3698, tps=[3655, 3644, 3628], hits=[]))
        # الخطة 14: شراء من قيعان الأسبوع 3,613-3,630 (عكس الاتجاه، نص الحجم)
        if on("p14", b) and b["t"] >= P13_FROM:
            if st.get("p14") and (l <= 3605 or h >= 3675):
                st["p14"] = False
                if l <= 3605:
                    retire("p14", b)
            if not st.get("p14") and on("p14", b):
                if c < 3605:
                    ev.append("❌ الخطة 14 تلغت (إغلاق ساعة تحت 3,605، الدعم انكسر)")
                    retire("p14", b)
                elif b["t"] - P13_FROM > 48 * 3600:
                    ev.append("❌ الخطة 14 انتهى وقتها (48 ساعة بدون إشارة)")
                    retire("p14", b)
                elif 3613 <= l <= 3630 and c > 3630 and strong_bull(b):
                    st["p14"] = True
                    ev.append(f"🔔 الخطة 14 شراء من قيعان الأسبوع: نزول لـ 3,613-3,630 ورفض من تحت. دخول 3,630-3,636 (قريب {p(c)}) | ستوب 3,605 | أهداف 3,655/3,675 | لوت {lot(c - 3605, True)} | عكس الاتجاه، نص الحجم")
                    new_trades.append(dict(name="الخطة 14", sell=False, sl=3605, tps=[3655, 3675], hits=[]))
        # الخطة 15: شراء بعد كسر صندوق الأسبوع لفوق (إغلاق 4 ساعات فوق 3,692)، عكس الاتجاه الكبير، نص الحجم
        if on("p15", b) and b["t"] >= P13_FROM:
            if st.get("p15") and (l <= 3670 or h >= 3745):
                st["p15"] = False
                if l <= 3670:
                    retire("p15", b)
            if st.get("p15armed"):
                if c < 3670:
                    ev.append("❌ الخطة 15 تلغت (إغلاق ساعة تحت 3,670 بعد الكسر، الكسر طلع كاذب)")
                    st["p15armed"] = False
                    retire("p15", b)
                elif b["t"] - st["p15t"] > 48 * 3600:
                    ev.append("❌ الخطة 15 انتهى وقتها (48 ساعة بدون رجوع لـ 3,685-3,695)")
                    st["p15armed"] = False
                    retire("p15", b)
                elif b["t"] > st["p15t"] and 3683 <= l <= 3695 and c > 3692 and strong_bull(b):
                    st.update(p15armed=False, p15=True)
                    ev.append(f"🔔 الخطة 15 شراء بعد كسر الصندوق لفوق: رجوع لـ 3,685-3,695 ورفض من تحت بعد إغلاق 4 ساعات فوق 3,692. دخول 3,692-3,698 (قريب {p(c)}) | ستوب 3,670 | أهداف 3,720/3,745 | لوت {lot(c - 3670, True)} | عكس الاتجاه الكبير، نص الحجم")
                    new_trades.append(dict(name="الخطة 15", sell=False, sl=3670, tps=[3720, 3745], hits=[]))
            elif not st.get("p15") and new_h4 and last_h4["c"] > 3692 and st.get("p15seen") is None:
                st.update(p15armed=True, p15t=b["t"], p15seen=True)
                ev.append(f"🚦⬆️ صندوق الأسبوع انكسر لفوق: إغلاق 4 ساعات فوق 3,692 ({p(last_h4['c'])}). خ15 تنتظر رجوع لـ 3,685-3,695 للشراء")
        # الخطة 16: بيع ارتداد بعد كسر قاع اليوم 3,583 (ويه الاتجاه، الهدف دعم اليومي 3,547-3,560)
        if on("p16", b) and b["t"] >= P16_FROM:
            if st.get("p16") and (h >= 3603 or l <= 3548):
                st["p16"] = False
                if h >= 3603:
                    retire("p16", b)
            if st.get("p16armed"):
                if c > 3603:
                    ev.append("❌ الخطة 16 تلغت (رجع سكّر فوق 3,603، الكسر طلع كاذب)")
                    st["p16armed"] = False
                    retire("p16", b)
                elif b["t"] - st["p16t"] > 48 * 3600:
                    ev.append("❌ الخطة 16 انتهى وقتها (48 ساعة بدون ارتداد)")
                    st["p16armed"] = False
                    retire("p16", b)
                elif b["t"] > st["p16t"] and 3584 <= h <= 3598 and 3568 <= c < 3584 and strong_bear(b):
                    st.update(p16armed=False, p16=True, p16used=True)
                    ev.append(f"🔔 الخطة 16 بيع ارتداد بعد كسر 3,583: رجوع لـ 3,584-3,598 ورفض من فوق. دخول 3,584-3,592 (قريب {p(c)}) | ستوب 3,603 | أهداف 3,560/3,548 | لوت {lot(3603 - c)} | ويه الاتجاه")
                    new_trades.append(dict(name="الخطة 16", sell=True, sl=3603, tps=[3560, 3548], hits=[]))
            elif not st.get("p16") and not st.get("p16used") and on("p16", b) and c < 3580:
                st.update(p16armed=True, p16t=b["t"])
                ev.append(f"🚦⬇️ قاع اليوم 3,583 انكسر: إغلاق ساعة تحت 3,580 ({p(c)}). خ16 تنتظر ارتداد لـ 3,584-3,598 للبيع")
        # الخطة 18: بيع من مقاومة 3,612-3,628 (قيعان الأسبوع المكسورة + EMA50 الساعة + قمة ارتداد 3,622)، ويه الاتجاه
        if on("p18", b) and b["t"] >= P18_FROM:
            if st.get("p18") and (h >= 3630 or l <= 3568):
                st["p18"] = False
                if h >= 3630:
                    retire("p18", b)
            if not st.get("p18") and not st.get("p18used"):
                if c > 3630:
                    ev.append("❌ الخطة 18 تلغت (إغلاق ساعة فوق 3,630، الارتداد صار صعود)")
                    retire("p18", b)
                elif b["t"] - P18_FROM > 48 * 3600:
                    ev.append("❌ الخطة 18 انتهى وقتها (48 ساعة بدون إشارة)")
                    retire("p18", b)
                elif 3612 <= h <= 3628 and 3596 <= c < 3610 and strong_bear(b):
                    st.update(p18=True, p18used=True)
                    ev.append(f"🔔 الخطة 18 بيع من مقاومة 3,612-3,628: ارتداد للقيعان المكسورة ورفض من فوق. دخول 3,606-3,612 (قريب {p(c)}) | ستوب 3,630 | أهداف 3,586/3,568 | لوت {lot(3630 - c)} | ويه الاتجاه")
                    new_trades.append(dict(name="الخطة 18", sell=True, sl=3630, tps=[3586, 3568], hits=[]))
        # الخطة 17: شراء من دعم اليومي 3,547-3,562 (قيعان 3,547/3,551/3,558، عكس الاتجاه، نص الحجم)
        if on("p17", b) and b["t"] >= P16_FROM:
            if st.get("p17") and (l <= 3541 or h >= 3612):
                st["p17"] = False
                if l <= 3541:
                    retire("p17", b)
            if not st.get("p17") and on("p17", b):
                if c < 3541:
                    ev.append("❌ الخطة 17 تلغت (إغلاق ساعة تحت 3,541، دعم اليومي انكسر)")
                    retire("p17", b)
                elif b["t"] - P16_FROM > 72 * 3600:
                    ev.append("❌ الخطة 17 انتهى وقتها (72 ساعة بدون إشارة)")
                    retire("p17", b)
                elif 3542 <= l <= 3566 and c > 3562 and loose_bull(b):
                    st["p17"] = True
                    ev.append(f"🔔 الخطة 17 شراء من دعم اليومي: نزول لـ 3,545-3,562 ورفض من تحت. دخول 3,558-3,564 (الإغلاق {p(c)}) | ستوب 3,541 | أهداف 3,592/3,612 | لوت {lot(3564 - 3541, True)} | عكس الاتجاه، نص الحجم | {power(strong_bull(b))}")
                    new_trades.append(dict(name="الخطة 17", sell=False, sl=3541, tps=[3592, 3612], hits=[]))
        # الخطة 19: شراء إذا انكسرت قمة 22/12 (3,630) وثبت السعر فوقها (نص الحجم، عكس الاتجاه اليومي)
        if on("p19", b) and b["t"] >= P19_FROM:
            if st.get("p19armed"):
                if c < 3612:
                    ev.append("❌ الخطة 19 تلغت (رجع سكّر تحت 3,612، الاختراق طلع كاذب)")
                    st["p19armed"] = False
                    retire("p19", b)
                elif b["t"] - st["p19t"] > 48 * 3600:
                    ev.append("❌ الخطة 19 انتهى وقتها (48 ساعة بدون رجوع)")
                    st["p19armed"] = False
                    retire("p19", b)
                elif b["t"] > st["p19t"] and 3613 <= l <= 3635 and 3626 <= c < 3645 and loose_bull(b):
                    st.update(p19armed=False, p19=True)
                    ev.append(f"🔔 الخطة 19 شراء اختراق 3,630: رجوع لـ 3,618-3,632 ورفض من تحت. دخول 3,626-3,632 (الإغلاق {p(c)}) | ستوب 3,612 | أهداف 3,658/3,680 | لوت {lot(3632 - 3612, True)} | عكس الاتجاه اليومي، نص الحجم | {power(strong_bull(b))}")
                    new_trades.append(dict(name="الخطة 19", sell=False, sl=3612, tps=[3658, 3680], hits=[]))
            elif not st.get("p19") and c > 3632:
                st.update(p19armed=True, p19t=b["t"])
                ev.append(f"🚦⬆️ قمة 3,630 انكسرت: إغلاق ساعة فوق 3,632 ({p(c)}). خ19 تنتظر رجوع لـ 3,618-3,632 للشراء، وخطط البيع القريبة ضعفت")
        # الخطة 21: بيع من صندوق 21/12 المكسور 3,640-3,652 ومتوسط 50 مال الأربع ساعات ~3,655 (ويه الاتجاه، بدل خ13)
        if on("p21", b) and b["t"] >= P21_FROM:
            if st.get("p21") and (h >= 3664 or l <= 3600):
                st["p21"] = False
                retire("p21", b)
            if not st.get("p21") and on("p21", b):
                if c > 3664:
                    ev.append("❌ الخطة 21 تلغت (إغلاق ساعة فوق 3,664، المقاومة انكسرت)")
                    retire("p21", b)
                elif b["t"] - P21_FROM > 72 * 3600:
                    ev.append("❌ الخطة 21 انتهى وقتها (72 ساعة بدون إشارة)")
                    retire("p21", b)
                elif 3640 <= h < 3664 and 3626 <= c < 3646 and loose_bear(b):
                    st["p21"] = True
                    ev.append(f"🔔 الخطة 21 بيع من مقاومة 3,642-3,658: رجوع للمقاومة ورفض من فوق. دخول 3,640-3,646 (الإغلاق {p(c)}) | ستوب 3,664 | أهداف 3,618/3,600 | لوت {lot(3664 - 3640)} | ويه الاتجاه | {power(strong_bear(b))}")
                    new_trades.append(dict(name="الخطة 21", sell=True, sl=3664, tps=[3618, 3600], hits=[]))
        # الخطة 20: بيع إذا انكسر دعم اليومي 3,547 (ويه الاتجاه)
        if on("p20", b) and b["t"] >= P19_FROM:
            if st.get("p20armed"):
                if c > 3562:
                    ev.append("❌ الخطة 20 تلغت (رجع سكّر فوق 3,562، الكسر طلع كاذب)")
                    st["p20armed"] = False
                    retire("p20", b)
                elif b["t"] - st["p20t"] > 48 * 3600:
                    ev.append("❌ الخطة 20 انتهى وقتها (48 ساعة بدون ارتداد)")
                    st["p20armed"] = False
                    retire("p20", b)
                elif b["t"] > st["p20t"] and 3540 <= h < 3562 and 3528 <= c < 3547 and loose_bear(b):
                    st.update(p20armed=False, p20=True)
                    ev.append(f"🔔 الخطة 20 بيع كسر دعم اليومي 3,547: رجوع لـ 3,543-3,560 ورفض من فوق. دخول 3,543-3,550 (الإغلاق {p(c)}) | ستوب 3,562 | أهداف 3,520/3,503 | لوت {lot(3562 - 3543)} | ويه الاتجاه | {power(strong_bear(b))}")
                    new_trades.append(dict(name="الخطة 20", sell=True, sl=3562, tps=[3520, 3503], hits=[]))
            elif not st.get("p20") and c < 3541:
                st.update(p20armed=True, p20t=b["t"])
                ev.append(f"🚦⬇️ دعم اليومي 3,547 انكسر: إغلاق ساعة تحت 3,541 ({p(c)}). خ20 تنتظر ارتداد لـ 3,543-3,560 للبيع")
        # الإضافية
        if on("x", b):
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
        # 🚦 صندوق 17/12 (3,667-3,690): السعر محصور بيه من الفجر قبل الأخبار. معلومة عن الاتجاه، مو دخول
        if BOX_FROM <= b["t"] < BOX_TO:
            if c <= 3690:
                st["bxu"] = True
            elif st.get("bxu"):
                st["bxu"] = False
                ev.append(f"🚦⬆️ الذهب كسر الصندوق لفوق: إغلاق ساعة فوق 3,690 ({p(c)}). الهدف الجاي 3,705-3,710، وهناك انتظر إشارة خ5 (بيع)")
            if c >= 3667:
                st["bxd"] = True
            elif st.get("bxd"):
                st["bxd"] = False
                ev.append(f"🚦⬇️ الذهب كسر الصندوق لتحت: إغلاق ساعة تحت 3,667 ({p(c)}). الهدف الجاي 3,645-3,655، وهناك انتظر إشارة خ6 (شراء)")
        # إشارة بوقت ممنوع ما ندخل وياها، فما تنحسب
        trades += [open_trade(t, c, ENTRY.get(t["name"])) for t in new_trades] if not blocked(b) else []
        if dropped:
            trades = [t for t in trades if not any(t["name"] == n or t["name"].startswith(n + " ") for n in dropped)]
        blk = blocked(b)
        if blk:
            ev = [e + f" (⛔ وقت ممنوع: {blk})" if e.startswith("🔔") else e for e in ev]
        if ev:
            events.append((b["t"], ev))

    last = bars[-1]
    t_last = datetime.fromtimestamp(last["t"] + 3600, BGD).strftime("%Y-%m-%d %H:%M")
    out = [f"🕐 آخر شمعة ساعة مسكّرة: {t_last} بغداد"]
    out.append(f"💰 الذهب (OANDA): إغلاق {p(last['c'])} | أعلى {p(last['h'])} | أدنى {p(last['l'])} | السعر هسه {p(spot)}")
    if h4_closed:
        last_h4 = h4_closed[-1]
    if last_h4:
        out.append(f"🕓 آخر شمعة 4 ساعات مسكّرة: إغلاق {p(last_h4['c'])}")
    try:
        dxy = tv_run('CAPITALCOM:DXY', only_last=True)['last'][3]
        out.append(f"💵 DXY: {p(dxy)}")
    except Exception:
        pass
    dxy = locals().get("dxy")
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
    status["خ6 شراء كسر كاذب"] = "إشارة فعّالة" if st["p6"] else "صار كسر كاذب، تنتظر رجوع لـ 3,645-3,655 بشمعة رفض" if st["p6armed"] else "تنتظر إغلاق ساعة فوق 3,655 (إلغاء خ1)"
    status["خ7 بيع كسر قاع اليوم"] = ("صار كسر، فعّالة" + (" (لمس الارتداد)" if st["p7rt"] else "")) if st["p7"] else "تنتظر إغلاق ساعة تحت 3,612"
    status["خ8 شراء دعم اليومي"] = "إشارة فعّالة" if st["p8"] else "تنتظر شمعة رفض تنزل لـ 3,585-3,595 وتسكّر فوق 3,595"
    status["خ9 شراء سقف الصندوق"] = "إشارة فعّالة" if st["p9"] else "الصندوق انكسر، تنتظر رجوع لـ 3,688-3,695 بشمعة رفض" if st["p9armed"] else "تنتظر إغلاق ساعة فوق 3,690"
    status["خ10 شراء اختراق القمة"] = "إشارة فعّالة" if st["p10"] else "صار اختراق، تنتظر رجوع لـ 3,720-3,728" if st["p10armed"] else "تنتظر إغلاق ساعة فوق 3,728"
    status["خ11 بيع ارتداد لسقف الصندوق"] = "إشارة فعّالة" if st.get("p11") else "تنتظر رجوع لـ 3,686-3,700 وشمعة رفض تسكّر تحت 3,686"
    status["خ12 بيع كسر المثلث"] = "إشارة فعّالة" if st.get("p12") else "المثلث انكسر، تنتظر رجوع لـ 3,645-3,658 بشمعة رفض" if st.get("p12armed") else "تنتظر إغلاق 4 ساعات تحت 3,645"
    status["خ13 بيع القمة الأوطى"] = "إشارة فعّالة" if st.get("p13") else "تنتظر رجوع لـ 3,676-3,692 وشمعة حمرة تسكّر تحت 3,680"
    status["خ14 شراء قيعان الأسبوع"] = "إشارة فعّالة" if st.get("p14") else "تنتظر نزول لـ 3,613-3,630 وشمعة رفض تسكّر فوق 3,630"
    status["خ15 شراء كسر الصندوق لفوق"] = "إشارة فعّالة" if st.get("p15") else "الصندوق انكسر، تنتظر رجوع لـ 3,685-3,695 بشمعة رفض" if st.get("p15armed") else "تنتظر إغلاق 4 ساعات فوق 3,692"
    status["خ16 بيع ارتداد بعد كسر 3,583"] = "إشارة فعّالة" if st.get("p16") else "القاع انكسر، تنتظر ارتداد لـ 3,584-3,598 بشمعة رفض" if st.get("p16armed") else "تنتظر إغلاق ساعة تحت 3,580"
    status["خ17 شراء دعم 3,547-3,562"] = "إشارة فعّالة" if st.get("p17") else "تنتظر نزول لـ 3,542-3,566 وشمعة خضرة تسكّر فوق 3,562"
    status["خ18 بيع مقاومة 3,612-3,628"] = "إشارة فعّالة" if st.get("p18") else "تنتظر شمعة ساعة توصل 3,612-3,628 وتسكّر حمرة تحت 3,610"
    status["خ19 شراء اختراق 3,630"] = "إشارة فعّالة" if st.get("p19") else "القمة انكسرت، تنتظر رجوع لـ 3,618-3,635 وشمعة خضرة" if st.get("p19armed") else "تنتظر إغلاق ساعة فوق 3,632"
    status["خ21 بيع مقاومة 3,642-3,658"] = "إشارة فعّالة" if st.get("p21") else "تنتظر رجوع لـ 3,640-3,660 وشمعة حمرة تسكّر تحت 3,646"
    status["خ20 بيع كسر دعم 3,547"] = "إشارة فعّالة" if st.get("p20") else "الدعم انكسر، تنتظر ارتداد لـ 3,540-3,560 وشمعة حمرة" if st.get("p20armed") else "تنتظر إغلاق ساعة تحت 3,541"
    status["إضافية بيع صغير"] = "إشارة فعّالة" if st["x"] else "تنتظر شمعة رفض توصل 3,740-3,760 وتسكّر تحت 3,740"
    SKEY = {"خ1": "p1", "خ2": "p2", "خ3": "p3", "خ4": "p4", "خ5": "p5", "خ6": "p6", "خ7": "p7", "خ8": "p8", "خ9": "p9", "خ10": "p10", "خ11": "p11", "خ12": "p12", "خ13": "p13", "خ14": "p14", "خ15": "p15", "خ16": "p16", "خ17": "p17", "خ18": "p18", "خ19": "p19", "خ20": "p20", "خ21": "p21", "إضافية": "x", "الإضافية": "x"}
    status = {k: v for k, v in status.items() if SKEY[k.split()[0]] not in retired}
    if trades:
        out.append("\n📈 إشارات بعدها مفتوحة: " + "، ".join(f"{t['name']} (وصلت {len(t['hits'])} من {len(t['tps'])} أهداف، الستوب {p(t['sl'])}" + ("" if t["fill"] is not None else f"، بعدها تنتظر الدخول {p(t['limit'])}") + ")" for t in trades))
    out.append("\n📋 حالة الخطط:")
    out += [f"• {k}: {v}" for k, v in status.items()]

    near, near_keys = [], []
    for lv, up, nm in [(3642, False, "خ21"), (3632, False, "خ19"), (3541, True, "خ20"), (3612, False, "خ18"), (3580, True, "خ16"), (3562, True, "خ17"), (3692, False, "خ15"), (3680, False, "خ13"), (3630, True, "خ14"), (3686, False, "خ11"), (3645, True, "خ12"), (3695, True, "خ9"), (3728, False, "خ10"), (3612, True, "خ7"), (3595, True, "خ8"), (3635, True, "خ1"), (3655, True, "خ4"), (3705, False, "خ5"), (3740, False, "الإضافية"), (3780, False, "خ2"), (3800, False, "خ3")]:
        if SKEY[nm] in retired:
            continue
        d = last["c"] - lv if up else lv - last["c"]
        if 0 <= d <= NEAR:
            near.append(f"{p(lv)} ({nm}) على بعد {p(d)}$ {'فوق' if up else 'تحت'}")
            near_keys.append(lv)
    out.append("\n📡 قريب من: " + ("، ".join(near) if near else "ماكو مستوى ضمن 10$"))
    edge = [lv for lv in TRIGGERS if abs(last["c"] - lv) <= 3]
    if edge:
        out.append("⚠️ الإغلاق على حافة " + "، ".join(p(x) for x in edge) + " (ضمن 3$)" + "، تأكد من الشارت قبل أي قرار")

    # شنو الجديد من آخر تشغيل
    prev = data.get("state", {})
    last_seen = prev.get("last_bar_t", last["t"] - 1)
    # كل حدث نتذكر إذا انذكر قبل (بوقته ونصه)، حتى ما يضيع حدث ولا يتكرر
    log = list(data.get("log", []))
    reported = set(prev.get("reported", [f"{t}|{e}" for t, ev in events if t <= last_seen for e in ev]))
    new = []
    for t, ev in events:
        for e in ev:
            key = f"{t}|{e}"
            # أحداث قديمة (أقدم من 6 ساعات قبل آخر فحص) ما تنعرض: هاي تطلع من بداية نافذة الشموع لما تتزحزح
            if t < last_seen - 6 * 3600:
                reported.add(key)
                continue
            if key not in reported:
                reported.add(key)
                new.append(f"{datetime.fromtimestamp(t + 3600, BGD).strftime('%d/%m %H:%M')}: {fmt_signal(e)}")
                log.append([t + 3600, e])
    cutoff = last["t"] - 10 * 24 * 3600
    for k, v in status.items():
        if prev.get("status", {}).get(k) not in (None, v):
            new.append(f"تغيّرت حالة {k}: {v}")
    for lv in near_keys:
        if lv not in prev.get("near", []):
            new.append(f"📡 السعر صار قريب من {p(lv)}")
    # 📍 السعر دخل منطقة خطة (شمعة الساعة المسكّرة لمست المنطقة): تنبيه مبكر حتى تراقب الشارت، مو إشارة دخول
    in_zones = [k for k, nm, lo, hi in ZONES if k not in retired and (k != "p15" or st.get("p15armed")) and (k not in ("p16", "p19", "p20") or st.get(k + "armed")) and last["l"] <= hi and last["h"] >= lo]
    for k, nm, lo, hi in ZONES:
        if k in in_zones and k not in prev.get("zones", []):
            new.append(f"📡📍 السعر دخل منطقة {nm} ({p(lo)}-{p(hi)}). مو إشارة بعد: افتح الشارت وراقب، والإشارة تطلع إذا تحقق الشرط")
    if in_zones:
        out.append("📍 السعر داخل منطقة: " + "، ".join(nm for k, nm, lo, hi in ZONES if k in in_zones))
    closed = [b for b in bars if b["t"] + 3600 <= time.time()]
    data["state"] = {"zones": in_zones, "last_bar_t": last["t"], "status": status, "near": near_keys, "retired": retired,
                     "anchors": [[b["t"], [b["o"], b["h"], b["l"], b["c"]]] for b in closed[-1:-6:-1]],
                     "reported": sorted(k for k in reported if int(k.split("|")[0]) >= cutoff)}
    data["log"] = log[-60:]
    save_data(data)

    # بيانات لوحة الخطط (gold_dashboard.py يبني منها الصفحة)
    try:
        dash = {"updated": int(time.time()), "spot": spot, "dxy": dxy, "last_t": last["t"],
                "bars": [[b["t"], b["o"], b["h"], b["l"], b["c"]] for b in allbars[-96:]],
                "status": {SKEY[k.split()[0]]: v for k, v in status.items()},
                "trades": [{"name": t["name"], "sell": t["sell"], "sl": t["sl"], "tps": t["tps"], "hits": t["hits"], "fill": t["fill"], "limit": t["limit"]} for t in trades],
                "events": log[-40:]}
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".gold_dash.json"), "w") as f:
            json.dump(dash, f, ensure_ascii=False)
    except Exception as e:
        print(f"(ما گدرت أحفظ بيانات اللوحة: {e})", file=sys.stderr)

    if new:
        out.insert(0, "🆕 الجديد (🕐 فريم الساعة):\n" + "\n".join(new) + "\n")
    out.append(f"\nℹ️ كلشي من شارت TradingView الحقيقي (OANDA:XAUUSD)، وصورة الشارت محفوظة بـ {SHOT}.")
    out.append("⚠️ تحليل تعليمي مو توصية، القرار والمخاطرة عليك")
    if not new and "--full" not in sys.argv:
        print(f"NO_CHANGE | {datetime.now(BGD).strftime('%H:%M')} | السعر {p(spot)} | آخر إغلاق {p(last['c'])}")
    else:
        print("\n".join(out))


if __name__ == "__main__":
    main()
