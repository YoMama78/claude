"""Szenen und Effekte von Tuya-Lampen und -Strips.

Tuya speichert Szenen nicht mit Namen im Gerät, sondern als codierte Daten in einem
„Szenen-Datenpunkt“. Je nach Gerät ist das einer von dreien (wichtigster zuerst):

  * dreamlight_scene_mode (DP 51) – Strips mit einzeln ansteuerbaren LEDs (RGBIC);
    Aufbau je Hersteller verschieden
  * scene_data_v2         (DP 25) – Lampen und einfache RGB-Strips; Aufbau dokumentiert
  * scene_data            (DP 6)  – ältere Lampen (v1)

Damit auch künftige Geräte funktionieren, wird nichts modellspezifisch hinterlegt:
  * Jede Szene, die gerade läuft (z. B. in der Smart-Life- oder LSC-App gewählt),
    lässt sich unter einem Namen merken und später wieder setzen – roh, genau so,
    wie das Gerät sie meldet.
  * Für das dokumentierte Format scene_data_v2 bringt die App eigene Effekte mit.
  * Ältere Lampen mit eingebauten Szenenmodi (scene_1 … scene_4) bekommen diese.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

# --------------------------------------------------------------------------- #
# Szenen-Datenpunkte
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Slot:
    name: str          # interner Name
    dp: str            # lokaler Datenpunkt
    code: str          # Code in der Tuya-Cloud
    schema: str        # passt zu LocalSchema-Version "v2" / "v1"


SLOTS = (Slot("dreamlight", "51", "dreamlight_scene_mode", "v2"),
         Slot("scene_v2", "25", "scene_data_v2", "v2"),
         Slot("scene_v1", "6", "scene_data", "v1"))


# Rückfall für Geräte mit herstellereigenem Szenen-Datenpunkt (z. B. manche LSC-Strips):
# alle Text-Datenpunkte außer den Standardwerten werden zusammen gemerkt.
RAW = Slot("raw", "", "", "")
_SKIP_DPS = {"v2": {"20", "21", "22", "23", "24", "26", "27", "28"},
             "v1": {"1", "2", "3", "4", "5"}}
_SKIP_CODES = {"switch_led", "work_mode", "bright_value", "bright_value_v2", "temp_value",
               "temp_value_v2", "colour_data", "colour_data_v2", "countdown", "countdown_1",
               "music_data", "control_data"}
# Datenpunkte, die manche Geräte erst auf Nachfrage melden (tinytuya updatedps)
PROBE_DPS = [6, 7, 8, 9, 10, 25, 51, 52, 53, 101, 102, 103, 104, 105, 106]


def raw_local(local_version: str | None, dps: dict | None) -> dict:
    skip = _SKIP_DPS.get(local_version or "", set())
    return {str(k): v for k, v in (dps or {}).items()
            if str(k) not in skip and isinstance(v, str) and v.strip()}


def raw_cloud(vals: dict | None) -> dict:
    return {k: v for k, v in (vals or {}).items()
            if k not in _SKIP_CODES and isinstance(v, (str, dict)) and v not in ("", {})}


def raw_matches(saved: dict | None, current: dict | None) -> bool:
    """Gemerkte Rohwerte laufen gerade (alle gemerkten Datenpunkte haben denselben Wert)."""
    if not saved or not current:
        return False
    return all(str(current.get(k, "")).lower() == str(v).lower() for k, v in saved.items())


# Lichterketten ohne Modus-Datenpunkt (kein DP 21, keine Farbe): Der Effekt steckt in einem
# herstellereigenen Hex-Datenpunkt ab 101, erstes Byte = Modus, danach z. B. Helligkeit und
# Tempo (Beispiel: „0403e803e8“ = Modus 4). Typisch für Ketten mit 8 Leuchtmodi.
MODE_COUNT = 8


def detect_mode_dp(local_version: str | None, dps: dict | None) -> str | None:
    dps = dps or {}
    if local_version != "v2" or "21" in dps or "24" in dps:
        return None
    for key in sorted((k for k in map(str, dps) if k.isdigit() and int(k) >= 101), key=int):
        val = dps.get(key, dps.get(int(key)) if key.isdigit() else None)
        if isinstance(val, str) and len(val) >= 2 and len(val) % 2 == 0:
            try:
                int(val, 16)
            except ValueError:
                continue
            return key
    return None


def mode_of(value) -> int | None:
    try:
        return int(str(value)[:2], 16)
    except (TypeError, ValueError):
        return None


def detect_slot(local_version: str | None, dps: dict | None, cloud_codes) -> Slot | None:
    """Den Szenen-Datenpunkt dieses Geräts finden (lokal oder laut Cloud)."""
    dps, cloud_codes = dps or {}, set(cloud_codes or ())
    mode_dp = detect_mode_dp(local_version, dps)
    if mode_dp:
        return Slot("modus", mode_dp, "", "v2")
    for slot in SLOTS:
        if local_version == slot.schema and slot.dp in dps:
            return slot
    # RGBIC-Strips (z. B. LSC Smart Connect) melden DP 51 oft nicht, wohl aber
    # Streifenlänge/Pixelzahl (DP 46/47/53) – dann ist es ein Dreamlight-Strip.
    if local_version == "v2" and ({"46", "47", "53"} & set(map(str, dps))):
        return SLOTS[0]
    if "light_pixel" in cloud_codes or "lightpixel_number_set" in cloud_codes:
        return SLOTS[0]
    for slot in SLOTS:
        if slot.code in cloud_codes:
            return slot
    return None


# --------------------------------------------------------------------------- #
# scene_data_v2: lokal Hex-Text, in der Cloud JSON
#   Szene:  Nummer (1 Byte) + 1–8 Einheiten
#   Einheit: Wechselintervall, Übergangszeit, Übergangsart (je 1 Byte),
#            Farbton, Sättigung, Helligkeit, Weiß-Helligkeit, Farbtemperatur (je 2 Byte)
#   Übergangsart: 00 statisch, 01 springen, 02 fließend
# --------------------------------------------------------------------------- #
CHANGE_MODES = {0: "static", 1: "jump", 2: "gradient"}


def v2_encode(num: int, units: list[dict]) -> str:
    out = "%02x" % (num & 0xFF)
    for u in units[:8]:
        out += "%02x%02x%02x%04x%04x%04x%04x%04x" % (
            u.get("switch", 50), u.get("fade", 50), u.get("mode", 0),
            u.get("h", 0), u.get("s", 0), u.get("v", 0), u.get("bright", 0), u.get("temp", 0))
    return out


def v2_decode(raw: str) -> tuple[int, list[dict]]:
    raw = (raw or "").strip()
    num, units = int(raw[:2], 16), []
    for i in range(2, len(raw) - 25, 26):
        p = raw[i:i + 26]
        units.append({"switch": int(p[0:2], 16), "fade": int(p[2:4], 16), "mode": int(p[4:6], 16),
                      "h": int(p[6:10], 16), "s": int(p[10:14], 16), "v": int(p[14:18], 16),
                      "bright": int(p[18:22], 16), "temp": int(p[22:26], 16)})
    return num, units


def v2_to_cloud(raw: str) -> dict:
    num, units = v2_decode(raw)
    return {"scene_num": num, "scene_units": [
        {"unit_change_mode": CHANGE_MODES.get(u["mode"], "static"),
         "unit_switch_duration": u["switch"], "unit_gradient_duration": u["fade"],
         "h": u["h"], "s": u["s"], "v": u["v"], "bright": u["bright"], "temperature": u["temp"]}
        for u in units]}


def cloud_to_v2(obj) -> str:
    if isinstance(obj, str):
        obj = json.loads(obj)
    rev = {v: k for k, v in CHANGE_MODES.items()}
    return v2_encode(int(obj.get("scene_num", 0)), [
        {"switch": int(u.get("unit_switch_duration", 50)), "fade": int(u.get("unit_gradient_duration", 50)),
         "mode": rev.get(u.get("unit_change_mode"), 0), "h": int(u.get("h", 0)), "s": int(u.get("s", 0)),
         "v": int(u.get("v", 0)), "bright": int(u.get("bright", 0)), "temp": int(u.get("temperature", 0))}
        for u in obj.get("scene_units") or []])


def _colours(hues, mode, speed, sat=1000):
    return [{"switch": speed, "fade": speed, "mode": mode, "h": h, "s": sat, "v": 1000} for h in hues]


def _whites(levels, mode, speed, temp=0):
    return [{"switch": speed, "fade": speed, "mode": mode, "bright": b, "temp": temp} for b in levels]


# Eigene Effekte im dokumentierten Format (Nummern ab 0x60, um Hersteller-Szenen nicht zu treffen)
GENERATED = {
    "Regenbogen (fließend)": v2_encode(0x60, _colours((0, 60, 120, 180, 240, 300), 2, 60)),
    "Regenbogen (springend)": v2_encode(0x61, _colours((0, 60, 120, 180, 240, 300), 1, 40)),
    "Party": v2_encode(0x62, _colours((0, 240, 120, 300, 60, 180, 30, 270), 1, 15)),
    "Ozean": v2_encode(0x63, _colours((170, 190, 210, 230, 200), 2, 80)),
    "Sonnenuntergang": v2_encode(0x64, _colours((0, 12, 25, 38, 25, 12), 2, 80)),
    "Wald": v2_encode(0x65, _colours((80, 100, 120, 140, 110), 2, 80, sat=850)),
    "Kerzenlicht": v2_encode(0x66, _whites((1000, 700, 900, 600, 950, 750), 2, 12)),
    "Atmen (warmweiß)": v2_encode(0x67, _whites((1000, 80), 2, 90)),
}

# Eingebaute Szenenmodi älterer Lampen (Modus-Datenpunkt = "scene_1" … "scene_4")
# Dreamlight-Szenen (DP 51 „dreamlight_scene_mode“, Base64) – dieselben Szenen wie in der
# LSC-/Smart-Life-App bei RGBIC-Strips. Werte aus tuya-local (dreamlight_led_strip.yaml).
DREAMLIGHT = {
    "Eisblau": "ARUKUlLgAABkAMFhALQwALVSAMRj",
    "Gletscherexpress": "ARYKZGRgAABkAJJfAMZg",
    "Wolkenmeer": "ARcDXl5gAABkADgvAB5cANVFARpk",
    "Feuerwerk am Meer": "ARgCZGTgAABkALI5AQpkAS1kAT9k",
    "Hütte im Schnee": "ARkKVFRgAABkALEsAMBk",
    "Glühwürmchennacht": "ARoDS0vgAABkAOA5AQlT",
    "Nordland": "ARsDX19gAABkAK45AMRdAPlk",
    "Grasland": "ARwKWlrgAABSAJ1kAI5k",
    "Nordlicht": "AR0DUlLgAABkAK5kAKZkAMFkAMxk",
    "Spätherbst": "AR4KUlLgAABkABlkACJeACxbABRkAAxk",
    "Traum-Meteor": "AUcFTU0AAABkAQNFAMFD",
    "Vorfrühling": "AUgGMjIAAABkAU5BAB9J",
    "Frühlingsausflug": "AUkHDg4AAABkANo3AVJBAFw3",
    "Nachtdienst": "AUoIMjIAAABkAPdQAClPAQ04AKMn",
    "Windspiel": "AUsJMjIAAABkAQNFAEE6ACVLAF5C",
    "Lichter der Stadt": "AUwMMjIAAABkANhNAMFDAQNFAFw3",
    "Murmeln": "AU0NMjIAAABkAChkAF5CAMFkAP9Q",
    "Sommerzug": "AU4OMjIAAABkAD5fAL5c",
    "Heiligabend": "AU8PGRkAAABkALxkAC1OAABkAGQ8",
    "Traummeer": "AVAQMjIAAABkAOZHAGQ8ARlNALg5",
    "Spiel": "AR8CX19gAABkARBkANJkAK1kAItk",
    "Urlaub": "ASAKVVVgAABkAMJYAT4zAP9GAR1k",
    "Arbeit": "ASEDPDxgAABkAL8YAQQX",
    "Party (Strip)": "ASIEZGRgAABkANdcALxTADceACw/AWE/",
    "Trend": "ASMCZGRgAABkAQhLALEvAM1X",
    "Sport": "ASQKS0tgAABkALwmANZVARhkAPlN",
    "Meditation": "ASUDQ0NgAABkALc1AJtUAM1h",
    "Date": "ASYBWVngAABkARlHAUk9AM1hACZk",
    "Weihnachten": "ASkCYWHgAABkAAtkANlkACtkAJFkALlk",
    "Valentinstag": "ASoBZGRgAABkARVkAQVkAUVkAS9k",
    "Halloween": "ASsDWlrgAABkAABXARZkANpkALNkAJVk",
    "Erntedank": "ASwKSEhgAABkAD1kAQxbALpJABdh",
    "Tag des Waldes": "AS0CWVlgAABkAJxjALxiAHtg",
    "Muttertag": "AS4DWlpgAABkAT42AQxWAR8j",
    "Vatertag": "AS8CZGTgAABkANxCALZKAOFN",
    "Fußballtag": "ATACXl5gAABkAABkAHhkALtk",
    "Sommeridyll": "ATMDUlJgAABkAIhQANI5APsn",
    "Traum vom Meer": "ATQDXV1gAABkAPc2ATUrAMY0AJEp",
    "Liebe und Traum": "ATUDUlJgAABNARJiATBd",
    "Frühlingsangeln": "ATYCSUlgAABkAGY8ADxJAB5k",
    "Neonwelt": "ATcKWlpgAABkADNYABhkAQBFAONeAKww",
    "Traumland": "ATgCV1fgAABkAQxkARpBAUdZABVkADw4",
    "Sommerwind": "ATkDSEjgAABkAFlkALNH",
    "Planetenreise": "AToCXV3gAABNALReARxkAOhJAMZf",
}

V1_BUILTIN = {"scene_1": "Natur", "scene_2": "Szene 2", "scene_3": "Rave", "scene_4": "Regenbogen"}
