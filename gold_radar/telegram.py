"""يرسل نص للتليگرام. النص من stdin: كامل، أو سطور TG بس ويه --push (الرسالة المختصرة من radar.py، يرسلها watch.sh).
طريقتين: TELEGRAM_TOKEN بمتغيرات البيئة (بوت المستخدم)، أو سطر user=@الاسم بملف .telegram (خدمة CallMeBot، بدون رمز).
بدون وحدة منهن ما يسوي شي. الاسم والرمز ورقم المحادثة ما ينكتبن بالمستودع ولا بالناتج."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CONF = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".telegram")
API, CMB = os.environ.get("TELEGRAM_API", "https://api.telegram.org"), os.environ.get("CALLMEBOT_API", "https://api.callmebot.com/text.php")
token = os.environ.get("TELEGRAM_TOKEN", "").strip()
LIMIT = 4000 if token else 1200  # CallMeBot يقص الرسالة الأطول


def conf():
    try:
        return dict(v.strip().split("=", 1) for v in open(CONF) if "=" in v)
    except FileNotFoundError:
        return {}


def call(url, data=None):
    with urllib.request.urlopen(url, urllib.parse.urlencode(data).encode() if data else None, timeout=40) as r:
        return r.read().decode(errors="replace")


def bot(name, **data):
    return json.loads(call(f"{API}/bot{token}/{name}", data))["result"]


def send(text, quiet):
    c = conf()
    if not token:
        out = call(f"{CMB}?" + urllib.parse.urlencode({"user": c["user"], "text": text[:LIMIT]}))
        if "Permission denied" in out:
            return "البوت ما عنده إذن، لازم المستخدم يضغط Start"
        return "الخدمة رجعت خطأ" if "Error" in out else ""
    if "chat" not in c:  # أول محادثة خاصة ضغطت Start
        chats = [str(u["message"]["chat"]["id"]) for u in bot("getUpdates", timeout=0) if u.get("message", {}).get("chat", {}).get("type") == "private"]
        if not chats:
            return "لازم المستخدم يضغط Start بالبوت"
        c["chat"] = chats[0]
        with open(CONF, "a") as f:
            f.write(f"chat={chats[0]}\n")
    bot("sendMessage", chat_id=c["chat"], text=text, disable_notification=json.dumps(quiet))
    return ""


push = "--push" in sys.argv
text = sys.stdin.read()
if push:
    text = "\n".join(v[3:].strip() for v in text.splitlines() if v.startswith("TG|"))
text = text.strip()
if not token:  # سيرفر CallMeBot يرفض النص اللي بيه علامة الدولار ويه أقواس (403)، فنكتبها كلمة
    text = text.replace("$", " دولار")
parts = [""]
for line in text.split("\n"):  # الرسالة الطويلة تنقسم على حدود السطور
    if parts[-1] and len(parts[-1]) + len(line) + 1 > LIMIT:
        parts.append("")
    parts[-1] += ("\n" if parts[-1] else "") + line
if text and (token or conf().get("user")):
    for i, part in enumerate(parts):
        time.sleep(5 * bool(i))
        for wait in (0, 4, 8, 15, 25):  # CallMeBot يرفض مرات بـ503 "طلبات هواية"، فنعيد بفاصل أطول
            time.sleep(wait)
            try:
                why = send(part, not push or text.startswith("⚪"))
            except urllib.error.HTTPError as e:
                why = f"HTTP {e.code}"
                if e.code not in (429, 500, 502, 503, 504):
                    break
            except TimeoutError:  # ممكن وصلت، فلا نعيد حتى ما تتكرر
                why = "ما رد بالوقت، ممكن وصلت"
                break
            except (OSError, ValueError, KeyError) as e:
                why = type(e).__name__
            if not why:
                break
        if why:
            break
    print(f"TELEGRAM_FAILED|{why}" if why else "TELEGRAM_SENT")
