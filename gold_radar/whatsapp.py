"""يرسل سطور PUSH للواتساب عن طريق CallMeBot (خدمة مجانية خارجية، للاستعمال الشخصي).
يشتغل بس إذا المستخدم حط WHATSAPP_PHONE و WHATSAPP_APIKEY بمتغيرات البيئة. لا تكتبهن بالمستودع ولا بالناتج.
radar.py | python3 whatsapp.py"""
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

URL = os.environ.get("WHATSAPP_URL", "https://api.callmebot.com/whatsapp.php")
phone, key = (os.environ.get(k, "").strip() for k in ("WHATSAPP_PHONE", "WHATSAPP_APIKEY"))
lines = [v.strip()[5:] for v in sys.stdin if v.startswith("PUSH|")]
if phone and key and lines:
    q = urllib.parse.urlencode({"phone": phone, "text": "\n\n".join(lines), "apikey": key})
    why = ""
    for wait in (0, 5):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(f"{URL}?{q}", timeout=30) as r:
                why = "" if r.status == 200 else f"HTTP {r.status}"
        except urllib.error.HTTPError as e:
            why = f"HTTP {e.code}"
        except OSError as e:
            why = type(e).__name__
        if not why:
            break
    print(f"WHATSAPP_FAILED|{why}" if why else "WHATSAPP_SENT")
