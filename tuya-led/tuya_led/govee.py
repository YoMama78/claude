"""Govee über die offizielle LAN-API – rein lokal, JSON über UDP, ohne zusätzliche Pakete.

Voraussetzung: In der Govee-Home-App ist beim Gerät „LAN Control“ eingeschaltet
(nur Modelle, die das anbieten).

Ablauf (laut Govee-Anleitung „WLAN guide“):
  * Suche:   {"msg":{"cmd":"scan",…}} an 239.255.255.250:4001 (Multicast) oder an die IP
  * Antwort: kommt immer an Port 4002 dieses PCs
  * Befehle: an die IP des Geräts, Port 4003 (turn, brightness, colorwc, devStatus)

Port 4002 kann nur ein Programm gleichzeitig belegen. Damit die App und das
OpenDeck-Plugin nebeneinander laufen, belegt jedes ihn nur für die Dauer einer
Abfrage (Bruchteile einer Sekunde) und versucht es kurz erneut, wenn er gerade
belegt ist. Schaltbefehle brauchen Port 4002 nicht.
"""

from __future__ import annotations

import colorsys
import errno
import json
import random
import socket
import threading
import time

from .backend import Light, log

MULTICAST = "239.255.255.250"
SCAN_PORT, REPLY_PORT, CMD_PORT = 4001, 4002, 4003
KELVIN = (2000, 9000)            # Bereich laut Govee-Anleitung
STALE_AFTER = 600                # so lange gilt ein Gerät ohne Antwort noch als erreichbar
SCAN_MSG = {"msg": {"cmd": "scan", "data": {"account_topic": "reserve"}}}

_port_lock = threading.Lock()    # ein Zugriff auf Port 4002 je Programm


class PortBusy(RuntimeError):
    pass


def _bind_reply_port(wait: float = 3.0) -> socket.socket:
    """Port 4002 belegen; ist er gerade (z. B. vom OpenDeck-Plugin) belegt, kurz warten."""
    deadline = time.monotonic() + wait
    while True:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        try:
            sock.bind(("", REPLY_PORT))
            return sock
        except OSError as exc:
            sock.close()
            if exc.errno != errno.EADDRINUSE or time.monotonic() > deadline:
                raise PortBusy("UDP-Port 4002 ist belegt. Läuft ein anderes Programm mit Govee-"
                               "Steuerung (z. B. Home Assistant oder govee2mqtt)?") from exc
            time.sleep(random.uniform(0.05, 0.25))


def _send(ip: str, msg: dict, port: int = CMD_PORT):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as s:
        if ip == MULTICAST:
            s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.sendto(json.dumps(msg).encode(), (ip, port))


def request(ip: str, msg: dict, port: int, want_cmd: str, timeout: float = 1.5,
            collect: bool = False) -> list[tuple[str, dict]]:
    """Nachricht senden und Antworten an Port 4002 einsammeln: [(ip, data), …]."""
    with _port_lock:
        sock = _bind_reply_port()
        try:
            sock.settimeout(0.2)
            _send(ip, msg, port)
            out, end = [], time.monotonic() + timeout
            while time.monotonic() < end:
                try:
                    data, addr = sock.recvfrom(4096)
                except socket.timeout:
                    continue
                try:
                    reply = json.loads(data.decode())["msg"]
                except (ValueError, KeyError):
                    continue
                if reply.get("cmd") != want_cmd:
                    continue
                if not collect and ip not in (MULTICAST, addr[0]):
                    continue
                out.append((addr[0], reply.get("data") or {}))
                if not collect:
                    break
            return out
        finally:
            sock.close()


def _device_entry(src_ip: str, data: dict) -> dict:
    gid = str(data.get("device") or src_ip)
    sku = str(data.get("sku") or "Govee")
    tail = gid.replace(":", "")[-4:].upper()
    return {"id": "govee-" + gid.replace(":", "").lower(), "name": f"Govee {sku} {tail}",
            "vendor": "govee", "ip": data.get("ip") or src_ip, "key": "", "category": "dj",
            "model": sku, "mac": gid.lower()}


def scan(ip: str = "", timeout: float = 3.0) -> list[dict]:
    """Govee-Geräte suchen – per Multicast oder gezielt an eine IP-Adresse."""
    found = request(ip or MULTICAST, SCAN_MSG, SCAN_PORT, "scan", timeout=timeout, collect=True)
    seen, out = set(), []
    for src, data in found:
        entry = _device_entry(src, data)
        if entry["id"] not in seen:
            seen.add(entry["id"])
            out.append(entry)
    return out


# --------------------------------------------------------------------------- #
# „Konto“: kein Login – sammelt nur die gefundenen Geräte
# --------------------------------------------------------------------------- #
class GoveeAccount:
    vendor = "govee"

    def __init__(self, acc: dict):
        self.id = acc.get("id", "")
        self.hosts = list(acc.get("hosts") or [])   # von Hand eingetragene IP-Adressen

    def discover(self) -> list[dict]:
        from . import config
        found, err = [], None
        try:
            try:
                found = scan()
            except PortBusy:
                raise
            except OSError as exc:                  # z. B. keine Route für Multicast (VPN)
                log.info("Govee-Multicast-Suche: %s", exc)
                err = RuntimeError(f"Govee-Suche im Netz nicht möglich: {exc}")
            for host in self.hosts:                 # Netze ohne Multicast (VLAN, VPN …)
                if not any(d["ip"] == host for d in found):
                    found += scan(host, timeout=1.5)
        except PortBusy as exc:
            err = exc
        # Bekannte Geräte behalten, die gerade nicht antworten (z. B. am Schalter aus)
        seen = {d["id"] for d in found}
        for dev_id, info in config.load_devices().items():
            if info.get("account") == self.id and dev_id not in seen:
                found.append(dict(info, id=dev_id))
        if err and not found:
            raise err
        if not found:
            raise RuntimeError("Keine Govee-Geräte gefunden. Ist in der Govee-Home-App beim Gerät "
                               "„LAN Control“ eingeschaltet und der PC im selben Netz?")
        return found


# --------------------------------------------------------------------------- #
# Lampe / Strip
# --------------------------------------------------------------------------- #
class GoveeLight(Light):
    vendor = "govee"

    def __post_init__(self):
        self._last_seen = 0.0
        super().__post_init__()

    @property
    def can_local(self) -> bool:
        return bool(self.ip)

    def refresh(self):
        with self._io_lock:
            if not self.ip:
                self.state.online = False
                return self.state
            try:
                replies = request(self.ip, {"msg": {"cmd": "devStatus", "data": {}}}, CMD_PORT,
                                  "devStatus", timeout=1.5)
            except PortBusy as exc:
                log.info("%s: %s", self.name, exc)
                replies = []
            if replies:
                self._parse(replies[0][1])
                self._last_seen = time.monotonic()
                self.state.online, self.state.transport = True, "lokal"
            elif time.monotonic() - self._last_seen > STALE_AFTER:
                self.state.online, self.state.transport = False, ""
            # sonst: letzte bekannte Werte behalten (Antwort ging z. B. ans OpenDeck-Plugin)
            return self.state

    def _parse(self, d: dict):
        st = self.state
        st.has_white = st.has_temp = st.has_colour = True
        st.on = bool(d.get("onOff"))
        if "brightness" in d:
            st.brightness = max(1, min(100, int(d["brightness"])))
        kelvin = int(d.get("colorTemInKelvin") or 0)
        col = d.get("color") or {}
        if kelvin:
            lo, hi = KELVIN
            st.temp = max(0, min(100, round((kelvin - lo) * 100 / (hi - lo))))
            st.mode = "white"
        elif col:
            h, s, _v = colorsys.rgb_to_hsv(col.get("r", 0) / 255, col.get("g", 0) / 255,
                                           col.get("b", 0) / 255)
            st.hue, st.sat, st.val = round(h * 360), round(s * 100), st.brightness
            st.mode = "colour"

    def _send(self, cmd: dict):
        with self._io_lock:
            if not self.ip:
                raise RuntimeError(f"{self.name}: IP-Adresse unbekannt")
            try:
                if "on" in cmd and not cmd["on"]:
                    _send(self.ip, {"msg": {"cmd": "turn", "data": {"value": 0}}})
                    return
                if cmd.get("on"):
                    _send(self.ip, {"msg": {"cmd": "turn", "data": {"value": 1}}})
                bri = None
                if "colour" in cmd:
                    h, s, v = cmd["colour"]
                    r, g, b = (round(x * 255) for x in colorsys.hsv_to_rgb(h / 360, s / 100, 1))
                    _send(self.ip, {"msg": {"cmd": "colorwc", "data": {
                        "color": {"r": r, "g": g, "b": b}, "colorTemInKelvin": 0}}})
                    bri = v
                elif "temp" in cmd or cmd.get("mode") == "white" and self.state.mode != "white":
                    lo, hi = KELVIN
                    kelvin = int(lo + (hi - lo) * cmd.get("temp", self.state.temp) / 100)
                    _send(self.ip, {"msg": {"cmd": "colorwc", "data": {
                        "color": {"r": 255, "g": 255, "b": 255}, "colorTemInKelvin": kelvin}}})
                if "brightness" in cmd:
                    bri = cmd["brightness"]
                if bri is not None:
                    _send(self.ip, {"msg": {"cmd": "brightness",
                                            "data": {"value": max(1, min(100, int(bri)))}}})
            except OSError as exc:
                raise RuntimeError(f"{self.name}: {exc}") from exc
            self.state.online, self.state.transport = True, "lokal"
            self._last_seen = time.monotonic()
