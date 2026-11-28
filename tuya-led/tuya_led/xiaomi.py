"""Xiaomi / Mi Home (Ventilatoren) über python-miio – lokal im Heimnetz (UDP 54321).

Xiaomi-Geräte brauchen ein „Token“ (32 Hex-Zeichen). Es steckt im Xiaomi-Konto,
nicht im Gerät, und wird einmalig z. B. mit dem Xiaomi-cloud-tokens-extractor
ausgelesen. Danach läuft alles lokal.

Zwei Gerätefamilien:
  * MIoT (neuere Modelle): Funktionen als „siid/piid“. Die Zuordnung kommt beim
    Hinzufügen aus der offenen Gerätebeschreibung (miot-spec.org) oder – ohne
    Internet – aus den Tabellen in python-miio. Sie wird in devices.json
    gespeichert, danach ist kein Internet mehr nötig.
  * miIO (ältere Modelle wie zhimi.fan.za4, dmaker.fan.p5): über die
    Geräteklassen von python-miio.

In der App erscheinen die Funktionen mit den bekannten Codes (switch,
fan_speed_percent …), dadurch funktionieren Geräteseite, Kacheln, Gruppen und das
OpenDeck-Plugin ohne Sonderwege.
"""

from __future__ import annotations

import json
import re
import threading
import urllib.request

from .backend import GenericDevice, log

FAN_CATEGORY = "fs"          # Tuya-Kategorie „Ventilator“ – gleiche Rubrik in der App
SPEC_BASE = "https://miot-spec.org/miot-spec-v2"
LEGACY_FANS = {
    "zhimi.fan.v2": "Fan", "zhimi.fan.v3": "Fan", "zhimi.fan.sa1": "Fan", "zhimi.fan.za1": "Fan",
    "zhimi.fan.za3": "Fan", "zhimi.fan.za4": "Fan", "dmaker.fan.p5": "FanP5",
    "leshow.fan.ss4": "FanLeshow",
}

# App-Code je Funktion (Beschriftungen stehen in backend.CODE_NAMES)
CODES = {
    "power": "switch", "fan_level": "fan_speed_enum", "fan_speed": "fan_speed_percent",
    "swing_mode": "switch_horizontal", "swing_mode_angle": "horizontal_angle", "mode": "mode",
    "power_off_time": "countdown_1", "child_lock": "child_lock", "buzzer": "beep",
    "light": "indicator_light", "temperature": "temp_current", "humidity": "humidity_value",
}


def _miio():
    try:
        import miio
    except ImportError as exc:
        raise RuntimeError("Das Python-Paket „python-miio“ fehlt. Installieren mit: "
                           "pip install --user python-miio") from exc
    return miio


def clean_token(text: str) -> str:
    token = re.sub(r"[\s\"']", "", text or "").lower()
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        raise ValueError("Das Token muss aus 32 Zeichen 0–9 und a–f bestehen.")
    return token


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text).lower()).strip("_") or "x"


def _error_text(exc) -> str:
    text = str(exc)
    name = type(exc).__name__
    low = text.lower()
    if any(k in low for k in ("timed out", "no response", "unable to discover")) \
            or (name == "DeviceException" and not text):
        return ("Keine Antwort. Stimmen IP-Adresse und Token? Das Token ändert sich, wenn der "
                "Lüfter in der Mi-Home-App neu eingerichtet wird.")
    return text or name


# --------------------------------------------------------------------------- #
# Zuordnung siid/piid → Funktion
# --------------------------------------------------------------------------- #
# (Dienst, Eigenschaft) laut miot-spec; None = in jedem Dienst
SPEC_PROPS = [
    ("fan", "on", "power"), ("fan", "fan-level", "fan_level"), ("fan", "speed-level", "fan_speed"),
    ("fan", "horizontal-swing", "swing_mode"), ("fan", "horizontal-angle", "swing_mode_angle"),
    ("fan", "mode", "mode"), (None, "off-delay-time", "power_off_time"),
    (None, "physical-controls-locked", "child_lock"), (None, "alarm", "buzzer"),
    ("indicator-light", "on", "light"), ("fan", "brightness", "light"),
    ("indicator-light", "brightness", "light"),
    ("environment", "temperature", "temperature"), (None, "relative-humidity", "humidity"),
]


def _short(urn: str) -> str:
    """urn:miot-spec-v2:property:fan-level:00000016:dmaker-p9:1 → fan-level"""
    parts = str(urn).split(":")
    return parts[3] if len(parts) > 3 else ""


def parse_spec(spec: dict) -> dict:
    """Gerätebeschreibung von miot-spec.org in die App-Zuordnung übersetzen."""
    found: dict = {}
    for svc in spec.get("services", []):
        stype = _short(svc.get("type", ""))
        for prop in svc.get("properties", []):
            ptype = _short(prop.get("type", ""))
            for want_svc, want_prop, name in SPEC_PROPS:
                if name in found or ptype != want_prop or (want_svc and want_svc != stype):
                    continue
                fmt = prop.get("format", "")
                if name == "light" and fmt != "bool":
                    continue      # Helligkeitsstufen statt Ein/Aus – auslassen
                entry = {"siid": svc["iid"], "piid": prop["iid"], "format": fmt,
                         "write": "write" in prop.get("access", []),
                         "unit": prop.get("unit", "")}
                if prop.get("value-list"):
                    entry["values"] = [[v["value"], v.get("description", str(v["value"]))]
                                       for v in prop["value-list"]]
                if prop.get("value-range"):
                    entry["range"] = list(prop["value-range"])
                found[name] = entry
                break
    return found


def fetch_spec(model: str, timeout: int = 15) -> dict:
    """Beschreibung des Modells von miot-spec.org holen (neueste freigegebene Version)."""
    def get(url):
        req = urllib.request.Request(url, headers={"User-Agent": "tuya-led"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode())
    instances = get(f"{SPEC_BASE}/instances?status=all").get("instances", [])
    mine = [i for i in instances if i.get("model") == model]
    if not mine:
        raise RuntimeError(f"Modell {model} ist auf miot-spec.org nicht verzeichnet")
    best = max(mine, key=lambda i: (i.get("status") == "released", i.get("version", 0)))
    return get(f"{SPEC_BASE}/instance?type={best['type']}")


def bundled_mapping(model: str) -> dict:
    """Zuordnung aus den Tabellen von python-miio (ohne Internet)."""
    tables, angles = {}, {}
    try:
        from miio.integrations.fan.dmaker import fan_miot as dm
        tables.update(dm.MIOT_MAPPING)
        tables.update(dm.FAN1C_MAPPINGS)
        angles.update(dm.SUPPORTED_ANGLES)
    except Exception:  # noqa: BLE001
        pass
    try:
        from miio.integrations.fan.zhimi import zhimi_miot as zm
        tables.update(zm.MIOT_MAPPING)
        angles.update(zm.SUPPORTED_ANGLES)
    except Exception:  # noqa: BLE001
        pass
    raw = tables.get(model)
    if not raw:
        return {}
    out = {}
    for name, ids in raw.items():
        if name not in CODES:
            continue
        entry = {"siid": ids["siid"], "piid": ids["piid"], "write": True, "unit": ""}
        if name == "fan_level":
            entry["values"] = [[n, f"Level{n}"] for n in range(1, 5)]
        elif name == "fan_speed":
            entry["range"] = [1, 100, 1]
        elif name == "swing_mode_angle" and model in angles:
            entry["values"] = [[a, str(a)] for a in angles[model]]
        elif name == "mode":
            entry["values"] = [[0, "Straight Wind"], [1, "Natural Wind"]]
        elif name == "power_off_time":
            entry["range"], entry["unit"] = [0, 480, 1], "minutes"
        elif name in ("temperature", "humidity"):
            entry["write"] = False
        out[name] = entry
    return out


# --------------------------------------------------------------------------- #
# Gerät prüfen und beschreiben
# --------------------------------------------------------------------------- #
def probe(ip: str, token: str, name: str = "") -> dict:
    """Lüfter ansprechen, Modell erkennen, Zuordnung ermitteln (blockierend)."""
    miio = _miio()
    ip, token = ip.strip(), clean_token(token)
    dev = miio.Device(ip, token, timeout=5)
    try:
        info = dev.info()
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(_error_text(exc)) from exc
    model = getattr(info, "model", "") or ""
    mac = (getattr(info, "mac_address", "") or "").lower().replace(":", "")
    out = {"vendor": "xiaomi", "ip": ip, "key": token, "model": model, "mac": mac,
           "category": FAN_CATEGORY, "name": name.strip()}
    if model in LEGACY_FANS:
        out["miio_class"] = LEGACY_FANS[model]
    elif ".fan." not in model and not model.startswith(("dmaker.", "zhimi.fan", "leshow.")):
        raise RuntimeError(f"Das Gerät ({model or 'unbekanntes Modell'}) ist kein Ventilator. "
                           "Unterstützt werden bisher nur Xiaomi-Ventilatoren.")
    else:
        mapping, source = {}, ""
        try:
            mapping, source = parse_spec(fetch_spec(model)), "miot-spec.org"
        except Exception as exc:  # noqa: BLE001
            log.info("miot-spec für %s: %s", model, exc)
        if "power" not in mapping:
            mapping, source = bundled_mapping(model), "python-miio"
        if "power" not in mapping:
            raise RuntimeError(f"Für das Modell {model} fehlt die Gerätebeschreibung. Beim ersten "
                               "Hinzufügen braucht die App einmal Internet (miot-spec.org).")
        out["miot"] = mapping
        out["spec_source"] = source
    if not out["name"]:
        out["name"] = f"Xiaomi Ventilator {mac[-4:].upper() if mac else model}"
    return out


# --------------------------------------------------------------------------- #
# „Konto“: sammelt die von Hand eingetragenen Geräte
# --------------------------------------------------------------------------- #
class XiaomiAccount:
    vendor = "xiaomi"

    def __init__(self, acc: dict):
        _miio()
        self.id = acc.get("id", "")

    def discover(self) -> list[dict]:
        """Gespeicherte Geräte zurückgeben (IP und Token werden von Hand gepflegt)."""
        from . import config
        return [dict(info, id=dev_id) for dev_id, info in config.load_devices().items()
                if info.get("account") == self.id]


# --------------------------------------------------------------------------- #
# Ventilator
# --------------------------------------------------------------------------- #
ENUM_KEYS = ("fan_level", "swing_mode_angle", "mode")


class XiaomiFan(GenericDevice):
    vendor = "xiaomi"

    def __init__(self, *args, **kwargs):
        self.miot: dict = {}
        self.miio_class = ""
        self._dev = None
        self._dev_addr = None
        self._dev_lock = threading.Lock()
        self._enum_maps: dict = {}     # Funktion -> {App-Wert: Gerätewert}
        super().__init__(*args, **kwargs)

    def configure(self, info: dict):
        """Zuordnung aus devices.json übernehmen (von build_device aufgerufen)."""
        miot, cls = info.get("miot") or {}, info.get("miio_class", "")
        if miot != self.miot or cls != self.miio_class or not self.functions:
            self.miot, self.miio_class = miot, cls
            self._enum_maps = {}
            self.set_meta({}, self._specs())
            self._reset()

    @property
    def token(self) -> str:
        return self.key

    # ---------------- Beschreibung ----------------
    def _features(self) -> dict:
        if self.miot:
            return self.miot
        legacy = {"power": {}, "fan_speed": {"range": [1, 100, 1]}, "swing_mode": {},
                  "power_off_time": {"range": [0, 480, 1], "unit": "minutes"},
                  "buzzer": {}}
        if self.miio_class in ("Fan", "FanP5"):
            legacy.update(child_lock={},
                          swing_mode_angle={"values": [[a, str(a)] for a in (30, 60, 90, 120)]})
        if self.miio_class == "FanP5" or self.model == "zhimi.fan.v2":
            legacy["light"] = {}     # andere zhimi-Modelle kennen nur Helligkeitsstufen
        if self.miio_class in ("FanP5", "FanLeshow"):
            legacy["mode"] = {"values": ([[0, "Straight Wind"], [1, "Natural Wind"]]
                                         if self.miio_class == "FanP5" else
                                         [[0, "Manual"], [1, "Sleep"], [2, "Strong"], [3, "Natural"]])}
        return legacy

    def _specs(self) -> dict:
        functions, status = [], []
        for name, entry in self._features().items():
            code = CODES.get(name)
            if not code:
                continue
            if name in ("power", "swing_mode", "child_lock", "buzzer", "light"):
                spec = {"code": code, "type": "Boolean", "values": {}}
            elif name in ENUM_KEYS and entry.get("values"):
                opts = {}
                for raw, desc in entry["values"]:
                    if name == "fan_level":
                        key = f"level_{raw}"
                    elif name == "swing_mode_angle":
                        key = f"angle_{raw}"
                    else:
                        key = _slug(desc)
                    opts[key] = raw
                self._enum_maps[name] = opts
                spec = {"code": code, "type": "Enum", "values": {"range": list(opts)}}
            elif name == "power_off_time":
                spec = {"code": code, "type": "Integer", "values": {"min": 0, "max": 86400, "unit": "s"}}
            elif name == "fan_speed" or entry.get("range"):
                lo, hi, step = (list(entry.get("range") or [1, 100, 1]) + [1])[:3]
                spec = {"code": code, "type": "Integer",
                        "values": {"min": lo, "max": hi, "step": step, "unit": "%"}}
            elif name in ("temperature", "humidity"):
                spec = {"code": code, "type": "Integer",
                        "values": {"scale": 1, "unit": "°C"} if name == "temperature"
                        else {"scale": 0, "unit": "%"}}
            else:
                continue
            (functions if entry.get("write", True) and name not in ("temperature", "humidity")
             else status).append(spec)
        return {"functions": functions, "status": status}

    def label(self, code) -> str:
        if code == "switch":
            return "Ventilator"
        if code == "countdown_1":
            return "Ausschalten in"
        return super().label(code)

    @property
    def can_local(self) -> bool:
        return bool(self.ip and self.token)

    # ---------------- Verbindung ----------------
    def _device(self):
        with self._dev_lock:
            if self._dev is None or self._dev_addr != (self.ip, self.token):
                miio = _miio()
                if self.miio_class:
                    cls = getattr(miio, self.miio_class)
                    self._dev = cls(self.ip, self.token, model=self.model, timeout=5)
                else:
                    self._dev = miio.Device(self.ip, self.token, timeout=5)
                self._dev_addr = (self.ip, self.token)
            return self._dev

    def _reset(self):
        with self._dev_lock:
            self._dev = None

    # ---------------- Lesen ----------------
    def refresh(self):
        with self._io_lock:
            try:
                self.values.update(self._read_legacy() if self.miio_class else self._read_miot())
                self.state.online, self.state.transport = True, "lokal"
            except Exception as exc:  # noqa: BLE001
                log.info("%s nicht erreichbar: %s", self.name, exc)
                self._reset()
                self.state.online, self.state.transport = False, ""
            return self.state

    def _to_app(self, name, raw):
        if raw is None:
            return None
        if name in self._enum_maps:
            return next((k for k, v in self._enum_maps[name].items() if v == raw), None)
        if name == "power_off_time":
            unit = (self._features().get(name) or {}).get("unit", "")
            return int(raw) * (1 if unit.startswith("s") else 60)
        if name == "temperature":
            return int(round(float(raw) * 10))
        if name in ("power", "swing_mode", "child_lock", "buzzer", "light"):
            return bool(raw)
        return int(raw) if isinstance(raw, (int, float)) else raw

    def _read_miot(self) -> dict:
        names = list(self.miot)
        out = {}
        for i in range(0, len(names), 15):   # höchstens 15 Eigenschaften je Anfrage
            chunk = names[i:i + 15]
            req = [{"did": n, "siid": self.miot[n]["siid"], "piid": self.miot[n]["piid"]}
                   for n in chunk]
            for res in self._device().send("get_properties", req) or []:
                n = res.get("did")
                if n in self.miot and res.get("code", 0) == 0:
                    val = self._to_app(n, res.get("value"))
                    if val is not None:
                        out[CODES[n]] = val
        if CODES["power"] not in out:
            raise RuntimeError("Gerät hat keinen Zustand geliefert")
        return out

    def _read_legacy(self) -> dict:
        st = self._device().status()
        raw = {"power": st.is_on,
               "fan_speed": getattr(st, "direct_speed", None) or getattr(st, "speed", None),
               "swing_mode": getattr(st, "oscillate", None),
               "swing_mode_angle": getattr(st, "angle", None),
               "power_off_time": getattr(st, "delay_off_countdown", None),
               "child_lock": getattr(st, "child_lock", None),
               "buzzer": getattr(st, "buzzer", None), "light": getattr(st, "led", None)}
        mode = getattr(st, "mode", None)
        if mode is not None:
            raw["mode"] = getattr(mode, "value", mode)
        out = {}
        for n, v in raw.items():
            if n == "power_off_time" and v is not None:
                # zhimi und dmaker P5 melden Sekunden, Leshow Minuten
                out[CODES[n]] = int(v) * (60 if self.miio_class == "FanLeshow" else 1)
                continue
            val = self._to_app(n, v) if n in self._features() else None
            if val is not None:
                out[CODES[n]] = val
        return out

    # ---------------- Schreiben ----------------
    def _send(self, changes: dict):
        with self._io_lock:
            by_code = {c: n for n, c in CODES.items()}
            try:
                for code, value in changes.items():
                    name = by_code.get(code)
                    if name is None:
                        continue
                    if self.miio_class:
                        self._write_legacy(name, value)
                    else:
                        self._write_miot(name, value)
            except Exception as exc:
                self._reset()
                raise RuntimeError(f"{self.name}: {_error_text(exc)}") from exc
            self.state.online, self.state.transport = True, "lokal"

    def _device_value(self, name, value):
        if name in self._enum_maps:
            return self._enum_maps[name][value]
        if name == "power_off_time":
            unit = (self._features().get(name) or {}).get("unit", "")
            return int(value) if unit.startswith("s") else int(round(int(value) / 60))
        if name in ("power", "swing_mode", "child_lock", "buzzer", "light"):
            return bool(value)
        return int(value)

    def _write_miot(self, name, value):
        entry = self.miot[name]
        res = self._device().send("set_properties", [{
            "did": name, "siid": entry["siid"], "piid": entry["piid"],
            "value": self._device_value(name, value)}])
        code = (res or [{}])[0].get("code", 0)
        if code not in (0, 1):
            raise RuntimeError(f"Das Gerät hat den Befehl abgelehnt (Fehler {code})")

    def _write_legacy(self, name, value):
        miio = _miio()
        dev = self._device()
        v = self._device_value(name, value)
        if name == "power":
            (dev.on if v else dev.off)()
        elif name == "fan_speed":
            (getattr(dev, "set_direct_speed", None) or dev.set_speed)(v)
        elif name == "swing_mode":
            dev.set_oscillate(v)
        elif name == "swing_mode_angle":
            dev.set_angle(v)
        elif name == "power_off_time":
            # zhimi: Sekunden, dmaker P5 und Leshow: Minuten
            dev.delay_off(int(value) if self.miio_class == "Fan" else v)
        elif name == "child_lock":
            dev.set_child_lock(v)
        elif name == "buzzer":
            dev.set_buzzer(v)
        elif name == "light":
            dev.set_led(v)
        elif name == "mode":
            enum = (miio.integrations.fan.dmaker.fan.OperationMode if self.miio_class == "FanP5"
                    else miio.integrations.fan.leshow.fan_leshow.OperationMode)
            dev.set_mode(enum(v))
