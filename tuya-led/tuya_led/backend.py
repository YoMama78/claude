"""Gemeinsamer Unterbau für alle Hersteller.

Hier liegt, was Tuya, Tapo, WiZ und Ledvance teilen: Lampenzustand, die
Basisklassen für Lampen und sonstige Geräte (Befehle sammeln und im Hintergrund
senden), Gerätetypen, Anzeigetexte und die Fabrik für Konten.

Die Anbindung der Hersteller steckt in eigenen Modulen:
  * tuya.py      – Tuya/Smart Life (Cloud-Konten, LAN-Suche, lokale Steuerung)
  * tapo.py      – TP-Link Tapo/Kasa (python-kasa)
  * wiz.py       – Philips WiZ (pywizlight)
  * ledvance.py  – Ledvance/Osram Smart+ WiFi (lokales Tuya)
  * xiaomi.py    – Xiaomi/Mi Home, bisher Ventilatoren (python-miio)
  * govee.py     – Govee über die LAN-API (UDP)
  * nanoleaf.py  – Nanoleaf über die OpenAPI (HTTP)
"""

from __future__ import annotations

import colorsys
import json
import logging
import re
import threading
from dataclasses import dataclass, field

log = logging.getLogger("tuya-led")

# Tuya-Kategorien für Beleuchtung (Lampen, Strips, Lichterketten, Deckenlampen …)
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
    effect: str = ""             # aktiver Effekt (bei mode == "scene"), z. B. Nanoleaf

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


# --------------------------------------------------------------------------- #
# Konten
# --------------------------------------------------------------------------- #
def make_account(acc: dict):
    """Erzeugt das passende Konto-Objekt aus einem Kontoeintrag (blockierend)."""
    from .tuya import SmartLifeAccount, TuyaAccount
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
    elif mode == "xiaomi":
        from .xiaomi import XiaomiAccount
        obj = XiaomiAccount(acc)
    elif mode == "govee":
        from .govee import GoveeAccount
        obj = GoveeAccount(acc)
    elif mode == "nanoleaf":
        from .nanoleaf import NanoleafAccount
        obj = NanoleafAccount(acc)
    else:
        obj = TuyaAccount(acc["access_id"], acc["access_secret"], acc.get("region", "eu"))
    obj.id = acc.get("id", "")
    obj.label = acc.get("label", "")
    obj.vendor = mode if mode in ("tapo", "wiz", "ledvance", "xiaomi", "govee", "nanoleaf") \
        else "tuya"
    return obj


# --------------------------------------------------------------------------- #
# Eine Lampe (Basis)
# --------------------------------------------------------------------------- #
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
    account: object | None = None
    state: LightState = field(default_factory=LightState)

    vendor = "tuya"       # Klassenattribut, kein Dataclass-Feld
    account_id = ""
    model = ""

    def __post_init__(self):
        self._io_lock = threading.Lock()
        self._pending: dict = {}
        self._pending_lock = threading.Lock()
        self._wake = threading.Event()
        self.on_error = None      # callback(light, message)
        self.on_changed = None    # callback(light)
        self.effects: list[str] = []   # wählbare Effekte (leer = keine Effektauswahl)
        self.saved_effects: dict = {}  # gemerkte Effekte {Name: Gerätedaten}, aus devices.json
        threading.Thread(target=self._worker, daemon=True).start()

    # ---------------- Transport (je Hersteller überschreiben) ----------------
    @property
    def can_local(self) -> bool:
        return False

    def refresh(self) -> LightState:
        """Blockierend – aus einem Hintergrund-Thread aufrufen."""
        self.state.online, self.state.transport = False, ""
        return self.state

    def _send(self, cmd: dict):
        raise RuntimeError(f"{self.name}: Steuerung für diesen Hersteller fehlt")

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
        if "effect" in cmd:
            st.effect = cmd["effect"]
        with self._pending_lock:
            if "effect" in cmd:      # Effekt ersetzt Farbe/Weiß und umgekehrt
                for k in ("colour", "temp"):
                    self._pending.pop(k, None)
            elif "colour" in cmd or "temp" in cmd:
                self._pending.pop("effect", None)
            self._pending.update(cmd)
        self._wake.set()

    def set_power(self, on: bool):
        self.apply({"on": on})

    def set_brightness(self, pct: int):
        pct = max(1, pct)
        if self.state.mode == "scene" and self.effects:   # Effekt läuft weiter, nur heller/dunkler
            self.apply({"brightness": pct, "on": True})
        elif self.state.mode == "colour" and self.state.has_colour:
            self.apply({"colour": (self.state.hue, self.state.sat, pct), "on": True})
        else:
            self.apply({"brightness": pct, "mode": "white", "on": True})

    def set_temp(self, pct: int):
        self.apply({"temp": pct, "mode": "white", "on": True})

    def set_colour(self, hue: int, sat: int, val: int | None = None):
        val = self.state.val if val is None else val
        self.apply({"colour": (hue, sat, max(1, val)), "mode": "colour", "on": True})

    def set_effect(self, name: str):
        self.apply({"effect": name, "mode": "scene", "on": True})

    # ---------------- Gemerkte Effekte (je Hersteller überschreiben) ----------------
    def load_saved_effects(self, saved: dict):
        """Gemerkte Effekte aus devices.json übernehmen (ruft build_device auf)."""
        self.saved_effects = dict(saved or {})

    def can_capture_effect(self) -> bool:
        """Läuft gerade ein Effekt/eine Szene, die sich unter einem Namen merken lässt?"""
        return False

    def capture_effect(self, name: str) -> dict:
        """Laufenden Effekt unter *name* merken; liefert die zu speichernden Daten."""
        raise RuntimeError("Dieses Gerät kann laufende Effekte nicht übernehmen")

    def remember_effect(self, name: str, data: dict):
        """Gemerkten Effekt speichern (Gerät und devices.json)."""
        from . import config
        self.saved_effects[name] = data
        config.update_device(self.id, scenes=dict(self.saved_effects))

    def forget_effect(self, name: str):
        from . import config
        self.saved_effects.pop(name, None)
        config.update_device(self.id, scenes=dict(self.saved_effects))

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


FAN_CATEGORIES = {"fs", "fsd"}   # Ventilatoren (Tuya-Kategorie, auch für Xiaomi genutzt)


def device_kind(category: str) -> str:
    if category in LIGHT_CATEGORIES:
        return "light"
    if category in SWITCH_CATEGORIES:
        return "switch"
    if category in FAN_CATEGORIES:
        return "fan"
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
    """Basis für Steckdosen, Schalter & Co.: Zustand als Codes (switch_1, cur_power …)."""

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
        """Befehlssatz (functions/status im Tuya-Format) und ggf. Zuordnung Datenpunkt → Code."""
        self.functions = {f["code"]: {"type": f.get("type", ""), "values": _values(f.get("values"))}
                          for f in specs.get("functions", []) if f.get("code")}
        self.statuses = {f["code"]: {"type": f.get("type", ""), "values": _values(f.get("values"))}
                         for f in specs.get("status", []) if f.get("code")}
        self.mapping = {str(k): v for k, v in mapping.items()}
        self.code_to_dp = {c: dp for dp, c in self.mapping.items()}

    # ---------------- Transport (je Hersteller überschreiben) ----------------
    @property
    def can_local(self) -> bool:
        return False

    def refresh(self):
        self.state.online, self.state.transport = False, ""
        return self.state

    def _send(self, changes: dict):
        raise RuntimeError("Steuerung für diesen Hersteller fehlt")

    @property
    def kind(self) -> str:
        return device_kind(self.category)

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
    "fan_speed_percent": "Geschwindigkeit", "switch_horizontal": "Schwenken",
    "horizontal_angle": "Schwenkwinkel", "beep": "Signalton", "indicator_light": "Display-Licht",
    "smoke_sensor_status": "Rauchmelder", "co2_value": "CO₂", "pm25_value": "Feinstaub PM2,5",
}


ENUM_NAMES = {
    "power_off": "Aus", "power_on": "An", "last": "Letzter Zustand", "memory": "Letzter Zustand",
    "relay": "Zeigt Schaltzustand", "pos": "Zeigt Position", "none": "Aus",
    "open": "Öffnen", "stop": "Stopp", "close": "Schließen", "continue": "Weiter",
    "auto": "Automatisch", "manual": "Manuell", "low": "Niedrig", "middle": "Mittel",
    "high": "Hoch", "alarm": "Alarm", "normal": "Normal", "opening": "Öffnet",
    "closing": "Schließt", "closed": "Geschlossen", "opened": "Offen",
    # Ventilator-Modi (Beschreibungen aus miot-spec, kleingeschrieben)
    "straight_wind": "Normaler Wind", "natural_wind": "Naturwind", "nature": "Naturwind",
    "natural": "Naturwind", "sleep": "Schlafmodus", "sleep_wind": "Schlafmodus",
    "strong": "Stark", "smart": "Smart", "favorite": "Favorit", "baby_wind": "Babywind",
    "direct_breeze": "Normaler Wind", "natural_breeze": "Naturwind", "sleep_mode": "Schlafmodus",
}


def _enum_pattern(value: str) -> str | None:
    m = re.fullmatch(r"level_?(\d+)", value)
    if m:
        return f"Stufe {m.group(1)}"
    m = re.fullmatch(r"angle_(\d+)", value)
    if m:
        return f"{m.group(1)}°"
    return None


def code_name(code: str, category: str = "") -> str:
    if code in CODE_NAMES:
        return CODE_NAMES[code]
    m = re.match(r"^switch_(\d+)$", code)
    if m:
        return f"{'Steckdose' if category in ('cz', 'pc', 'wkcz') else 'Schalter'} {m.group(1)}"
    return code.replace("_", " ").capitalize()


def enum_name(value) -> str:
    value = str(value)
    return ENUM_NAMES.get(value) or _enum_pattern(value) or value.replace("_", " ").capitalize()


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


# --------------------------------------------------------------------------- #
# Kompatibilität: Tuya-Namen, die früher hier lagen (z. B. für diagnose.py,
# OpenDeck-Plugin oder eigene Skripte), werden aus tuya.py durchgereicht.
# --------------------------------------------------------------------------- #
_MOVED_TO_TUYA = {"LocalSchema", "CloudSchema", "ERROR_HINTS", "explain_error", "TuyaAccount",
                  "SmartLifeAccount", "SMARTLIFE_CLIENT_ID", "SMARTLIFE_SCHEMA", "qr_login_start",
                  "qr_login_poll", "scan_lan", "FALLBACK_DPS"}


def __getattr__(name):
    if name in _MOVED_TO_TUYA:
        from . import tuya
        return getattr(tuya, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
