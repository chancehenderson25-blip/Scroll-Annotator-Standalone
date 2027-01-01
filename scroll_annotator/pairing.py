"""Local-network QR phone pairing with explicit desktop authorization.

The main server stays bound to 127.0.0.1 by default. When the desktop user clicks
"Pair Device", this module starts an on-demand LAN listener on the PC's local IPv4
address, generates a single-use short-lived QR code + 6-character confirmation code,
and requires explicit "Allow" confirmation on the desktop before issuing an HttpOnly
session cookie (`sa_pair`) to the phone.
"""

import secrets
import socket
import threading
import time
from http.server import ThreadingHTTPServer

from . import qr

COOKIE = "sa_pair"
TOKEN_TTL = 300.0  # 5 minutes to scan a QR code
REQ_TTL = 300.0    # 5 minutes to approve a pending phone request
ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def local_ipv4():
    """Detect this computer's active LAN IPv4 address without sending network traffic."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        if ip and not ip.startswith("127."):
            return ip
    except OSError:
        pass
    finally:
        s.close()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return "127.0.0.1"


def _human_code():
    c = "".join(secrets.choice(ALPHABET) for _ in range(6))
    return f"{c[:3]}-{c[3:]}"


def _device_label(ua):
    u = (ua or "").lower()
    os_name = "Android" if "android" in u else "iPhone" if "iphone" in u else "iPad" if "ipad" in u else "Phone"
    br = "Chrome" if "chrome" in u and "edg" not in u else "Safari" if "safari" in u and "chrome" not in u else "Firefox" if "firefox" in u else "Browser"
    return f"{os_name} · {br}"


class Pairing:
    """Manages on-demand LAN listener, QR pairing tokens, pending approvals, and paired device cookies."""

    def __init__(self, app):
        self.app = app
        self.lock = threading.Lock()
        self.lan_server = None
        self.lan_thread = None
        self.lan_ip = None
        self.lan_port = None
        self.qr_token = None
        self.qr_code = None
        self.qr_exp = 0.0
        self.pending = {}   # req_id -> {code, device, ip, created, status: 'wait'|'ok'|'no', cookie_token}
        self.devices = {}   # cookie_token -> {id, device, ip, paired_at}

    def _prune(self):
        now = time.time()
        if self.qr_token and now > self.qr_exp:
            self.qr_token = self.qr_code = None
            self.qr_exp = 0.0
        for rid in [k for k, v in self.pending.items() if now - v["created"] > REQ_TTL]:
            self.pending.pop(rid, None)

    def _ensure_lan(self):
        if self.lan_server is not None:
            return self.lan_ip, self.lan_port
        ip = local_ipv4()
        base_port = int(self.app.settings["port"]) + 1
        srv = None
        for p in (p for p in (base_port, base_port + 1, 0) if p <= 65535):
            try:
                srv = ThreadingHTTPServer((ip, p), self.app.RequestHandlerClass)
                break
            except OSError:
                continue
        if srv is None:
            raise OSError(f"Could not bind LAN pairing listener on {ip}")
        srv.daemon_threads = True
        srv.settings = self.app.settings
        srv.books = self.app.books
        srv.found = self.app.found
        srv.pairing = self
        srv.is_lan_pairing = True
        srv.names = set(self.app.names) | {ip.lower()}
        self.app.names.add(ip.lower())
        self.lan_server = srv
        self.lan_ip = ip
        self.lan_port = srv.server_address[1]
        self.lan_thread = threading.Thread(target=srv.serve_forever, daemon=True)
        self.lan_thread.start()
        return self.lan_ip, self.lan_port

    def start(self, scan_id=""):
        """Start LAN pairing (if not running) and mint a fresh single-use QR code."""
        with self.lock:
            self._prune()
            ip, port = self._ensure_lan()
            self.qr_token = secrets.token_urlsafe(12)
            self.qr_code = _human_code()
            self.qr_exp = time.time() + TOKEN_TTL
            self.qr_scan = scan_id or ""
            return self.status_locked()

    def status(self):
        with self.lock:
            self._prune()
            return self.status_locked()

    def status_locked(self):
        now = time.time()
        url = None
        svg_code = None
        if self.lan_server and self.qr_token and now < self.qr_exp:
            url = f"http://{self.lan_ip}:{self.lan_port}/pair?t={self.qr_token}"
            svg_code = qr.svg(url, border=4, size_px=220)
        return {
            "active": self.lan_server is not None,
            "lan_ip": self.lan_ip,
            "lan_port": self.lan_port,
            "url": url,
            "code": self.qr_code if url else None,
            "qr_svg": svg_code,
            "expires_in": max(0, int(self.qr_exp - now)) if url else 0,
            "pending": [
                {"id": rid, "code": v["code"], "device": v["device"], "ip": v["ip"]}
                for rid, v in self.pending.items()
                if v["status"] == "wait"
            ],
            "devices": [
                {"id": v["id"], "device": v["device"], "ip": v["ip"], "paired_at": v["paired_at"]}
                for v in self.devices.values()
            ],
        }

    def request_from_phone(self, token, ua, ip):
        """Called when the phone opens the scanned QR URL. Returns (req_id, code) or (None, reason)."""
        with self.lock:
            self._prune()
            if not self.qr_token or not secrets.compare_digest(token or "", self.qr_token):
                return None, "This QR code has expired or was already used. Tap Pair Device on your PC for a new one."
            rid = secrets.token_urlsafe(12)
            code = self.qr_code
            self.pending[rid] = {
                "code": code,
                "device": _device_label(ua),
                "ip": ip,
                "created": time.time(),
                "status": "wait",
                "cookie_token": None,
                "scan": getattr(self, "qr_scan", ""),
            }
            return rid, code

    def approve(self, rid, allow=True):
        """Called by desktop user clicking Allow or Deny."""
        with self.lock:
            self._prune()
            req = self.pending.get(rid)
            if not req or req["status"] != "wait":
                return False
            if allow:
                tok = secrets.token_urlsafe(32)
                req["status"] = "ok"
                req["cookie_token"] = tok
                self.devices[tok] = {
                    "id": secrets.token_hex(4),
                    "device": req["device"],
                    "ip": req["ip"],
                    "paired_at": time.strftime("%H:%M"),
                }
                # Single-use QR token consumed once approved
                self.qr_token = self.qr_code = None
                self.qr_exp = 0.0
            else:
                req["status"] = "no"
            return True

    def poll_phone(self, rid):
        with self.lock:
            self._prune()
            req = self.pending.get(rid)
            if not req:
                return "expired"
            return req["status"]

    def claim_phone(self, rid):
        """Issue the approved session cookie token once, then delete the pending record."""
        with self.lock:
            req = self.pending.get(rid)
            if not req or req["status"] != "ok" or not req["cookie_token"]:
                return None, ""
            tok = req["cookie_token"]
            scan = req.get("scan") or ""
            self.pending.pop(rid, None)
            return tok, scan

    def check_cookie(self, cookie_header):
        """Return True if the request carries a valid paired-device cookie."""
        if not cookie_header:
            return False
        for part in cookie_header.split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE and v:
                with self.lock:
                    return v in self.devices
        return False

    def stop(self):
        """Revoke all paired devices and shut down the LAN listener."""
        with self.lock:
            self.devices.clear()
            self.pending.clear()
            self.qr_token = self.qr_code = None
            self.qr_exp = 0.0
            srv = self.lan_server
            self.lan_server = None
            self.lan_thread = None
            self.lan_ip = None
            self.lan_port = None
        if srv is not None:
            try:
                srv.shutdown()
                srv.server_close()
            except OSError:
                pass
