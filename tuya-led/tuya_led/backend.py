"""Tuya-Anbindung: Cloud (Konto, Geräteliste, Local Keys) und lokale LAN-Steuerung.

Strategie:
  * Über die Tuya-Cloud (dein verknüpftes Smart-Life/Tuya-Konto) werden die
    Geräte samt "Local Key" geholt.
  * Ein LAN-Scan ermittelt IP-Adresse und Protokollversion jedes Geräts.
  * Gesteuert wird dann bevorzugt lokal (schnell, ohne Cloud). Klappt das nicht,
    fällt die App automatisch auf die Cloud-API zurück.
"""

from __future__ import annotations

import colorsys
import json
import re
import logging
import threading
from dataclasses import dataclass, field

import tinytuya

log = logging.getLogger("tuya-led")

# Tuya-Kategorien für Beleuchtung (Lampen, Strips, Lichterketten, Deckenlampen …)
LIGHT_CATEGORIES = {
    "dj",     # Lampe
    "dd",     # LED-Strip
    "dc",     # Lichterkette
    "fwd",    # Ambiente-Licht
    "xdd",    # Deckenleuchte
    "gyd",    # Bewegungsmelder-Licht
    "tgq",    # Dimmer
    "sxd",    # Spot
    "tyndj",  # Solarleuchte
    "dsd",    # Spot/Downlight
    "mbd",    # Lichtband
    "fsd",    # Ventilator mit Licht
}


# --------------------------------------------------------------------------- #
# Zustand
# --------------------------------------------------------------------------- #
@dataclass
class LightState:
    online: bool = False
    on: bool = False
    mode: str = "white"          # "white", "colour", "scene", "music"
    brightness: int = 100        # 0–100 %
    temp: int = 50               # 0 = warm … 100 = kalt
    hue: int = 0                 # 0–360
    sat: int = 100               # 0–100 %
    val: int = 100               # 0–100 %
    has_white: bool = True
    has_temp: bool = True
    has_colour: bool = True
    transport: str = ""          # "lokal" / "cloud" / ""

    def rgb(self) -> tuple[float, float, float]:
        """Ungefähre Anzeigefarbe für die Vorschau (0–1)."""
        if not self.on or not self.online:
            return (0.35, 0.35, 0.35)
        if self.mode == "colour":
            v = max(self.val, 25) / 100
            return colorsys.hsv_to_rgb(self.hue / 360, self.sat / 100, v)
        warm, cold = (1.0, 0.71, 0.42), (0.80, 0.89, 1.0)
        t = self.temp / 100 if self.has_temp else 0.5
        b = max(self.brightness, 25) / 100
        return tuple((w + (c - w) * t) * b for w, c in zip(warm, cold))


def _scale(pct: float, lo: int, hi: int) -> int:
    return int(round(lo + (hi - lo) * max(0.0, min(100.0, pct)) / 100))


def _unscale(raw, lo: int, hi: int) -> int:
    try:
        return int(round((float(raw) - lo) * 100 / (hi - lo)))
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


# --------------------------------------------------------------------------- #
# Lokale Datenpunkt-Schemata (DPS)
# --------------------------------------------------------------------------- #
class LocalSchema:
    """Übersetzt zwischen Datenpunkten und LightState.

    v2: DP 20–24 (neuere Geräte), v1: DP 1–5 (ältere Geräte).
    """

    def __init__(self, version: str):
        self.version = version
        if version == "v2":
            self.dp = {"on": "20", "mode": "21", "bright": "22", "temp": "23", "colour": "24"}
            self.bright_range, self.temp_range = (10, 1000), (0, 1000)
        else:
            self.dp = {"on": "1", "mode": "2", "bright": "3", "temp": "4", "colour": "5"}
            self.bright_range, self.temp_range = (25, 255), (0, 255)

    @staticmethod
    def detect(dps: dict) -> "LocalSchema | None":
        if "20" in dps:
            return LocalSchema("v2")
        if "1" in dps and ("2" in dps or "3" in dps or "5" in dps):
            return LocalSchema("v1")
        return None

    def parse(self, dps: dict, st: LightState) -> None:
        d = self.dp
        st.on = bool(dps.get(d["on"], st.on))
        st.mode = str(dps.get(d["mode"], st.mode))
        st.has_white = d["bright"] in dps
        st.has_temp = d["temp"] in dps
        st.has_colour = d["colour"] in dps
        if st.has_white:
            st.brightness = _unscale(dps[d["bright"]], *self.bright_range)
        if st.has_temp:
            st.temp = _unscale(dps[d["temp"]], *self.temp_range)
        if st.has_colour:
            self._parse_colour(str(dps[d["colour"]]), st)

    def _parse_colour(self, raw: str, st: LightState) -> None:
        try:
            if self.version == "v2" and len(raw) >= 12:
                h, s, v = int(raw[0:4], 16), int(raw[4:8], 16), int(raw[8:12], 16)
                st.hue, st.sat, st.val = h, round(s / 10), round(v / 10)
            elif len(raw) >= 14:
                h, s, v = int(raw[6:10], 16), int(raw[10:12], 16), int(raw[12:14], 16)
                st.hue, st.sat, st.val = h, round(s * 100 / 255), round(v * 100 / 255)
        except ValueError:
            pass

    def encode(self, cmd: dict) -> dict:
        d, out = self.dp, {}
        if "on" in cmd:
            out[d["on"]] = bool(cmd["on"])
        if "mode" in cmd:
            out[d["mode"]] = cmd["mode"]
        if "brightness" in cmd:
            out[d["bright"]] = _scale(cmd["brightness"], *self.bright_range)
        if "temp" in cmd:
            out[d["temp"]] = _scale(cmd["temp"], *self.temp_range)
        if "colour" in cmd:
            h, s, v = cmd["colour"]
            if self.version == "v2":
                out[d["colour"]] = "%04x%04x%04x" % (int(h), int(s * 10), int(v * 10))
            else:
                r, g, b = (int(c * 255) for c in colorsys.hsv_to_rgb(h / 360, s / 100, v / 100))
                out[d["colour"]] = "%02x%02x%02x%04x%02x%02x" % (
                    r, g, b, int(h), int(s * 255 / 100), int(v * 255 / 100))
        return out


# --------------------------------------------------------------------------- #
# Cloud-Schema (Codes wie switch_led, bright_value_v2 …)
# --------------------------------------------------------------------------- #
class CloudSchema:
    def __init__(self, functions: list[dict]):
        self.ranges: dict[str, dict] = {}
        for f in functions:
            vals = f.get("values") or "{}"
            try:
                self.ranges[f["code"]] = json.loads(vals) if isinstance(vals, str) else vals
            except json.JSONDecodeError:
                self.ranges[f["code"]] = {}
        codes = set(self.ranges)
        pick = lambda *names: next((n for n in names if n in codes), None)  # noqa: E731
        self.on = pick("switch_led", "switch_led_1", "switch")
        self.mode = pick("work_mode")
        self.bright = pick("bright_value_v2", "bright_value", "bright_value_1")
        self.temp = pick("temp_value_v2", "temp_value")
        self.colour = pick("colour_data_v2", "colour_data")

    def _rng(self, code, default):
        r = self.ranges.get(code) or {}
        return int(r.get("min", default[0])), int(r.get("max", default[1]))

    def _colour_max(self) -> tuple[int, int]:
        r = self.ranges.get(self.colour) or {}
        smax = int((r.get("s") or {}).get("max", 1000 if self.colour == "colour_data_v2" else 255))
        vmax = int((r.get("v") or {}).get("max", smax))
        return smax, vmax

    def parse(self, status: list[dict], st: LightState) -> None:
        vals = {s["code"]: s["value"] for s in status if "code" in s}
        if self.on in vals:
            st.on = bool(vals[self.on])
        if self.mode in vals:
            st.mode = str(vals[self.mode])
        st.has_white = self.bright is not None
        st.has_temp = self.temp is not None
        st.has_colour = self.colour is not None
        if self.bright in vals:
            st.brightness = _unscale(vals[self.bright], *self._rng(self.bright, (10, 1000)))
        if self.temp in vals:
            st.temp = _unscale(vals[self.temp], *self._rng(self.temp, (0, 1000)))
        if self.colour in vals:
            c = vals[self.colour]
            try:
                c = json.loads(c) if isinstance(c, str) else c
                smax, vmax = self._colour_max()
                st.hue = int(c.get("h", 0))
                st.sat = round(int(c.get("s", 0)) * 100 / smax)
                st.val = round(int(c.get("v", 0)) * 100 / vmax)
            except (ValueError, AttributeError, TypeError):
                pass

    def encode(self, cmd: dict) -> list[dict]:
        out = []
        if "on" in cmd and self.on:
            out.append({"code": self.on, "value": bool(cmd["on"])})
        if "mode" in cmd and self.mode:
            out.append({"code": self.mode, "value": cmd["mode"]})
        if "brightness" in cmd and self.bright:
            out.append({"code": self.bright,
                        "value": _scale(cmd["brightness"], *self._rng(self.bright, (10, 1000)))})
        if "temp" in cmd and self.temp:
            out.append({"code": self.temp,
                        "value": _scale(cmd["temp"], *self._rng(self.temp, (0, 1000)))})
        if "colour" in cmd and self.colour:
            h, s, v = cmd["colour"]
            smax, vmax = self._colour_max()
            out.append({"code": self.colour, "value": {
                "h": int(h), "s": int(s * smax / 100), "v": int(v * vmax / 100)}})
        return out


# --------------------------------------------------------------------------- #
# Fehlermeldungen der Tuya-Cloud verständlich machen
# --------------------------------------------------------------------------- #
ERROR_HINTS = {
    "1004": "Signatur ungültig – Access Secret prüfen (ohne Leerzeichen kopieren).",
    "1010": "Token ungültig – Access ID/Secret prüfen.",
    "1011": "Token ungültig – Access ID/Secret prüfen.",
    "1106": "Keine Berechtigung – meist falsches Rechenzentrum gewählt oder App-Konto "
            "nicht mit diesem Projekt verknüpft.",
    "1108": "URI/Region ungültig – Rechenzentrum prüfen.",
    "2009": "Access ID ungültig oder Projekt gelöscht.",
    "2017": "App-Konto nicht verknüpft (Devices → Link App Account im Tuya-Portal).",
    "28841002": "Die kostenlose IoT-Core-Testphase ist abgelaufen – im Portal unter "
                "Service API → IoT Core verlängern.",
    "28841101": "IoT Core ist für das Projekt nicht abonniert – unter Service API aktivieren.",
    "28841105": "Das Projekt darf diese API nicht nutzen – unter Service API → "
                "„Go to Authorize“ IoT Core freigeben.",
}


def _find_code_msg(obj, depth=0):
    """Sucht code/msg in verschachtelten tinytuya-Fehlerantworten."""
    if depth > 4:
        return None, None
    if isinstance(obj, str):
        try:
            obj = json.loads(obj)
        except (ValueError, TypeError):
            return None, obj
    if isinstance(obj, dict):
        if "code" in obj:
            return str(obj["code"]), obj.get("msg")
        for key in ("Payload", "payload", "result"):
            if key in obj:
                code, msg = _find_code_msg(obj[key], depth + 1)
                if code or msg:
                    return code, msg
        return None, obj.get("Error")
    return None, str(obj) if obj else None


def explain_error(err) -> str:
    code, msg = _find_code_msg(err)
    hint = ERROR_HINTS.get(code or "")
    base = f"Tuya-Cloud-Fehler {code}: {msg}" if code else f"Tuya-Cloud: {msg or err}"
    return f"{base}\n{hint}" if hint else base


# --------------------------------------------------------------------------- #
# Cloud-Konto
# --------------------------------------------------------------------------- #
class TuyaAccount:
    def __init__(self, access_id: str, access_secret: str, region: str):
        self._lock = threading.Lock()
        self.cloud = tinytuya.Cloud(apiRegion=region, apiKey=access_id, apiSecret=access_secret)
        err = getattr(self.cloud, "error", None)
        if err:
            raise RuntimeError(self._err_text(err))

    @staticmethod
    def _err_text(err) -> str:
        return explain_error(err)

    def list_devices(self) -> list[dict]:
        with self._lock:
            try:
                devices = self.cloud.getdevices(verbose=False, include_map=True)
            except TypeError:  # ältere tinytuya-Version
                devices = self.cloud.getdevices(verbose=False)
        if isinstance(devices, dict):  # Fehlerantwort
            raise RuntimeError(self._err_text(devices))
        if not devices:
            # tinytuya verschluckt manche Fehler und liefert dann einfach eine leere Liste –
            # deshalb die eigentliche Antwort der Cloud direkt abfragen.
            try:
                with self._lock:
                    raw = self.cloud.cloudrequest("/v1.0/iot-01/associated-users/devices",
                                                  query={"size": 50})
                if isinstance(raw, dict) and raw.get("success") is False:
                    raise RuntimeError(self._err_text(raw))
            except (AttributeError, TypeError):
                pass
            raise RuntimeError(
                "Die Tuya-Cloud meldet 0 Geräte. Meist ist das App-Konto nicht mit dem Projekt "
                "verknüpft (Devices → Link App Account) oder es wurde ein anderes Rechenzentrum "
                "gewählt als das, in dem dein App-Konto liegt.")
        out = []
        for d in devices:
            mapping = {str(dp): m.get("code") for dp, m in (d.get("mapping") or {}).items()
                       if isinstance(m, dict) and m.get("code")}
            out.append({"id": d["id"], "name": d.get("name") or d["id"], "key": d.get("key", ""),
                        "category": d.get("category", ""), "mapping": mapping})
        return out

    def specs(self, dev_id: str) -> dict:
        """Befehlssatz: {"functions": [...], "status": [...]} mit code/type/values."""
        with self._lock:
            res = self.cloud.cloudrequest(f"/v1.0/iot-03/devices/{dev_id}/specification")
        if not res or not res.get("success", False):
            raise RuntimeError(self._err_text(res))
        r = res.get("result") or {}
        return {"functions": r.get("functions", []), "status": r.get("status", [])}

    def functions(self, dev_id: str) -> list[dict]:
        with self._lock:
            res = self.cloud.getfunctions(dev_id)
        if not res or not res.get("success", False):
            raise RuntimeError(self._err_text(res))
        return res.get("result", {}).get("functions", [])

    def status(self, dev_id: str) -> list[dict]:
        with self._lock:
            res = self.cloud.getstatus(dev_id)
        if not res or not res.get("success", False):
            raise RuntimeError(self._err_text(res))
        return res.get("result", [])

    def stream_url(self, dev_id: str, stream_type: str = "rtsp") -> str:
        """Live-Stream-Link einer Kamera („rtsp“ oder „hls“), gilt nur wenige Minuten."""
        with self._lock:
            res = self.cloud.cloudrequest(f"/v1.0/devices/{dev_id}/stream/actions/allocate",
                                          action="POST", post={"type": stream_type})
        if not res or not res.get("success", False):
            raise RuntimeError(self._err_text(res))
        url = (res.get("result") or {}).get("url")
        if not url:
            raise RuntimeError("Die Kamera hat keinen Stream-Link geliefert. Ist sie online?")
        return url

    def send(self, dev_id: str, commands: list[dict]) -> None:
        with self._lock:
            res = self.cloud.sendcommand(dev_id, {"commands": commands})
        if not res or not res.get("success", False):
            raise RuntimeError(self._err_text(res))


# --------------------------------------------------------------------------- #
# Smart-Life-Konto (QR-Code-Anmeldung, ohne Developer-Projekt)
# --------------------------------------------------------------------------- #
# Tuya vergibt für diese Schnittstelle keine eigenen Client-IDs an Privatleute.
# Wie andere Community-Tools nutzen wir deshalb die Kennung der offiziellen
# Home-Assistant-Integration (Open Source). Das kann Tuya jederzeit ändern.
SMARTLIFE_CLIENT_ID = "HA_3y9q4ak7g4ephrvke"
SMARTLIFE_SCHEMA = "haauthorize"


def _sharing():
    try:
        import tuya_sharing
    except ImportError as exc:
        raise RuntimeError("Das Python-Paket „tuya-device-sharing-sdk“ fehlt. "
                           "Installieren mit: pip install --user tuya-device-sharing-sdk") from exc
    return tuya_sharing


def qr_login_start(user_code: str) -> str:
    """Fordert einen Login-Token an. Gibt den Inhalt für den QR-Code zurück."""
    res = _sharing().LoginControl().qr_code(SMARTLIFE_CLIENT_ID, SMARTLIFE_SCHEMA, user_code)
    if not res or not res.get("success"):
        raise RuntimeError(explain_error(res) + "\nIst der Benutzercode richtig?")
    return res["result"]["qrcode"]


def qr_login_poll(token: str, user_code: str) -> dict | None:
    """None, solange der QR-Code noch nicht in der App bestätigt wurde."""
    ok, info = _sharing().LoginControl().login_result(token, SMARTLIFE_CLIENT_ID, user_code)
    return info if ok else None


class SmartLifeAccount:
    """Gleiche Schnittstelle wie TuyaAccount, aber über das Smart-Life-App-Konto."""

    def __init__(self, acc: dict):
        from . import config
        ts = _sharing()

        acc_id = acc.get("id", "")

        class _TokenSaver(ts.SharingTokenListener):
            def update_token(self, token_info):
                config.update_token(acc_id, token_info)

        self._lock = threading.Lock()
        self._last_update = 0.0
        self.manager = ts.Manager(SMARTLIFE_CLIENT_ID, acc["user_code"], acc["terminal_id"],
                                  acc["endpoint"], acc["token_info"], _TokenSaver())

    def _update(self, force=False):
        import time
        with self._lock:
            if force or time.monotonic() - self._last_update > 10:
                self.manager.update_device_cache()
                self._last_update = time.monotonic()

    def _device(self, dev_id):
        dev = self.manager.device_map.get(dev_id)
        if dev is None:
            raise RuntimeError("Gerät nicht im Smart-Life-Konto gefunden")
        return dev

    def list_devices(self) -> list[dict]:
        try:
            self._update(force=True)
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Smart-Life-Konto: {exc}\nGgf. unter Menü → Tuya-Konto neu anmelden.") from exc
        devices = []
        for d in self.manager.device_map.values():
            mapping = {}
            for dp, strat in (getattr(d, "local_strategy", None) or {}).items():
                code = strat.get("status_code") if isinstance(strat, dict) else None
                if code:
                    mapping[str(dp)] = code
            devices.append({"id": d.id, "name": d.name, "key": getattr(d, "local_key", ""),
                            "category": d.category, "mapping": mapping,
                            "specs": self._specs_of(d)})
        if not devices:
            raise RuntimeError("In deinem Smart-Life-Konto sind keine Geräte. Hast du mit der "
                               "richtigen App gescannt (Smart Life oder Tuya Smart)?")
        return devices

    @staticmethod
    def _specs_of(dev) -> dict:
        conv = lambda items: [{"code": f.code, "type": f.type, "values": f.values}  # noqa: E731
                              for f in (items or {}).values()]
        return {"functions": conv(getattr(dev, "function", {})),
                "status": conv(getattr(dev, "status_range", {}))}

    def specs(self, dev_id: str) -> dict:
        if dev_id not in self.manager.device_map:
            self._update(force=True)
        return self._specs_of(self._device(dev_id))

    def functions(self, dev_id: str) -> list[dict]:
        if dev_id not in self.manager.device_map:
            self._update(force=True)
        return [{"code": f.code, "type": f.type, "values": f.values}
                for f in self._device(dev_id).function.values()]

    def status(self, dev_id: str) -> list[dict]:
        self._update()
        return [{"code": k, "value": v} for k, v in self._device(dev_id).status.items()]

    def stream_url(self, dev_id: str, stream_type: str = "rtsp") -> str:
        """Live-Stream-Link einer Kamera („rtsp“ oder „hls“), gilt nur wenige Minuten."""
        with self._lock:
            url = self.manager.get_device_stream_allocate(dev_id, stream_type)
        if not url:
            raise RuntimeError("Die Kamera hat keinen Stream-Link geliefert. Ist sie online?")
        return url

    def send(self, dev_id: str, commands: list[dict]) -> None:
        with self._lock:
            self.manager.send_commands(dev_id, commands)
            self._last_update = 0.0  # nächster Status frisch aus der Cloud


def make_account(acc: dict):
    """Erzeugt das passende Konto-Objekt aus einem Kontoeintrag (blockierend)."""
    mode = acc.get("mode", "developer")
    if mode == "smartlife":
        obj = SmartLifeAccount(acc)
    elif mode == "tapo":
        from .tapo import TapoAccount
        obj = TapoAccount(acc)
    elif mode == "wiz":
        from .wiz import WizAccount
        obj = WizAccount(acc)
    elif mode == "ledvance":
        from .ledvance import LedvanceAccount
        obj = LedvanceAccount(acc)
    else:
        obj = TuyaAccount(acc["access_id"], acc["access_secret"], acc.get("region", "eu"))
    obj.id = acc.get("id", "")
    obj.label = acc.get("label", "")
    obj.vendor = mode if mode in ("tapo", "wiz", "ledvance") else "tuya"
    return obj


def scan_lan() -> dict:
    """Sucht Tuya-Geräte im LAN. Gibt {device_id: {"ip": …, "version": …}} zurück."""
    try:
        found = tinytuya.deviceScan(verbose=False)
    except TypeError:
        found = tinytuya.deviceScan(False)
    result = {}
    for ip, info in (found or {}).items():
        dev_id = info.get("gwId") or info.get("id")
        if dev_id:
            result[dev_id] = {"ip": info.get("ip", ip), "version": str(info.get("version", "3.3"))}
    return result


# --------------------------------------------------------------------------- #
# Eine Lampe
# --------------------------------------------------------------------------- #
@dataclass
class Light:
    id: str
    name: str
    key: str = ""
    ip: str = ""
    version: str = "3.3"
    category: str = ""
    account: TuyaAccount | None = None
    state: LightState = field(default_factory=LightState)

    vendor = "tuya"       # Klassenattribut, kein Dataclass-Feld
    account_id = ""
    model = ""

    def __post_init__(self):
        self._io_lock = threading.Lock()
        self._pending: dict = {}
        self._pending_lock = threading.Lock()
        self._wake = threading.Event()
        self._local_schema: LocalSchema | None = None
        self._cloud_schema: CloudSchema | None = None
        self.on_error = None      # callback(light, message)
        self.on_changed = None    # callback(light)
        threading.Thread(target=self._worker, daemon=True).start()

    # ---------------- Transport ----------------
    def _local_device(self):
        dev = tinytuya.Device(self.id, address=self.ip, local_key=self.key,
                              version=float(self.version or 3.3))
        dev.set_socketTimeout(3)
        dev.set_socketRetryLimit(1)
        return dev

    @property
    def can_local(self) -> bool:
        return bool(self.ip and self.key)

    def _cloud(self) -> CloudSchema:
        if not self.account:
            raise RuntimeError("Kein Tuya-Konto eingerichtet")
        if self._cloud_schema is None:
            self._cloud_schema = CloudSchema(self.account.functions(self.id))
        return self._cloud_schema

    # ---------------- Lesen ----------------
    def refresh(self) -> LightState:
        """Blockierend – aus einem Hintergrund-Thread aufrufen."""
        with self._io_lock:
            errors = []
            if self.can_local:
                try:
                    res = self._local_device().status()
                    if res and "dps" in res:
                        schema = LocalSchema.detect(res["dps"])
                        if schema:
                            self._local_schema = schema
                            schema.parse(res["dps"], self.state)
                            self.state.online, self.state.transport = True, "lokal"
                            return self.state
                    errors.append(str(res.get("Error") if isinstance(res, dict) else res))
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            if self.account:
                try:
                    schema = self._cloud()
                    schema.parse(self.account.status(self.id), self.state)
                    self.state.online, self.state.transport = True, "cloud"
                    return self.state
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            self.state.online, self.state.transport = False, ""
            log.info("%s nicht erreichbar: %s", self.name, "; ".join(errors))
            return self.state

    # ---------------- Schreiben ----------------
    def apply(self, cmd: dict) -> None:
        """Nicht blockierend. Befehle werden gesammelt und im Worker gesendet –
        schnelle Slider-Bewegungen werden so automatisch zusammengefasst."""
        st = self.state
        if "on" in cmd:
            st.on = cmd["on"]
        if "mode" in cmd:
            st.mode = cmd["mode"]
        if "brightness" in cmd:
            st.brightness = cmd["brightness"]
        if "temp" in cmd:
            st.temp = cmd["temp"]
        if "colour" in cmd:
            st.hue, st.sat, st.val = cmd["colour"]
        with self._pending_lock:
            self._pending.update(cmd)
        self._wake.set()

    def set_power(self, on: bool):
        self.apply({"on": on})

    def set_brightness(self, pct: int):
        pct = max(1, pct)
        if self.state.mode == "colour" and self.state.has_colour:
            self.apply({"colour": (self.state.hue, self.state.sat, pct), "on": True})
        else:
            self.apply({"brightness": pct, "mode": "white", "on": True})

    def set_temp(self, pct: int):
        self.apply({"temp": pct, "mode": "white", "on": True})

    def set_colour(self, hue: int, sat: int, val: int | None = None):
        val = self.state.val if val is None else val
        self.apply({"colour": (hue, sat, max(1, val)), "mode": "colour", "on": True})

    def set_mode(self, mode: str):
        if mode == "colour":
            self.apply({"mode": "colour",
                        "colour": (self.state.hue, self.state.sat, max(1, self.state.val))})
        else:
            self.apply({"mode": "white"})

    def _worker(self):
        while True:
            self._wake.wait()
            with self._pending_lock:
                cmd, self._pending = self._pending, {}
                self._wake.clear()
            if not cmd:
                continue
            try:
                self._send(cmd)
            except Exception as exc:  # noqa: BLE001
                if self.on_error:
                    self.on_error(self, str(exc))

    def _send(self, cmd: dict):
        with self._io_lock:
            local_err = None
            if self.can_local:
                try:
                    if self._local_schema is None:
                        res = self._local_device().status()
                        self._local_schema = LocalSchema.detect((res or {}).get("dps", {}))
                    if self._local_schema:
                        payload = self._local_schema.encode(cmd)
                        res = self._local_device().set_multiple_values(payload)
                        if not (isinstance(res, dict) and "Error" in res):
                            self.state.transport = "lokal"
                            self.state.online = True
                            return
                        local_err = res.get("Error")
                except Exception as exc:  # noqa: BLE001
                    local_err = str(exc)
            if self.account:
                commands = self._cloud().encode(cmd)
                if commands:
                    self.account.send(self.id, commands)
                    self.state.transport = "cloud"
                    self.state.online = True
                return
            raise RuntimeError(f"{self.name}: lokal nicht erreichbar ({local_err})")


# --------------------------------------------------------------------------- #
# Alle anderen Geräte: Steckdosen, Leisten, Schalter, Sensoren, Rollläden …
# --------------------------------------------------------------------------- #
CAMERA_CATEGORIES = {"sp", "dghsxj", "tapo_camera"}   # Tuya-Kamera, Türklingel, Tapo-Kamera

SWITCH_CATEGORIES = {
    "cz",     # Steckdose
    "pc",     # Steckdosenleiste
    "kg",     # Schalter
    "tdq",    # Leistungsschalter
    "dlq",    # Sicherungsautomat
    "wkcz",   # Steckdose (Variante)
    "qjdcz",  # Steckdose mit Licht
    "znjdq",  # Relais
    "szjqr",  # Fingerbot
}

MAIN_SWITCH_RE = re.compile(r"^switch(_\d+|_usb\d+)?$")

# Übliche Datenpunkte, falls die Cloud keine Zuordnung liefert
FALLBACK_DPS = {"switch": "1", "countdown_1": "9", "add_ele": "17", "cur_current": "18",
                "cur_power": "19", "cur_voltage": "20", "relay_status": "38",
                "light_mode": "39", "child_lock": "40"}


def device_kind(category: str) -> str:
    if category in LIGHT_CATEGORIES:
        return "light"
    if category in SWITCH_CATEGORIES:
        return "switch"
    return "other"


def _values(v) -> dict:
    if isinstance(v, dict):
        return v
    try:
        return json.loads(v) if v else {}
    except (TypeError, ValueError):
        return {}


@dataclass
class DeviceState:
    online: bool = False
    transport: str = ""


class GenericDevice:
    """Steuert ein beliebiges Tuya-Gerät über seine Codes (switch_1, cur_power …)."""

    vendor = "tuya"
    account_id = ""
    model = ""

    def __init__(self, id, name, key="", ip="", version="3.3", category="",
                 account=None, mapping=None, specs=None):
        self.id, self.name, self.key, self.ip = id, name, key, ip
        self.version, self.category, self.account = version, category, account
        self.state = DeviceState()
        self.values: dict = {}           # code -> Rohwert
        self.on_error = None
        self._io_lock = threading.Lock()
        self._pending: dict = {}
        self._pending_lock = threading.Lock()
        self._wake = threading.Event()
        self.set_meta(mapping or {}, specs or {})
        threading.Thread(target=self._worker, daemon=True).start()

    # ---------------- Beschreibung ----------------
    def set_meta(self, mapping: dict, specs: dict):
        self.functions = {f["code"]: {"type": f.get("type", ""), "values": _values(f.get("values"))}
                          for f in specs.get("functions", []) if f.get("code")}
        self.statuses = {f["code"]: {"type": f.get("type", ""), "values": _values(f.get("values"))}
                         for f in specs.get("status", []) if f.get("code")}
        self.mapping = {str(k): v for k, v in mapping.items()}
        known = set(self.mapping.values())
        for code in set(self.functions) | set(self.statuses):
            if code in known:
                continue
            m = re.match(r"^switch_(\d+)$", code)
            dp = m.group(1) if m else FALLBACK_DPS.get(code)
            if dp and dp not in self.mapping:
                self.mapping[dp] = code
        self.code_to_dp = {c: dp for dp, c in self.mapping.items()}

    @property
    def kind(self) -> str:
        return device_kind(self.category)

    @property
    def can_local(self) -> bool:
        return bool(self.ip and self.key and self.mapping)

    def spec(self, code) -> dict:
        return self.statuses.get(code) or self.functions.get(code) or {}

    def label(self, code) -> str:
        return code_name(code, self.category)

    def main_switches(self) -> list[str]:
        codes = [c for c, f in self.functions.items()
                 if f["type"] == "Boolean" and MAIN_SWITCH_RE.match(c)]
        if not codes:  # ohne Befehlssatz: aus den Werten ableiten
            codes = [c for c, v in self.values.items()
                     if isinstance(v, bool) and MAIN_SWITCH_RE.match(c)]
        return sorted(codes, key=lambda c: (len(c), c))

    def any_on(self) -> bool:
        return any(bool(self.values.get(c)) for c in self.main_switches())

    def _local_device(self):
        dev = tinytuya.Device(self.id, address=self.ip, local_key=self.key,
                              version=float(self.version or 3.3))
        dev.set_socketTimeout(3)
        dev.set_socketRetryLimit(1)
        return dev

    # ---------------- Lesen ----------------
    def refresh(self):
        with self._io_lock:
            errors = []
            if self.can_local:
                try:
                    res = self._local_device().status()
                    if res and "dps" in res:
                        for dp, val in res["dps"].items():
                            code = self.mapping.get(str(dp))
                            if code:
                                self.values[code] = val
                        self.state.online, self.state.transport = True, "lokal"
                        return self.state
                    errors.append(str(res.get("Error") if isinstance(res, dict) else res))
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            if self.account:
                try:
                    for item in self.account.status(self.id):
                        self.values[item["code"]] = item["value"]
                    self.state.online, self.state.transport = True, "cloud"
                    return self.state
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            self.state.online, self.state.transport = False, ""
            log.info("%s nicht erreichbar: %s", self.name, "; ".join(errors))
            return self.state

    # ---------------- Schreiben ----------------
    def apply(self, changes: dict):
        """{code: wert} – nicht blockierend, wird gesammelt gesendet."""
        self.values.update(changes)
        with self._pending_lock:
            self._pending.update(changes)
        self._wake.set()

    def set_power(self, on: bool):
        codes = self.main_switches()
        if codes:
            self.apply({c: bool(on) for c in codes})

    def _worker(self):
        while True:
            self._wake.wait()
            with self._pending_lock:
                changes, self._pending = self._pending, {}
                self._wake.clear()
            if not changes:
                continue
            try:
                self._send(changes)
            except Exception as exc:  # noqa: BLE001
                if self.on_error:
                    self.on_error(self, f"{self.name}: {exc}")

    def _send(self, changes: dict):
        with self._io_lock:
            local_err = None
            if self.can_local and all(c in self.code_to_dp for c in changes):
                try:
                    payload = {self.code_to_dp[c]: v for c, v in changes.items()}
                    res = self._local_device().set_multiple_values(payload)
                    if not (isinstance(res, dict) and "Error" in res):
                        self.state.online, self.state.transport = True, "lokal"
                        return
                    local_err = res.get("Error")
                except Exception as exc:  # noqa: BLE001
                    local_err = str(exc)
            if self.account:
                self.account.send(self.id, [{"code": c, "value": v} for c, v in changes.items()])
                self.state.online, self.state.transport = True, "cloud"
                return
            raise RuntimeError(f"lokal nicht erreichbar ({local_err or 'keine Zuordnung'})")


# --------------------------------------------------------------------------- #
# Anzeige-Texte
# --------------------------------------------------------------------------- #
CODE_NAMES = {
    "switch": "Schalter", "switch_usb1": "USB", "switch_usb2": "USB 2",
    "child_lock": "Kindersicherung", "relay_status": "Nach Stromausfall",
    "light_mode": "Kontrollleuchte", "countdown_1": "Countdown", "cycle_time": "Zeitplan",
    "cur_power": "Leistung", "cur_voltage": "Spannung", "cur_current": "Stromstärke",
    "add_ele": "Verbrauch seit Reset", "today_energy": "Verbrauch heute", "va_temperature": "Temperatur", "temp_current": "Temperatur",
    "va_humidity": "Luftfeuchte", "humidity_value": "Luftfeuchte", "battery_percentage": "Batterie",
    "battery_state": "Batterie", "doorcontact_state": "Tür/Fenster offen", "pir": "Bewegung",
    "pir_state": "Bewegung", "control": "Steuerung", "percent_control": "Position",
    "percent_state": "Aktuelle Position", "work_state": "Status", "fault": "Störung",
    "temp_set": "Solltemperatur", "mode": "Modus", "fan_speed": "Lüfterstufe",
    "fan_speed_enum": "Lüfterstufe", "watersensor_state": "Wassermelder",
    "smoke_sensor_status": "Rauchmelder", "co2_value": "CO₂", "pm25_value": "Feinstaub PM2,5",
}

ENUM_NAMES = {
    "power_off": "Aus", "power_on": "An", "last": "Letzter Zustand", "memory": "Letzter Zustand",
    "relay": "Zeigt Schaltzustand", "pos": "Zeigt Position", "none": "Aus",
    "open": "Öffnen", "stop": "Stopp", "close": "Schließen", "continue": "Weiter",
    "auto": "Automatisch", "manual": "Manuell", "low": "Niedrig", "middle": "Mittel",
    "high": "Hoch", "alarm": "Alarm", "normal": "Normal", "opening": "Öffnet",
    "closing": "Schließt", "closed": "Geschlossen", "opened": "Offen",
}


def code_name(code: str, category: str = "") -> str:
    if code in CODE_NAMES:
        return CODE_NAMES[code]
    m = re.match(r"^switch_(\d+)$", code)
    if m:
        return f"{'Steckdose' if category in ('cz', 'pc', 'wkcz') else 'Schalter'} {m.group(1)}"
    return code.replace("_", " ").capitalize()


def enum_name(value) -> str:
    return ENUM_NAMES.get(str(value), str(value).replace("_", " ").capitalize())


def format_value(code: str, raw, spec: dict) -> str:
    vals = (spec or {}).get("values") or {}
    typ = (spec or {}).get("type", "")
    if isinstance(raw, bool) or typ == "Boolean":
        return "Ja" if raw else "Nein"
    if typ == "Enum":
        return enum_name(raw)
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        scale = int(vals.get("scale", 0) or 0)
        num = raw / (10 ** scale) if scale else raw
        unit = str(vals.get("unit", "") or "")
        text = f"{num:.{scale}f}".replace(".", ",") if scale else str(num)
        return f"{text} {unit}".strip()
    return str(raw)
