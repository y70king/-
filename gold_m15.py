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

PLANS = {
    "r1": "ر1 بيع سقف الصندوق الصغير",
    "r2": "ر2 بيع كسر القاع",
    "r3": "ر3 شراء من القاع",
    "r4": "ر4 شراء كسر السقف",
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

    new = []
    for b in closed:
        if b["t"] <= st["last_t"]:
            continue
        o, h, l, c = b["o"], b["h"], b["l"], b["c"]
        tm = datetime.fromtimestamp(b["t"] + M, g.BGD).strftime("%H:%M")
        ev = []
        # متابعة الصفقات المفتوحة
        for tr in list(st["trades"]):
            if (tr["sell"] and h >= tr["sl"]) or (not tr["sell"] and l <= tr["sl"]):
                ev.append(f"🛑 {tr['name']} ضربت الستوب {g.p(tr['sl'])}")
                st["trades"].remove(tr)
                continue
            for i, tp in enumerate(tr["tps"]):
                if i in tr["hits"]:
                    continue
                if (tr["sell"] and l <= tp) or (not tr["sell"] and h >= tp):
                    tr["hits"].append(i)
                    ev.append(f"🎯 {tr['name']} وصلت الهدف {i + 1} ({g.p(tp)})")
            if len(tr["hits"]) == len(tr["tps"]):
                st["trades"].remove(tr)
        active = {tr["k"] for tr in st["trades"]}
        blocked = g.blocked({"t": b["t"] - (b["t"] % 3600)})
        valid = b["t"] < VALID_UNTIL

        def signal(k, sell, entry, sl, tps, why):
            if k in active:
                return
            if blocked:
                ev.append(f"⛔ {PLANS[k]}: تحقق الشرط بس بوقت ممنوع ({blocked})، لا تدخل")
                return
            ev.append(f"🔔 ⏱️ فريم الربع ساعة | {PLANS[k]} ({'🔴 بيع' if sell else '🟢 شراء'})\n"
                      f"   📌 السبب: {why}\n   ▶️ الدخول: {entry} (الإغلاق {g.p(c)})\n"
                      f"   🛑 الستوب: {g.p(sl)}\n   🎯 الأهداف: {' ← '.join(g.p(x) for x in tps)}\n"
                      f"   📦 اللوت: 0.01 بس (سكالبنك)")
            st["trades"].append({"k": k, "name": PLANS[k].split()[0], "sell": sell, "sl": sl, "tps": tps, "hits": []})

        if valid:
            # ر1: رفض من 3,625-3,631 وإغلاق تحت 3,624
            if 3625 <= h <= 3633 and c < 3624 and upper(b) >= max(body(b), 1.5) and (c <= o or upper(b) >= 2 * body(b)):
                signal("r1", True, "3,622-3,624", 3635, [3615, 3612], "وصل سقف 3,625-3,631 وانرفض وسكّر تحت 3,624")
            # ر2: إغلاق تحت 3,611 يسلّح، وبعدها ارتداد لـ 3,611-3,615 ورفض
            a2 = st["armed"].get("r2")
            if a2 and c > 3620:
                ev.append("❌ ر2 تلغت (رجع سكّر فوق 3,620، الكسر طلع كاذب)")
                st["armed"].pop("r2")
            elif a2 and b["t"] > a2 and 3610 <= h <= 3616 and c < 3611 and c <= o:
                signal("r2", True, "3,611-3,614", 3620, [3600, 3592], "انكسر قاع 3,612 ورجع يختبره وانرفض")
                st["armed"].pop("r2")
            elif not a2 and c < 3611 and "r2" not in active:
                st["armed"]["r2"] = b["t"]
                ev.append(f"🚦⬇️ ر2: شمعة ربع ساعة سكّرت تحت 3,611 ({g.p(c)}). ننتظر ارتداد لـ 3,611-3,614 للبيع")
            # ر3: ذيل طويل من تحت على 3,612-3,615 وإغلاق فوق 3,617
            if 3612 <= l <= 3615 and c > 3617 and lower(b) >= max(1.5 * body(b), 3):
                signal("r3", False, "3,617-3,619", 3608, [3625, 3631], "نزل للقاع 3,612-3,615 وارتد بذيل طويل")
            # ر4: إغلاق فوق 3,632 يسلّح، وبعدها رجوع لـ 3,628-3,631 وإغلاق فوق 3,631
            a4 = st["armed"].get("r4")
            if a4 and c < 3622:
                ev.append("❌ ر4 تلغت (رجع سكّر تحت 3,622، الكسر طلع كاذب)")
                st["armed"].pop("r4")
            elif a4 and b["t"] > a4 and 3627 <= l <= 3631 and c > 3631 and c >= o:
                signal("r4", False, "3,628-3,631", 3622, [3645, 3648], "انكسر سقف 3,632 ورجع يختبره وصمد")
                st["armed"].pop("r4")
            elif not a4 and c > 3632 and "r4" not in active:
                st["armed"]["r4"] = b["t"]
                ev.append(f"🚦⬆️ ر4: شمعة ربع ساعة سكّرت فوق 3,632 ({g.p(c)}). ننتظر رجوع لـ 3,628-3,631 للشراء")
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
        out.append("📈 مفتوحة: " + "، ".join(f"{t['name']} (ستوب {g.p(t['sl'])})" for t in st["trades"]))
    if st["armed"]:
        out.append("🚦 تنتظر ارتداد: " + "، ".join(PLANS[k] for k in st["armed"]))
    if last["t"] >= VALID_UNTIL:
        out.append("⏰ خطط الربع ساعة خلص وقتها (قبل خبر PCE)، نحتاج خطط جديدة")
    out.append("⚠️ تحليل تعليمي مو توصية، القرار والمخاطرة عليك")
    print("\n".join(out))


if __name__ == "__main__":
    main()
