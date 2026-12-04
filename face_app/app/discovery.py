"""البحث التلقائي عن جهاز الـ DVR دهوا بالشبكة المحلية، ومعرفة الكامرات الشغالة عليه."""
from __future__ import annotations

import ipaddress
import json
import re
import socket
import struct
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Callable

DAHUA_TCP_PORT = 37777        # منفذ خدمة دهوا الخاص
RTSP_PORT = 554
DHIP_PORT = 37810             # بحث دهوا (DHDiscover)
DHIP_GROUP = "239.255.255.251"


@dataclass
class Device:
    ip: str
    model: str = ""
    is_dahua: bool = False
    rtsp_open: bool = False
    channels: list[int] = field(default_factory=list)
    resolution: str = ""
    auth_failed: bool = False


# ---------------------------------------------------------------- عناوين الحاسبة
def local_ipv4s() -> list[str]:
    ips: set[str] = set()
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))     # ما يرسل شي، بس يحدد الكارت المستخدم
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
            ips.add(ip)
    except OSError:
        pass
    out = []
    for ip in ips:
        a = ipaddress.ip_address(ip)
        if a.is_loopback or a.is_link_local or not a.is_private:
            continue
        out.append(ip)
    return sorted(out)


# ---------------------------------------------------------------- بروتوكول بحث دهوا
def _dhip_packet() -> bytes:
    body = json.dumps({"method": "DHDiscover.search", "params": {"mac": "", "uni": 1}}).encode()
    header = b"\x20\x00\x00\x00DHIP" + b"\x00" * 8 + struct.pack("<IIII", len(body), 0, len(body), 0)
    return header + body


def dahua_broadcast(local_ips: list[str], timeout: float = 2.5) -> dict[str, str]:
    """يرجع {IP: الموديل} للأجهزة اللي ردّت على بحث دهوا."""
    found: dict[str, str] = {}
    pkt = _dhip_packet()
    socks = []
    for lip in local_ips or ["0.0.0.0"]:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
            try:
                s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(lip))
            except OSError:
                pass
            s.bind((lip, 0))
            s.settimeout(0.3)
            for dst in (DHIP_GROUP, "255.255.255.255"):
                try:
                    s.sendto(pkt, (dst, DHIP_PORT))
                except OSError:
                    pass
            socks.append(s)
        except OSError:
            continue
    import time
    end = time.time() + timeout
    while time.time() < end and socks:
        for s in socks:
            try:
                data, addr = s.recvfrom(65535)
            except (socket.timeout, OSError):
                continue
            model = ""
            i = data.find(b"{")
            if i >= 0:
                try:
                    j = json.loads(data[i:].decode("utf-8", "ignore").rstrip("\x00"))
                    info = (j.get("params") or {}).get("deviceInfo") or {}
                    model = str(info.get("DeviceType") or info.get("DeviceClass") or "")
                    ip4 = (info.get("IPv4Address") or {}).get("IPAddress")
                    if ip4:
                        found[ip4] = model
                        continue
                except Exception:
                    pass
            found[addr[0]] = model
    for s in socks:
        s.close()
    return found


# ---------------------------------------------------------------- فحص المنافذ
def _port_open(ip: str, port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def scan_subnets(local_ips: list[str], progress: Callable[[str], None] | None = None) -> list[Device]:
    hosts: list[str] = []
    for lip in local_ips:
        net = ipaddress.ip_network(f"{lip}/24", strict=False)
        hosts += [str(h) for h in net.hosts() if str(h) != lip]
    hosts = sorted(set(hosts))
    if progress:
        progress(f"فحص {len(hosts)} عنوان بالشبكة...")

    def check(ip: str) -> Device | None:
        rtsp = _port_open(ip, RTSP_PORT)
        dahua = _port_open(ip, DAHUA_TCP_PORT)
        if rtsp or dahua:
            return Device(ip=ip, is_dahua=dahua, rtsp_open=rtsp)
        return None

    with ThreadPoolExecutor(max_workers=128) as ex:
        return [d for d in ex.map(check, hosts) if d is not None]


# ---------------------------------------------------------------- RTSP: تأكد من كلمة المرور
def rtsp_auth_ok(ip: str, port: int, user: str, pwd: str) -> bool | None:
    """يرسل DESCRIBE للقناة 1. True = دخل، False = كلمة مرور غلط، None = ما عرفنا."""
    import hashlib
    url = f"rtsp://{ip}:{port}/cam/realmonitor?channel=1&subtype=1"

    def req(extra: str = "", cseq: int = 1) -> str:
        with socket.create_connection((ip, port), timeout=4) as s:
            s.settimeout(4)
            s.sendall((f"DESCRIBE {url} RTSP/1.0\r\nCSeq: {cseq}\r\nAccept: application/sdp\r\n"
                       f"User-Agent: FaceWatch\r\n{extra}\r\n").encode())
            data = b""
            while b"\r\n\r\n" not in data and len(data) < 65536:
                chunk = s.recv(4096)
                if not chunk:
                    break
                data += chunk
            return data.decode("latin-1", "ignore")

    try:
        r = req()
        if " 200 " in r.split("\r\n", 1)[0]:
            return True
        m = re.search(r'WWW-Authenticate:\s*Digest\s+(.*)', r, re.I)
        if m:
            params = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
            realm, nonce = params.get("realm", ""), params.get("nonce", "")
            ha1 = hashlib.md5(f"{user}:{realm}:{pwd}".encode()).hexdigest()
            ha2 = hashlib.md5(f"DESCRIBE:{url}".encode()).hexdigest()
            resp = hashlib.md5(f"{ha1}:{nonce}:{ha2}".encode()).hexdigest()
            auth = (f'Authorization: Digest username="{user}", realm="{realm}", nonce="{nonce}", '
                    f'uri="{url}", response="{resp}"\r\n')
        elif re.search(r'WWW-Authenticate:\s*Basic', r, re.I):
            import base64
            auth = "Authorization: Basic " + base64.b64encode(f"{user}:{pwd}".encode()).decode() + "\r\n"
        else:
            return None
        r2 = req(auth, 2)
        status = r2.split("\r\n", 1)[0]
        if " 200 " in status:
            return True
        if " 401 " in status:
            return False
        return None
    except OSError:
        return None


# ---------------------------------------------------------------- القنوات الشغالة
def probe_channels(ip: str, port: int, user: str, pwd: str, max_channels: int = 16) -> tuple[list[int], str]:
    """يفتح كل قناة (بث فرعي خفيف) ويرجع القنوات اللي تطلع صورة + دقة البث الرئيسي للقناة الأولى."""
    from urllib.parse import quote

    from .camera import cv2  # يضبط خيارات RTSP

    cred = f"{quote(user, safe='')}:{quote(pwd, safe='')}@"
    ok: list[int] = []
    lock = threading.Lock()

    def one(ch: int) -> None:
        url = f"rtsp://{cred}{ip}:{port}/cam/realmonitor?channel={ch}&subtype=1"
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        try:
            if cap.isOpened():
                good, frame = cap.read()
                if good and frame is not None:
                    with lock:
                        ok.append(ch)
        finally:
            cap.release()

    with ThreadPoolExecutor(max_workers=8) as ex:
        list(ex.map(one, range(1, max_channels + 1)))
    ok.sort()
    res = ""
    if ok:
        cap = cv2.VideoCapture(f"rtsp://{cred}{ip}:{port}/cam/realmonitor?channel={ok[0]}&subtype=0", cv2.CAP_FFMPEG)
        good, frame = cap.read() if cap.isOpened() else (False, None)
        if good and frame is not None:
            res = f"{frame.shape[1]}x{frame.shape[0]}"
        cap.release()
    return ok, res


# ---------------------------------------------------------------- كلشي سوية
def discover(user: str = "admin", pwd: str = "", port: int = RTSP_PORT,
             progress: Callable[[str], None] | None = None) -> list[Device]:
    say = progress or (lambda _m: None)
    lips = local_ipv4s()
    if not lips:
        say("الحاسبة مو مربوطة على شبكة.")
        return []
    say("أدور على أجهزة دهوا بالشبكة: " + "، ".join(lips))

    bc: dict[str, str] = {}
    t = threading.Thread(target=lambda: bc.update(dahua_broadcast(lips)), daemon=True)
    t.start()
    devices = {d.ip: d for d in scan_subnets(lips, say)}
    t.join(5)
    for ip, model in bc.items():
        d = devices.setdefault(ip, Device(ip=ip))
        d.is_dahua, d.model = True, model or d.model
        if not d.rtsp_open:
            d.rtsp_open = _port_open(ip, port)

    candidates = [d for d in devices.values() if d.rtsp_open]
    candidates.sort(key=lambda d: (not d.is_dahua, ipaddress.ip_address(d.ip)))
    if not candidates:
        say("ما لكيت أي جهاز تسجيل بالشبكة.")
        return []

    for d in candidates:
        name = f"{d.ip}" + (f" ({d.model})" if d.model else "")
        say(f"أفحص {name} ...")
        auth = rtsp_auth_ok(d.ip, port, user, pwd)
        if auth is False:
            d.auth_failed = True
            say(f"{name}: اسم المستخدم أو كلمة المرور غلط")
            continue
        d.channels, d.resolution = probe_channels(d.ip, port, user, pwd)
        if d.channels:
            say(f"{name}: لكيت {len(d.channels)} كامرة شغالة")
    return sorted(candidates, key=lambda d: len(d.channels), reverse=True)
