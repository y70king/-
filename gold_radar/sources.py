"""مصادر البيانات: كل وظيفة ترجع جدول فهرسه وقت إغلاق الشمعة (UTC)، بدون أي نظرة للمستقبل."""
import json
import os
import subprocess
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

UA = {"User-Agent": "Mozilla/5.0"}
# الاسم عندنا: رمز Yahoo
SYMBOLS = {
    "gold": "GC=F", "silver": "SI=F", "platinum": "PL=F", "copper": "HG=F",
    "dxy": "DX-Y.NYB", "eurusd": "EURUSD=X", "usdjpy": "JPY=X",
    "us10y": "^TNX", "us5y": "^FVX", "tip": "TIP", "gld": "GLD", "gdx": "GDX",
    "vix": "^VIX", "gvz": "^GVZ", "spx": "ES=F", "oil": "CL=F", "btc": "BTC-USD",
}
STEP = {"5m": 300, "15m": 900, "1h": 3600, "1d": 86400}


def get(url, tries=3, timeout=30, headers=UA):
    for i in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout).read()
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def yahoo(sym, interval="1h", rng="730d"):
    # ياهو أحياناً يرجع المدد القصيرة بلا أسعار (30/12/2026): نعيد الطلب بمدة 30 يوم
    for i in range(4):
        u = f"https://query{1 + i % 2}.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?interval={interval}&range={rng}"
        r = json.loads(get(u))["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        if "open" in q and r.get("timestamp"):
            break
        if rng == "5d":
            rng = "30d"
        else:
            time.sleep(1.5)
    df = pd.DataFrame({k: q[k] for k in ("open", "high", "low", "close", "volume")}, dtype=float)
    t = pd.Series(r["timestamp"])
    last_trade = r["meta"].get("regularMarketTime", 0)
    # آخر صف أحياناً لحظة التداول مو بداية شمعة: نرجعه لبداية شمعته
    if interval != "1d":
        off = int(t.iloc[0]) % STEP[interval] if sym.startswith("^") or sym in ("TIP", "GLD", "GDX") else 0
        t = (t - off) // STEP[interval] * STEP[interval] + off
    df.index = pd.to_datetime(t + STEP[interval], unit="s", utc=True)
    df = df.dropna(subset=["close"])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    df.attrs["last_trade"] = last_trade
    return df


def fetch_all(interval="1h", rng="730d", names=None):
    names = names or list(SYMBOLS)

    def one(n):
        try:
            return n, yahoo(SYMBOLS[n], interval, rng)
        except Exception as e:
            return n, e
    with ThreadPoolExecutor(6) as ex:
        return dict(ex.map(one, names))


def dukascopy(step, limit=400, side="B"):
    """المصدر الاحتياطي: شموع الذهب الفوري من Dukascopy (نفس مصدر الاختبار). الفهرس وقت إغلاق الشمعة."""
    name = {300: "5MIN", 900: "15MIN", 3600: "1HOUR"}[step]
    u = ("https://freeserv.dukascopy.com/2.0/index.php?path=chart/json3&instrument=XAU/USD&splits=true&stocks=true&time_direction=P&jsonp=cb"
         f"&offer_side={side}&interval={name}&limit={limit}&timestamp={int(time.time() * 1000)}")
    raw = get(u, headers=UA | {"Referer": "https://freeserv.dukascopy.com/2.0/?path=chart/index"}).decode()
    q = pd.DataFrame(json.loads(raw[raw.index("(") + 1:raw.rindex(")")]), columns=["t", "open", "high", "low", "close", "volume"])
    q.index = pd.to_datetime(q.t // 1000 + step, unit="s", utc=True)
    q = q[~q.index.duplicated()].sort_index()
    return q.loc[q.index <= pd.Timestamp.now("UTC"), ["open", "high", "low", "close"]]  # المسكّرة بس


def tradingview(step, count=30):
    """آخر الشموع مباشرة من شارت TradingView (OANDA:XAUUSD). يرجع ([[o,h,l,c],...], وقت القراءة)، وآخر شمعة بعدها مفتوحة."""
    js = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../tv_bars.js")
    r = subprocess.run(["node", js, os.devnull], capture_output=True, text=True, timeout=75,
                       env=os.environ | {"TV_INTERVAL": str(step // 60), "TV_COUNT": str(count)})
    d = json.loads((r.stdout.strip().splitlines() or ['{"error": "ما طلع شي"}'])[-1])
    if "error" in d:
        raise OSError(d["error"][:150])
    return d["bars"], d["at"] / 1000


def gold_live():
    """{الفريم: (شموع Dukascopy ويه أوقاتها، قراءة TradingView)}. اللي يفشل يرجع Exception بمكانه."""
    def safe(job):
        try:
            return job[0](job[1])
        except Exception as e:
            return e
    steps = (300, 900, 3600)
    with ThreadPoolExecutor(6) as ex:
        r = list(ex.map(safe, [(f, s) for f in (tradingview, dukascopy) for s in steps]))
    return {s: (r[i + 3], r[i]) for i, s in enumerate(steps)}


def spot():
    """سعر الذهب الفوري المباشر من Swissquote (وسط بين العرض والطلب) ووقته."""
    d = json.loads(get("https://forex-data-feed.swissquote.com/public-quotes/bboquotes/instrument/XAU/USD"))
    best = min(d, key=lambda x: x["spreadProfilePrices"][-1]["ask"] - x["spreadProfilePrices"][-1]["bid"])
    p = best["spreadProfilePrices"][-1]
    return (p["bid"] + p["ask"]) / 2, max(x["ts"] for x in d) / 1000


def calendar():
    """أخبار الأسبوع الأمريكية (Forex Factory)."""
    out = []
    for e in json.loads(get("https://nfs.faireconomy.media/ff_calendar_thisweek.json")):
        if e["country"] in ("USD", "All"):
            out.append({"t": int(pd.Timestamp(e["date"]).timestamp()), "title": e["title"], "impact": e["impact"],
                        "forecast": e.get("forecast", ""), "previous": e.get("previous", "")})
    return out


def cot(limit=170):
    """مراكز المدراء (Managed Money) على عقود الذهب من هيئة CFTC."""
    q = urllib.parse.urlencode({
        "$where": 'cftc_contract_market_code="088691"', "$order": "report_date_as_yyyy_mm_dd DESC", "$limit": limit,
        "$select": "report_date_as_yyyy_mm_dd,m_money_positions_long_all,m_money_positions_short_all,open_interest_all"})
    d = pd.DataFrame(json.loads(get("https://publicreporting.cftc.gov/resource/72hh-3qpy.json?" + q)))
    d.index = pd.to_datetime(d.pop("report_date_as_yyyy_mm_dd"), utc=True)
    d = d.astype(float).sort_index()
    d.columns = ["long", "short", "oi"]
    d["net"] = d["long"] - d["short"]
    d["net_oi"] = d["net"] / d["oi"]
    return d


def news(q="gold price", hours=14, n=12):
    u = "https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": f"{q} when:1d", "hl": "en-US", "gl": "US", "ceid": "US:en"})
    out = []
    for it in ET.fromstring(get(u)).iter("item"):
        ts = pd.Timestamp(it.findtext("pubDate")).timestamp()
        if time.time() - ts < hours * 3600:
            out.append({"t": int(ts), "title": it.findtext("title")})
    return sorted(out, key=lambda x: -x["t"])[:n]
