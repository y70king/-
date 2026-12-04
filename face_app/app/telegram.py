"""إرسال تنبيهات تلكرام (صورة + نص) بخيط خلفي حتى ما توقف المعالجة."""
from __future__ import annotations

import json
import queue
import threading
import time
import urllib.parse
import urllib.request
import uuid

import cv2
import numpy as np

API = "https://api.telegram.org/bot{token}/{method}"


def _post(token: str, method: str, fields: dict, photo: bytes | None = None, timeout: float = 30) -> dict:
    url = API.format(token=token.strip(), method=method)
    if photo is None:
        data = urllib.parse.urlencode(fields).encode()
        req = urllib.request.Request(url, data=data)
    else:
        boundary = uuid.uuid4().hex
        parts = []
        for k, v in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="face.jpg"\r\n'
                     f'Content-Type: image/jpeg\r\n\r\n'.encode() + photo + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(url, data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode())
        except Exception:
            return {"ok": False, "description": str(e)}


def send_message(token: str, chat_id: str, text: str) -> tuple[bool, str]:
    try:
        r = _post(token, "sendMessage", {"chat_id": chat_id, "text": text})
    except Exception as e:
        return False, str(e)
    return bool(r.get("ok")), r.get("description", "")


def send_photo(token: str, chat_id: str, img: np.ndarray, caption: str) -> tuple[bool, str]:
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        return send_message(token, chat_id, caption)
    try:
        r = _post(token, "sendPhoto", {"chat_id": chat_id, "caption": caption}, buf.tobytes(), timeout=60)
    except Exception as e:
        return False, str(e)
    return bool(r.get("ok")), r.get("description", "")


def find_chat_ids(token: str) -> tuple[list[tuple[str, str]], str]:
    """يرجع المحادثات اللي راسلت البوت مؤخراً: [(chat_id, الاسم)]."""
    try:
        r = _post(token, "getUpdates", {})
    except Exception as e:
        return [], str(e)
    if not r.get("ok"):
        return [], r.get("description", "خطأ")
    seen: dict[str, str] = {}
    for u in r.get("result", []):
        msg = u.get("message") or u.get("channel_post") or u.get("my_chat_member") or {}
        chat = msg.get("chat") or {}
        if "id" in chat:
            name = chat.get("title") or " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")]))
            seen[str(chat["id"])] = name or chat.get("username", "")
    return list(seen.items()), ""


class TelegramNotifier(threading.Thread):
    def __init__(self, token: str, chat_ids: list[str], on_result=None):
        super().__init__(daemon=True, name="telegram")
        self.token = token
        self.chat_ids = [c for c in chat_ids if c]
        self.on_result = on_result
        self.q: queue.Queue = queue.Queue(maxsize=50)

    def notify(self, img: np.ndarray, caption: str) -> None:
        try:
            self.q.put_nowait((img, caption))
        except queue.Full:
            pass

    def stop(self) -> None:
        self.q.put(None)

    def run(self) -> None:
        while True:
            item = self.q.get()
            if item is None:
                return
            img, caption = item
            for cid in self.chat_ids:
                for _attempt in range(3):
                    ok, err = send_photo(self.token, cid, img, caption)
                    if ok:
                        break
                    time.sleep(3)
                if self.on_result:
                    self.on_result(ok, err)
