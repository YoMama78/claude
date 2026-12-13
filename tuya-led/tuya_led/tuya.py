"""Tuya / Smart Life: Cloud (Konto, Geräteliste, Local Keys) und lokale LAN-Steuerung.

Strategie:
  * Über die Tuya-Cloud (dein verknüpftes Smart-Life/Tuya-Konto) werden die
    Geräte samt "Local Key" geholt.
  * Ein LAN-Scan ermittelt IP-Adresse und Protokollversion jedes Geräts.
  * Gesteuert wird dann bevorzugt lokal (schnell, ohne Cloud). Klappt das nicht,
    fällt die App automatisch auf die Cloud-API zurück.

Ledvance (ledvance.py) baut auf TuyaLight/TuyaDevice auf.
"""

from __future__ import annotations

import colorsys
import json
import re
import threading

import tinytuya

from .backend import GenericDevice, Light, LightState, log
from . import config
from . import tuya_scenes as scenes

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
# Tuya-Lampe: lokal über tinytuya, sonst über die Cloud
# --------------------------------------------------------------------------- #
class TuyaLight(Light):
    vendor = "tuya"

    def __post_init__(self):
        self._local_schema: LocalSchema | None = None
        self._cloud_schema: CloudSchema | None = None
        self._dps: dict = {}            # zuletzt lokal gelesene Datenpunkte
        self._cloud_vals: dict = {}     # zuletzt aus der Cloud gelesene Werte
        self._builtin: dict = {}        # Effektname -> ("value", Hex) | ("mode", "scene_N")
        self._probed: bool | None = False   # Szenen-Datenpunkte nachgefragt (None: geht nicht)
        self._last_effect = ""          # zuletzt von hier gesetzter Effekt
        super().__post_init__()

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
                            self._dps = dict(res["dps"])
                            self._probe_scene_dps(schema)
                            self._update_effects()
                            self.state.online, self.state.transport = True, "lokal"
                            return self.state
                    errors.append(str(res.get("Error") if isinstance(res, dict) else res))
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            if self.account:
                try:
                    schema = self._cloud()
                    status = self.account.status(self.id)
                    schema.parse(status, self.state)
                    self._cloud_vals = {x["code"]: x.get("value") for x in status if "code" in x}
                    self._update_effects()
                    self.state.online, self.state.transport = True, "cloud"
                    return self.state
                except Exception as exc:  # noqa: BLE001
                    errors.append(str(exc))
            self.state.online, self.state.transport = False, ""
            log.info("%s nicht erreichbar: %s", self.name, "; ".join(errors))
            return self.state

    def _send(self, cmd: dict):
        with self._io_lock:
            local_err = None
            if self.can_local:
                try:
                    if self._local_schema is None:
                        res = self._local_device().status()
                        self._local_schema = LocalSchema.detect((res or {}).get("dps", {}))
                    if self._local_schema:
                        payload = self._local_payload(cmd)
                        res = self._local_device().set_multiple_values(payload)
                        if not (isinstance(res, dict) and "Error" in res):
                            self.state.transport = "lokal"
                            self.state.online = True
                            return
                        local_err = res.get("Error")
                except Exception as exc:  # noqa: BLE001
                    local_err = str(exc)
            if self.account:
                commands = self._cloud_commands(cmd)
                if commands:
                    self.account.send(self.id, commands)
                    self.state.transport = "cloud"
                    self.state.online = True
                return
            raise RuntimeError(f"{self.name}: lokal nicht erreichbar ({local_err})")


    # ---------------- Szenen / Effekte ----------------
    def set_effect(self, name: str):
        self._last_effect = name
        super().set_effect(name)

    def _probe_scene_dps(self, schema):
        """Läuft eine Szene, deren Daten das Gerät nicht von sich aus meldet: nachfragen.

        Manche Strips (z. B. LSC Smart Connect) melden ihre Szenendaten nur auf ausdrückliche
        Nachfrage (UPDATEDPS). Das passiert bei jeder Abfrage, solange eine Szene läuft.
        """
        if self.state.mode != "scene":
            self._probed = False
            return
        if scenes.detect_slot(schema.version, self._dps, ()) or scenes.raw_local(schema.version, self._dps):
            return
        if self._probed is None:         # Gerät kennt keine Nachfrage – nicht ständig wiederholen
            return
        try:
            dev = self._local_device()
            dev.updatedps(scenes.PROBE_DPS)
            res = dev.status()
            if isinstance(res, dict) and isinstance(res.get("dps"), dict):
                self._dps.update(res["dps"])
                if not self._probed:
                    log.info("%s: Szenen-Datenpunkte nachgefragt: %s", self.name,
                             {k: v for k, v in sorted(res["dps"].items())})
            self._probed = True
        except Exception as exc:  # noqa: BLE001
            log.info("%s: updatedps nicht möglich: %s", self.name, exc)
            self._probed = None

    def _slot(self):
        codes = self._cloud_schema.ranges if self._cloud_schema else ()
        version = self._local_schema.version if self._local_schema else None
        slot = scenes.detect_slot(version, self._dps, codes)
        if slot is None and (self._local_schema or self._cloud_schema):
            slot = scenes.RAW          # herstellereigene Szene: Rohwerte merken
        return slot

    def _slot_value(self, slot):
        """Aktueller Wert des Szenen-Datenpunkts – (lokal, Cloud)."""
        if slot.name == "raw":
            version = self._local_schema.version if self._local_schema else None
            return (scenes.raw_local(version, self._dps) or None,
                    scenes.raw_cloud(self._cloud_vals) or None)
        return self._dps.get(slot.dp), self._cloud_vals.get(slot.code)

    def _v1_modes(self) -> bool:
        if self._local_schema and self._local_schema.version == "v1":
            return True
        mode_rng = (self._cloud_schema.ranges.get("work_mode") or {}) if self._cloud_schema else {}
        return "scene_1" in (mode_rng.get("range") or [])

    @staticmethod
    def _norm(slot, value):
        """Werte vergleichbar machen (scene_data_v2: Cloud-JSON -> Hex)."""
        if value is None:
            return None
        is_json = not isinstance(value, str) or value.lstrip().startswith("{")
        if slot is not None and slot.name == "scene_v2" and is_json:
            try:
                return scenes.cloud_to_v2(value)
            except (ValueError, TypeError, AttributeError):
                return None
        return str(value).lower()

    def _update_effects(self):
        slot, st = self._slot(), self.state
        builtin = {}
        if slot is not None and slot.name == "scene_v2":
            builtin.update({n: ("value", v) for n, v in scenes.GENERATED.items()})
        if slot is not None and slot.name == "dreamlight":
            builtin.update({n: ("dream", v) for n, v in scenes.DREAMLIGHT.items()})
        if self._v1_modes():
            builtin.update({n: ("mode", m) for m, n in scenes.V1_BUILTIN.items()})
        if slot is not None and slot.name == "modus":
            seen = scenes.mode_of(self._dps.get(slot.dp))
            count = self.mode_count()
            if seen is not None and seen > count:   # Gerät nutzt mehr Modi: Liste erweitern
                count = self.set_mode_count(seen)
            builtin.update({f"Modus {n}": ("modus", n) for n in range(1, count + 1)})
            st.mode = "scene"           # Lichterkette: läuft immer in einem Leuchtmodus
        self._builtin = builtin
        if slot is None and not builtin:
            self.effects, st.effect = [], ""
            return
        self.effects = list(builtin) + [n for n in self.saved_effects if n not in builtin]
        if st.mode in scenes.V1_BUILTIN:
            st.effect, st.mode = scenes.V1_BUILTIN[st.mode], "scene"
            return
        if st.mode != "scene" or slot is None:
            st.effect, self._last_effect = "", ""
            return
        local, cloud = self._slot_value(slot)
        st.effect = ""
        if local is None and cloud is None:
            # Gerät meldet die laufende Szene nicht (z. B. LSC-Strips, DP 51):
            # dann zeigen wir den zuletzt von hier gesetzten Effekt.
            if self._last_effect in self.effects:
                st.effect = self._last_effect
            return
        if slot.name == "modus":
            cur = str(local or "").lower()
            for name, data in self.saved_effects.items():
                if data.get("slot") == "modus" and str(data.get("value", "")).lower() == cur:
                    st.effect = name
                    return
            n = scenes.mode_of(cur)
            if n is not None and f"Modus {n}" in builtin:
                st.effect = f"Modus {n}"
            return
        if slot.name == "raw":
            for name, data in self.saved_effects.items():
                if data.get("slot") == "raw" and (scenes.raw_matches(data.get("value"), local)
                                                  or scenes.raw_matches(data.get("cvalue"), cloud)):
                    st.effect = name
                    return
            return
        current = self._norm(slot, local if local is not None else cloud)
        for name, (kind, val) in builtin.items():
            if kind == "value" and current and current == val.lower():
                st.effect = name
                return
            if kind == "dream" and val in (local, cloud):
                st.effect = name
                return
        for name, data in self.saved_effects.items():
            for key in ("value", "cvalue"):
                if current and self._norm(slot, data.get(key)) == current:
                    st.effect = name
                    return

    def has_mode_count(self) -> bool:
        """Lichterkette mit nummerierten Leuchtmodi (Anzahl einstellbar)."""
        slot = self._slot()
        return slot is not None and slot.name == "modus"

    def mode_count(self) -> int:
        if getattr(self, "_mode_count", None) is None:
            try:
                n = int(config.load_devices().get(self.id, {}).get("mode_count") or 0)
            except (TypeError, ValueError):
                n = 0
            self._mode_count = n if n > 0 else scenes.MODE_COUNT
        return self._mode_count

    def set_mode_count(self, n: int) -> int:
        n = max(1, min(64, int(n)))
        self._mode_count = n
        config.update_device(self.id, mode_count=n)
        return n

    def can_capture_effect(self) -> bool:
        slot = self._slot()
        if slot is not None and slot.name == "modus":   # jeden Modus unter eigenem Namen merkbar
            cur = str(self._dps.get(slot.dp) or "").lower()
            return bool(cur) and not any(str(d.get("value", "")).lower() == cur
                                         for d in self.saved_effects.values())
        if self.state.mode != "scene" or slot is None or self.state.effect:
            return False
        return any(v is not None for v in self._slot_value(slot))

    def capture_effect(self, name: str) -> dict:
        slot = self._slot()
        if slot is None:
            raise RuntimeError("Diese Lampe meldet keine Szene")
        local, cloud = self._slot_value(slot)
        if local is None and cloud is None:
            raise RuntimeError("Gerade läuft keine Szene – bitte zuerst in der App eine wählen")
        if slot.name == "scene_v2":            # beide Formate ergänzen
            if local is None:
                local = scenes.cloud_to_v2(cloud)
            if cloud is None:
                cloud = scenes.v2_to_cloud(local)
        data = {"slot": slot.name, "dp": slot.dp, "code": slot.code, "value": local, "cvalue": cloud}
        self.remember_effect(name, data)
        self.effects = list(self._builtin) + [n for n in self.saved_effects if n not in self._builtin]
        self.state.effect = name
        return data

    def _effect_target(self, name: str) -> tuple[dict, list]:
        """Effekt in (lokale Datenpunkte, Cloud-Befehle) übersetzen."""
        mode_dp = self._local_schema.dp["mode"] if self._local_schema else "21"
        if name in self._builtin and self._builtin[name][0] == "mode":
            m = self._builtin[name][1]
            return {mode_dp: m}, [{"code": "work_mode", "value": m}]
        slot = self._slot()
        if name in self._builtin and self._builtin[name][0] == "modus" and slot is not None:
            cur = str(self._dps.get(slot.dp) or "")
            return {slot.dp: "%02x" % self._builtin[name][1] + cur[2:]}, []
        if name in self._builtin and self._builtin[name][0] == "dream":
            val = self._builtin[name][1]
            return ({mode_dp: "scene", "51": val},
                    [{"code": "work_mode", "value": "scene"},
                     {"code": "dreamlight_scene_mode", "value": val}])
        if name in self._builtin and slot is not None:
            hexval = self._builtin[name][1]
            return ({mode_dp: "scene", slot.dp: hexval},
                    [{"code": "work_mode", "value": "scene"},
                     {"code": slot.code, "value": scenes.v2_to_cloud(hexval)}])
        data = self.saved_effects.get(name)
        if not data:
            raise RuntimeError(f"Unbekannter Effekt „{name}“")
        if data.get("slot") == "modus":
            return {data["dp"]: data["value"]}, []
        if data.get("slot") == "raw":
            local = {mode_dp: "scene", **data["value"]} if data.get("value") else {}
            cloud = ([{"code": "work_mode", "value": "scene"}]
                     + [{"code": c, "value": v} for c, v in data["cvalue"].items()]
                     if data.get("cvalue") else [])
            return local, cloud
        local = {mode_dp: "scene", data["dp"]: data["value"]} if data.get("value") is not None else {}
        cloud = ([{"code": "work_mode", "value": "scene"}, {"code": data["code"], "value": data["cvalue"]}]
                 if data.get("cvalue") is not None else [])
        return local, cloud

    def _local_payload(self, cmd: dict) -> dict:
        payload = self._local_schema.encode({k: v for k, v in cmd.items() if k != "effect"})
        if "effect" in cmd:
            local, _cloud = self._effect_target(cmd["effect"])
            if not local:
                raise RuntimeError("Diese Szene wurde über die Cloud gemerkt")
            payload.update(local)
        mode_dp = self._local_schema.dp["mode"]
        if self._dps and mode_dp not in self._dps:
            payload.pop(mode_dp, None)  # Gerät ohne Modus-Datenpunkt (z. B. Lichterkette)
        return payload

    def _cloud_commands(self, cmd: dict) -> list:
        schema = self._cloud()
        commands = schema.encode({k: v for k, v in cmd.items() if k not in ("effect",)})
        if "effect" in cmd:
            _local, cloud = self._effect_target(cmd["effect"])
            if not cloud:
                raise RuntimeError("Diese Szene wurde nur lokal gemerkt – das Gerät ist lokal "
                                   "gerade nicht erreichbar")
            commands = [c for c in commands if c["code"] != schema.mode] + cloud
        return commands


# --------------------------------------------------------------------------- #
# Tuya-Steckdosen, -Schalter & Co.
# --------------------------------------------------------------------------- #
# Übliche Datenpunkte, falls die Cloud keine Zuordnung liefert
FALLBACK_DPS = {"switch": "1", "countdown_1": "9", "add_ele": "17", "cur_current": "18",
                "cur_power": "19", "cur_voltage": "20", "relay_status": "38",
                "light_mode": "39", "child_lock": "40"}


class TuyaDevice(GenericDevice):
    """Steuert ein beliebiges Tuya-Gerät über seine Codes (switch_1, cur_power …)."""

    vendor = "tuya"

    def set_meta(self, mapping: dict, specs: dict):
        """Wie die Basis, ergänzt fehlende Datenpunkte (switch_N → N, übliche Codes)."""
        super().set_meta(mapping, specs)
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
    def can_local(self) -> bool:
        return bool(self.ip and self.key and self.mapping)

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
