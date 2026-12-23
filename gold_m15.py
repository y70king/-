#!/usr/bin/env python3
"""مراقبة إغلاق شموع الربع ساعة للذهب (OANDA:XAUUSD) لخطط السكالبنك ر1-ر4.
يقرا شموع 15 دقيقة من شارت TradingView، ويفحص بس الشموع المسكّرة اللي إجت بعد آخر فحص.
الناتج: NO_CHANGE بسطر، أو "🆕 الجديد" ويه الأحداث. تحليل تعليمي مو توصية."""
import json
import os
import subprocess
import time
from datetime import datetime

import gold_status as g

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, ".gold_m15.json")
SHOT = os.path.join(HERE, "tv_m15.png")
M = 900
# الخطط صالحة لحد قبل خبر PCE (الأربعاء 23/12 16:00 بغداد)، وبعدها نحتاج خطط جديدة
VALID_UNTIL = int(datetime(2026, 12, 23, 16, 0, tzinfo=g.BGD).timestamp())

# ر1-ر4 خلصت يوم 22/12 (السعر نزل 40$ تحت مستوياتها)، وانحذفت بطلب المستخدم. بقت أسماؤها حتى السجل القديم يقرا.
OLD_PLANS = {
    "r1": "ر1 بيع سقف الصندوق الصغير",
    "r2": "ر2 بيع كسر القاع",
    "r3": "ر3 شراء من القاع",
    "r4": "ر4 شراء كسر السقف",
}
# ر5 (ربحت الهدفين) ور6 (ضربت الستوب) خلصن يوم 22/12 وانحذفن
OLD_PLANS.update({"r5": "ر5 بيع ارتداد لـ 3,595-3,603", "r6": "ر6 بيع كسر 3,582"})
PLANS = {
    "r8": "ر8 بيع رفض من 3,615-3,625",
    "r7": "ر7 بيع كسر قاع اليوم 3,568",
    "r9": "ر9 بيع كسر صندوق المسا 3,585",
    "r10": "ر10 شراء ارتداد من قاع اليوم 3,568",
    "r11": "ر11 بيع ارتداد لـ 3,596-3,606",
    "r12": "ر12 بيع رفض من 3,612-3,625",
}


def fetch():
    env = dict(os.environ, TV_INTERVAL="15")
    err = "?"
    for _ in range(2):
        try:
            r = subprocess.run(["node", os.path.join(HERE, "tv_bars.js"), SHOT, "OANDA:XAUUSD"],
                               capture_output=True, text=True, timeout=240, env=env)
            d = json.loads(r.stdout.strip().splitlines()[-1])
            if d.get("bars"):
                return d
            err = d.get("error", "ماكو شموع")
        except Exception as e:  # noqa: BLE001
            err = str(e)
    raise RuntimeError(err)


def body(b):
    return abs(b["c"] - b["o"])


def upper(b):
    return b["h"] - max(b["o"], b["c"])


def lower(b):
    return min(b["o"], b["c"]) - b["l"]


def main():
    now = time.time()
    try:
        d = fetch()
    except Exception as e:  # noqa: BLE001
        print(f"ERROR | ما گدرت أقرا شارت الربع ساعة: {e}")
        return
    ob = d["bars"]
    try:
        with open(STATE) as f:
            st = json.load(f)
    except Exception:  # noqa: BLE001
        st = None

    def step(t, k):
        t += k * M
        while not g.is_open(t):
            t += k * M
        return t

    # الأوقات: نثبّتها على شمعة مسكّرة نعرف وقتها من الفحص السابق (نفس الأرقام بالضبط)،
    # وإذا ما لگينا، نعد لورا من الساعة (آخر شمعة = المفتوحة إذا السوق شغّال)
    j = tj = None
    for at, aohlc in (st or {}).get("anchors", []):
        for i in range(len(ob) - 1, -1, -1):
            if [round(x, 3) for x in ob[i]] == [round(x, 3) for x in aohlc]:
                j, tj = i, at
                break
        if j is not None:
            break
    if j is None:
        cur = int(now // M * M)
        # بعد فتح السوق مباشرة الشارت ما يكون بيه شمعة جديدة بعد، فآخر شمعة تكون المسكّرة
        j, tj = len(ob) - 1, cur if g.is_open(cur) and g.is_open(cur - M) else step(cur, -1)
    times = [0] * len(ob)
    times[j] = tj
    for i in range(j + 1, len(ob)):
        times[i] = step(times[i - 1], 1)
    for i in range(j - 1, -1, -1):
        times[i] = step(times[i + 1], -1)
    bars = [{"t": tt, "o": o[0], "h": o[1], "l": o[2], "c": o[3]} for tt, o in zip(times, ob) if tt <= now]
    closed = [b for b in bars if b["t"] + M <= now]
    if not closed:
        print("ERROR | ماكو شموع ربع ساعة مسكّرة")
        return
    last = closed[-1]
    if now - (last["t"] + M) > 2 * 3600:
        print(f"CLOSED | السوق مسكّر، آخر سعر {g.p(last['c'])}")
        return

    if not st:
        # أول تشغيل: نبدي من إغلاق الشمعة الحالية، ما نرجع للقديم
        st = {"last_t": last["t"] - M, "armed": {}, "trades": [], "log": []}
    # شيل الخطط المحذوفة من الانتظار
    st["armed"] = {k: v for k, v in st.get("armed", {}).items() if k in PLANS}

    new = []
    for b in closed:
        if b["t"] <= st["last_t"]:
            continue
        o, h, l, c = b["o"], b["h"], b["l"], b["c"]
        tm = datetime.fromtimestamp(b["t"] + M, g.BGD).strftime("%H:%M")
        ev = []
        # متابعة الصفقات المفتوحة
        for tr in list(st["trades"]):
            ev += g.advance(tr, b)
            if tr.get("done"):
                st["trades"].remove(tr)
        active = {tr["k"] for tr in st["trades"]}
        blocked = g.blocked({"t": b["t"] - (b["t"] % 3600)})
        valid = b["t"] < VALID_UNTIL

        def signal(k, sell, entry, sl, tps, why, strong):
            if k in active:
                return
            if blocked:
                ev.append(f"⛔ {PLANS[k]}: تحقق الشرط بس بوقت ممنوع ({blocked})، لا تدخل")
                return
            ev.append(f"🔔 ⏱️ فريم الربع ساعة | {PLANS[k]} ({'🔴 بيع' if sell else '🟢 شراء'})\n"
                      f"   📌 السبب: {why}\n   ▶️ الدخول: {entry} (الإغلاق {g.p(c)})\n"
                      f"   🛑 الستوب: {g.p(sl)}\n   🎯 الأهداف: {' ← '.join(g.p(x) for x in tps)}\n"
                      f"   📦 اللوت: 0.01 بس (سكالبنك)\n   {g.power(strong)}")
            zone = tuple(float(x.replace(",", "")) for x in entry.split("-"))
            st["trades"].append(g.open_trade({"k": k, "name": PLANS[k].split()[0], "sell": sell, "sl": sl, "tps": tps, "hits": []}, c, zone))

        if valid:
            # ر8: رفض من 3,615-3,625 (قيعان الأسبوع المكسورة + قمة الارتداد 3,622)، إغلاق تحت 3,612 بذيل من فوق
            if "r8" not in active and "r8" not in st.get("used", []) and 3612 <= h < 3627 and 3600 <= c < 3612 and (c < o or upper(b) >= max(1.5 * body(b), 3)):
                signal("r8", True, "3,610-3,614", 3627, [3590, 3570], "ارتد لمقاومة 3,612-3,625 وانرفض", upper(b) >= max(1.5 * body(b), 3))
                st.setdefault("used", []).append("r8")
            # ر7: إغلاق ربع تحت 3,566 (قاع اليوم 3,568) يسلّح، وبعدها ارتداد لـ 3,566-3,572 ورفض
            a7 = st["armed"].get("r7")
            if a7 and c > 3576:
                ev.append("❌ ر7 تلغت (رجع سكّر فوق 3,576، الكسر طلع كاذب)")
                st["armed"].pop("r7")
                st.setdefault("used", []).append("r7")
            elif a7 and b["t"] > a7 and 3564 <= h < 3576 and 3556 <= c < 3567:
                signal("r7", True, "3,566-3,570", 3576, [3554, 3548], "انكسر قاع اليوم 3,568 ورجع يختبره وانرفض", h >= 3566 and c <= o)
                st["armed"].pop("r7")
                st.setdefault("used", []).append("r7")
            elif not a7 and c < 3566 and "r7" not in active and "r7" not in st.get("used", []):
                st["armed"]["r7"] = b["t"]
                ev.append(f"🚦⬇️ ر7: شمعة ربع ساعة سكّرت تحت قاع اليوم 3,566 ({g.p(c)}). ننتظر ارتداد لـ 3,566-3,570 للبيع")
            # ر9: صندوق المسا 3,585-3,598. إغلاق ربع تحت 3,584 يسلّح، وبعدها ارتداد لـ 3,585-3,590 ورفض
            a9 = st["armed"].get("r9")
            if a9 and c > 3595:
                ev.append("❌ ر9 تلغت (رجع سكّر فوق 3,595، الكسر طلع كاذب)")
                st["armed"].pop("r9")
                st.setdefault("used", []).append("r9")
            elif a9 and b["t"] > a9 and 3583 <= h < 3595 and 3574 <= c < 3585:
                signal("r9", True, "3,585-3,589", 3595, [3573, 3568], "انكسر صندوق المسا 3,585 ورجع يختبره وانرفض", h >= 3585 and c <= o)
                st["armed"].pop("r9")
                st.setdefault("used", []).append("r9")
            elif not a9 and c < 3584 and "r9" not in active and "r9" not in st.get("used", []):
                st["armed"]["r9"] = b["t"]
                ev.append(f"🚦⬇️ ر9: شمعة ربع ساعة سكّرت تحت صندوق المسا 3,584 ({g.p(c)}). ننتظر ارتداد لـ 3,585-3,589 للبيع")
            # ر11 (23/12 الصبح): بيع ارتداد للمتوسطات والقيعان المكسورة 3,596-3,606 بعد النزول من 3,612 (ويه الاتجاه)
            if "r11" not in active and "r11" not in st.get("used", []):
                if c > 3608:
                    ev.append("❌ ر11 تلغت (إغلاق ربع فوق 3,608)")
                    st.setdefault("used", []).append("r11")
                elif 3596 <= h < 3608 and 3587 <= c < 3600 and (c < o or upper(b) >= max(1.5 * body(b), 3)):
                    signal("r11", True, "3,596-3,601", 3608, [3584, 3570], "ارتد للمتوسطات والقيعان المكسورة 3,596-3,606 وانرفض", upper(b) >= max(1.5 * body(b), 3))
                    st.setdefault("used", []).append("r11")
            # ر12 (23/12 قبل الظهر): بيع رفض من مقاومة 3,612-3,625 بعد صعود 3,583-3,610 (ويه الاتجاه الكبير)
            if "r12" not in active and "r12" not in st.get("used", []):
                if c > 3625:
                    ev.append("❌ ر12 تلغت (إغلاق ربع فوق 3,625)")
                    st.setdefault("used", []).append("r12")
                elif 3612 <= h < 3627 and 3600 <= c <= 3614 and (c < o or upper(b) >= max(1.5 * body(b), 3)):
                    signal("r12", True, "3,611-3,615", 3627, [3595, 3584], "وصل مقاومة 3,612-3,625 وانرفض", upper(b) >= max(1.5 * body(b), 3))
                    st.setdefault("used", []).append("r12")
            # ر10: شراء إذا قاع 3,568 صمد: نزول لـ 3,565-3,575 وإغلاق فوق 3,573 بذيل طويل من تحت (عكس الاتجاه)
            if "r10" not in active and "r10" not in st.get("used", []):
                if c < 3564:
                    ev.append("❌ ر10 تلغت (إغلاق ربع تحت 3,564، القاع ما صمد)")
                    st.setdefault("used", []).append("r10")
                elif 3565 <= l <= 3578 and 3573 <= c <= 3584 and (lower(b) >= max(1.5 * body(b), 3) or (c > o and lower(b) >= 0.5 * body(b))):
                    signal("r10", False, "3,573-3,577", 3564, [3592, 3605], "نزل لقاع اليوم 3,568 وصمد، وسكّر فوقه. عكس الاتجاه الكبير", lower(b) >= max(1.5 * body(b), 3))
                    st.setdefault("used", []).append("r10")
        for e in ev:
            new.append(f"{tm}: {e}")
            st["log"].append([b["t"] + M, e])
        st["last_t"] = b["t"]

    st["log"] = st["log"][-40:]
    st["bars"] = [[b["t"], b["o"], b["h"], b["l"], b["c"]] for b in bars[-96:]]
    st["spot"] = d["last"][3] if d.get("last") else last["c"]
    st["updated"] = int(now)
    st["anchors"] = [[b["t"], [b["o"], b["h"], b["l"], b["c"]]] for b in closed[-1:-6:-1]]
    with open(STATE, "w") as f:
        json.dump(st, f)

    tm = datetime.fromtimestamp(last["t"] + M, g.BGD).strftime("%H:%M")
    if not new:
        print(f"NO_CHANGE | ربع {tm} | إغلاق {g.p(last['c'])}")
        return
    out = ["🆕 الجديد (⏱️ فريم الربع ساعة):"] + new
    out.append(f"\n⏱️ آخر شمعة ربع ساعة مسكّرة: {tm} | فتح {g.p(last['o'])} | أعلى {g.p(last['h'])} | أدنى {g.p(last['l'])} | إغلاق {g.p(last['c'])}")
    if st["trades"]:
        out.append("📈 مفتوحة: " + "، ".join(f"{t['name']} (ستوب {g.p(t['sl'])}" + ("" if t["fill"] is not None else f"، بعدها تنتظر الدخول {g.p(t['limit'])}") + ")" for t in st["trades"]))
    if st["armed"]:
        out.append("🚦 تنتظر ارتداد: " + "، ".join(PLANS[k] for k in st["armed"]))
    if last["t"] >= VALID_UNTIL:
        out.append("⏰ خطط الربع ساعة خلص وقتها (قبل خبر PCE)، نحتاج خطط جديدة")
    out.append("⚠️ تحليل تعليمي مو توصية، القرار والمخاطرة عليك")
    print("\n".join(out))


if __name__ == "__main__":
    main()
