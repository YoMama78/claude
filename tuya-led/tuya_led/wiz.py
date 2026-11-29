"""Philips WiZ über pywizlight – rein lokal im Heimnetz (UDP, Port 38899).

WiZ-Lampen brauchen kein Konto. Die App findet sie per Broadcast. Neuere Firmware
nimmt Schaltbefehle nur noch signiert an; den Schlüssel („udp_signing_key“, einer
pro Zuhause) liefert der Export für lokale Integration in der WiZ-App. Lesen geht
auch ohne Schlüssel.

pywizlight arbeitet mit asyncio – die Aufrufe laufen wie bei Tapo in einer eigenen
Event-Loop in einem Hintergrund-Thread.
"""

from __future__ import annotations

import colorsys
import re

from .backend import GenericDevice, Light, log
from .tapo import _Loop

DEFAULT_KELVIN = (2200, 6500)


def _pywiz():
    try:
        import pywizlight
    except ImportError as exc:
        raise RuntimeError("Das Python-Paket „pywizlight“ fehlt. Installieren mit: "
                           "sudo dnf install python3-pywizlight  oder  "
                           "pip install --user pywizlight") from exc
    return pywizlight


def clean_signing_key(text: str) -> str:
    """Schlüssel prüfen: 32 Hex-Zeichen. Auch ein eingefügter Ausschnitt aus der
    Exportdatei („udp_signing_key": "…") wird erkannt."""
    m = re.search(r"udp_signing_key\W*([0-9a-fA-F]{32})", text or "")
    key = m.group(1).lower() if m else re.sub(r"[\s\"']", "", text or "").lower()
    if key and not re.fullmatch(r"[0-9a-f]{32}", key):
        raise ValueError("Der Signierschlüssel muss aus 32 Zeichen 0–9 und a–f bestehen.")
    return key


def _norm_mac(value) -> str:
    mac = re.sub(r"[^0-9a-f]", "", str(value).lower())
    return mac if len(mac) == 12 else ""


def parse_export(data) -> tuple[str, dict]:
    """Signierschlüssel und Gerätenamen {mac: name} aus dem Export der WiZ-App.

    Der Aufbau der Datei ist nicht dokumentiert – gesucht wird deshalb überall nach
    „udp_signing_key“ und nach Einträgen, die eine MAC-Adresse und einen Namen haben.
    """
    key, names = "", {}

    def walk(node):
        nonlocal key
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "udp_signing_key" and isinstance(v, str) and not key:
                    key = clean_signing_key(v)
            mac = next((_norm_mac(v) for k, v in node.items()
                        if "mac" in str(k).lower() and _norm_mac(v)), "")
            name = node.get("name") or node.get("deviceName") or node.get("roomName")
            if mac and isinstance(name, str) and name.strip():
                names[mac] = name.strip()
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(data)
    return key, names


def _kind_name(bulb_type) -> str:
    cls = getattr(getattr(bulb_type, "bulb_type", None), "name", "")
    f = getattr(bulb_type, "features", None)
    if cls == "SOCKET":
        return "Steckdose"
    if cls in ("FANDIM", "FANTW"):
        return "Ventilator"
    if f is not None and getattr(f, "color", False):
        return "Farblampe"
    if f is not None and getattr(f, "color_tmp", False):
        return "Weißlicht"
    return "Lampe"


def _category(bulb_type) -> str:
    cls = getattr(getattr(bulb_type, "bulb_type", None), "name", "")
    return "cz" if cls == "SOCKET" else "dj"


async def _pilot(bulb):
    """Zustand lesen. pywizlight ≥ 0.6.7 liefert eine Liste (Lampen mit zwei Köpfen),
    ältere Versionen ein einzelnes Objekt – genommen wird der erste Kopf."""
    p = await bulb.updateState()
    if isinstance(p, (list, tuple)):
        p = next((x for x in p if x is not None), None)
    if p is None:
        raise RuntimeError("Gerät hat keinen Zustand geliefert")
    return p


def _error_text(exc) -> str:
    text = str(exc)
    if "-32602" in text or "-32605" in text:
        return ("Die Lampe verlangt signierte Befehle (neuere WiZ-Firmware). Bitte den "
                "Signierschlüssel unter Menü → Konten → WiZ eintragen.")
    return text or type(exc).__name__


# --------------------------------------------------------------------------- #
# „Konto“ – WiZ hat keins; hier liegen Signierschlüssel und Verbindungen
# --------------------------------------------------------------------------- #
class WizAccount:
    vendor = "wiz"

    def __init__(self, acc: dict):
        _pywiz()
        self.signing_key = acc.get("signing_key") or None
        self.broadcast = acc.get("broadcast") or "255.255.255.255"
        self.names = dict(acc.get("names") or {})   # mac -> Name aus dem WiZ-Export
        self._bulbs: dict = {}     # ip -> wizlight
        self._types: dict = {}     # ip -> BulbType

    async def _bulb(self, ip: str, mac: str | None = None):
        bulb = self._bulbs.get(ip)
        if bulb is None:
            from pywizlight import wizlight
            try:
                bulb = wizlight(ip, mac=mac, signing_key=self.signing_key)
            except TypeError:   # pywizlight < 0.6.7 kennt keine Signatur
                if self.signing_key:
                    log.warning("pywizlight ist zu alt für signierte Befehle – bitte aktualisieren")
                bulb = wizlight(ip, mac=mac)
            self._bulbs[ip] = bulb
        return bulb

    async def bulb_type(self, ip: str):
        bt = self._types.get(ip)
        if bt is None:
            bt = await (await self._bulb(ip)).get_bulbtype()
            self._types[ip] = bt
        return bt

    # ---- Suche ----
    def discover(self, timeout: int = 4) -> list[dict]:
        return _Loop.run(self._discover(timeout), timeout=timeout + 60)

    async def _discover(self, timeout):
        import errno
        from pywizlight import discovery
        try:
            found = await discovery.find_wizlights(wait_time=timeout,
                                                   broadcast_address=self.broadcast)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            raise RuntimeError("Die WiZ-Suche braucht UDP-Port 38899, der ist belegt. Läuft auf "
                               "diesem PC ein anderes Programm mit WiZ-Suche (z. B. Home "
                               "Assistant)? Bekannte Geräte funktionieren trotzdem.") from exc
        out = []
        for item in found or []:
            ip, mac = item.ip_address, (item.mac_address or "").lower()
            try:
                await self._bulb(ip, mac)
                bt = await self.bulb_type(ip)
            except Exception as exc:  # noqa: BLE001
                log.warning("WiZ %s: %s", ip, exc)
                continue
            kind = _kind_name(bt)
            out.append({
                "id": f"wiz-{mac or ip}",
                # Namen kennt die Lampe selbst nicht – sie kommen aus dem WiZ-Export
                # oder werden in der App vergeben
                "name": self.names.get(mac) or f"WiZ {kind} {mac[-4:].upper() if mac else ip}",
                "vendor": "wiz",
                "ip": ip,
                "key": "",
                "mac": mac,
                "category": _category(bt),
                "model": getattr(bt, "name", "") or kind,
            })
        # Bekannte Geräte behalten, die gerade nicht antworten – WiZ-Lampen hängen oft am
        # Lichtschalter und sind dann stromlos. Sonst verschwänden sie samt Favorit.
        from . import config
        seen = {d["id"] for d in out}
        for dev_id, info in config.load_devices().items():
            if info.get("vendor") == "wiz" and info.get("account") == getattr(self, "id", None) \
                    and dev_id not in seen:
                out.append(dict(info, id=dev_id))
        if not out:
            raise RuntimeError("Keine WiZ-Geräte im Heimnetz gefunden. Sind sie in der WiZ-App "
                               "eingerichtet und ist der PC im selben Netz (kein Gast-WLAN, kein VPN)?")
        return out

    def run(self, func, ip: str, timeout: int = 10):
        """func(bulb, bulb_type) (Koroutine) in der Hintergrund-Loop ausführen."""
        async def _go():
            bulb = await self._bulb(ip)
            return await func(bulb, await self.bulb_type(ip))
        try:
            return _Loop.run(_go(), timeout)
        except Exception:
            self._bulbs.pop(ip, None)   # beim nächsten Mal frisch verbinden
            raise

    def close(self, timeout: int = 5) -> None:
        async def _close_all():
            for bulb in list(self._bulbs.values()):
                try:
                    await bulb.async_close()
                except Exception:  # noqa: BLE001
                    pass
            self._bulbs.clear()
        try:
            _Loop.run(_close_all(), timeout)
        except Exception:  # noqa: BLE001
            pass


# --------------------------------------------------------------------------- #
# Lampen
# --------------------------------------------------------------------------- #
class WizLight(Light):
    vendor = "wiz"

    @property
    def can_local(self) -> bool:
        return bool(self.ip)

    def _acc(self) -> WizAccount:
        if not self.account:
            raise RuntimeError("WiZ ist nicht eingerichtet (Menü → Konten → WiZ)")
        if not self.ip:
            raise RuntimeError("IP-Adresse unbekannt")
        return self.account

    def refresh(self):
        with self._io_lock:
            try:
                self._acc().run(self._read, self.ip)
                self.state.online, self.state.transport = True, "lokal"
            except Exception as exc:  # noqa: BLE001
                log.info("%s nicht erreichbar: %s", self.name, exc)
                self.state.online, self.state.transport = False, ""
            return self.state

    @staticmethod
    def _kelvin(bt) -> tuple[int, int]:
        kr = getattr(bt, "kelvin_range", None)
        if kr and getattr(kr, "max", 0) > getattr(kr, "min", 0):
            return int(kr.min), int(kr.max)
        return DEFAULT_KELVIN

    async def _read(self, bulb, bt):
        p = await _pilot(bulb)
        st, f = self.state, bt.features
        st.has_white = bool(f.brightness)
        st.has_temp = bool(f.color_tmp)
        st.has_colour = bool(f.color)
        st.on = bool(p.get_state())
        res = p.pilotResult or {}
        if "dimming" in res:
            st.brightness = max(1, min(100, int(res["dimming"])))
        kelvin = p.get_colortemp()
        if kelvin and st.has_temp:
            lo, hi = self._kelvin(bt)
            st.temp = max(0, min(100, round((kelvin - lo) * 100 / (hi - lo))))
        r, g, b = p.get_rgb()
        if r is not None and st.has_colour and not res.get("temp"):
            try:   # RGB + Weißanteil zurückrechnen wie beim Setzen (hucolor)
                from pywizlight.rgbcw import convertHSfromRGBCW
                h, s = convertHSfromRGBCW((r, g, b), int(res.get("w", res.get("c", 0)) or 0))
            except Exception:  # noqa: BLE001
                h, s, _v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
                h, s = h * 360, s * 100
            st.hue, st.sat, st.val = round(h) % 360, max(0, min(100, round(s))), st.brightness
            st.mode = "colour"
        else:
            st.mode = "white"

    def _send(self, cmd: dict):
        with self._io_lock:
            try:
                self._acc().run(lambda bulb, bt: self._write(bulb, bt, cmd), self.ip)
            except Exception as exc:
                raise RuntimeError(f"{self.name}: {_error_text(exc)}") from exc
            self.state.online, self.state.transport = True, "lokal"

    async def _write(self, bulb, bt, cmd: dict):
        from pywizlight import PilotBuilder
        if "on" in cmd and not cmd["on"]:
            await bulb.turn_off()
            return
        args = {}
        if "colour" in cmd and bt.features.color:
            h, s, v = cmd["colour"]
            args["hucolor"] = (float(h), float(s))
            args["brightness"] = round(max(1, v) * 255 / 100)
        else:
            if ("temp" in cmd or cmd.get("mode") == "white") and bt.features.color_tmp:
                lo, hi = self._kelvin(bt)
                pct = cmd.get("temp", self.state.temp)
                args["colortemp"] = int(lo + (hi - lo) * pct / 100)
            if "brightness" in cmd or args:
                pct = cmd.get("brightness", self.state.brightness)
                args["brightness"] = round(max(1, pct) * 255 / 100)
        await bulb.turn_on(PilotBuilder(**args))


# --------------------------------------------------------------------------- #
# Steckdosen
# --------------------------------------------------------------------------- #
SOCKET_SPECS = {"functions": [{"code": "switch_1", "type": "Boolean", "values": {}}], "status": []}
POWER_SPEC = {"code": "cur_power", "type": "Integer", "values": {"unit": "W", "scale": 1}}


class WizSocket(GenericDevice):
    vendor = "wiz"

    def __init__(self, *args, **kwargs):
        self._has_power = False
        super().__init__(*args, **kwargs)
        self.set_meta({}, SOCKET_SPECS)

    @property
    def can_local(self) -> bool:
        return bool(self.ip)

    def label(self, code) -> str:
        return "Steckdose" if code == "switch_1" else super().label(code)

    def _acc(self) -> WizAccount:
        if not self.account:
            raise RuntimeError("WiZ ist nicht eingerichtet (Menü → Konten → WiZ)")
        if not self.ip:
            raise RuntimeError("IP-Adresse unbekannt")
        return self.account

    def refresh(self):
        with self._io_lock:
            try:
                self._acc().run(self._read, self.ip)
                self.state.online, self.state.transport = True, "lokal"
            except Exception as exc:  # noqa: BLE001
                log.info("%s nicht erreichbar: %s", self.name, exc)
                self.state.online, self.state.transport = False, ""
            return self.state

    async def _read(self, bulb, _bt):
        p = await _pilot(bulb)
        self.values["switch_1"] = bool(p.get_state())
        try:
            watts = await bulb.get_power()
        except Exception:  # noqa: BLE001 – nicht jede Steckdose misst
            watts = None
        if watts is not None:
            if not self._has_power:
                self._has_power = True
                self.set_meta({}, {"functions": SOCKET_SPECS["functions"], "status": [POWER_SPEC]})
            self.values["cur_power"] = int(round(float(watts) * 10))

    def _send(self, changes: dict):
        with self._io_lock:
            if "switch_1" not in changes:
                return
            on = bool(changes["switch_1"])

            async def go(bulb, _bt):
                await (bulb.turn_on() if on else bulb.turn_off())
            try:
                self._acc().run(go, self.ip)
            except Exception as exc:
                raise RuntimeError(_error_text(exc)) from exc
            self.state.online, self.state.transport = True, "lokal"
