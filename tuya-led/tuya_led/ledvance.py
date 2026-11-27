"""Ledvance / Osram Smart+ WiFi – technisch Tuya-Geräte, rein lokal (baut auf tuya.py auf).

Ledvance-Geräte stecken in der Ledvance-App, nicht in Smart Life. Die Cloud-Anmeldung
der App hilft hier deshalb nicht. Dafür zeigt die Ledvance-App Geräte-ID und
Local Key an; damit spricht die App die Geräte direkt im Heimnetz an. IP-Adresse,
Protokollversion und Gerätetyp (Lampe oder Steckdose) ermittelt sie selbst.
"""

from __future__ import annotations

import tinytuya

from .backend import log
from .tuya import TuyaDevice, TuyaLight, scan_lan

VERSIONS = ("3.5", "3.4", "3.3", "3.1")

# Übliche Datenpunkte von Tuya-Steckdosen (Ledvance hält sich daran)
PLUG_DPS = {
    "9": ("countdown_1", "Integer", {"min": 0, "max": 86400, "step": 1, "unit": "s"}),
    "17": ("add_ele", "Integer", {"unit": "kWh", "scale": 3}),
    "18": ("cur_current", "Integer", {"unit": "mA", "scale": 0}),
    "19": ("cur_power", "Integer", {"unit": "W", "scale": 1}),
    "20": ("cur_voltage", "Integer", {"unit": "V", "scale": 1}),
    "38": ("relay_status", "Enum", {"range": ["power_off", "power_on", "last"]}),
    "40": ("child_lock", "Boolean", {}),
}
READ_ONLY = {"add_ele", "cur_current", "cur_power", "cur_voltage"}


def looks_like_light(dps: dict) -> bool:
    """Lampe (Datenpunkte 20 ff. bzw. 1 + Modus als Text) – nicht Steckdosenleiste."""
    if isinstance(dps.get("20"), bool) and any(k in dps for k in ("21", "22", "24")):
        return True
    return isinstance(dps.get("1"), bool) and isinstance(dps.get("2"), str)


def plug_meta(dps: dict) -> tuple[str, dict, dict]:
    """Kategorie, Zuordnung DP → Code und Befehlssatz einer Steckdose aus ihren Datenpunkten."""
    mapping, functions, status = {}, [], []
    switches = sorted((int(k) for k, v in dps.items()
                       if k.isdigit() and 1 <= int(k) <= 6 and isinstance(v, bool)))
    for n in switches:
        mapping[str(n)] = f"switch_{n}"
        functions.append({"code": f"switch_{n}", "type": "Boolean", "values": {}})
    if switches and isinstance(dps.get("7"), bool):   # USB-Anschluss an Leisten
        mapping["7"] = "switch_usb1"
        functions.append({"code": "switch_usb1", "type": "Boolean", "values": {}})
    for dp, (code, typ, values) in PLUG_DPS.items():
        if dp in dps:
            mapping[dp] = code
            (status if code in READ_ONLY else functions).append(
                {"code": code, "type": typ, "values": values})
    category = "pc" if len(switches) > 1 else "cz"
    return category, mapping, {"functions": functions, "status": status}


def _status(dev_id: str, key: str, ip: str, version: str) -> dict | None:
    dev = tinytuya.Device(dev_id, address=ip, local_key=key, version=float(version))
    dev.set_socketTimeout(3)
    dev.set_socketRetryLimit(1)
    res = dev.status()
    if isinstance(res, dict) and isinstance(res.get("dps"), dict) and res["dps"]:
        return res["dps"]
    return None


def probe(dev_id: str, key: str, ip: str = "", name: str = "") -> dict:
    """Gerät prüfen und beschreiben (blockierend). Wirft RuntimeError mit Klartext."""
    dev_id, key, ip = dev_id.strip(), key.strip(), ip.strip()
    versions = list(VERSIONS)
    if not ip:
        found = scan_lan().get(dev_id)
        if not found:
            raise RuntimeError("Das Gerät antwortet im Heimnetz nicht auf die Suche. Bitte die "
                               "IP-Adresse eintragen (steht in der Fritz!Box bzw. im Router) und "
                               "prüfen, ob die Geräte-ID stimmt.")
        ip = found["ip"]
        versions.sort(key=lambda v: v != found.get("version"))
    dps, version = None, ""
    for version in versions:
        try:
            dps = _status(dev_id, key, ip, version)
        except Exception as exc:  # noqa: BLE001
            log.info("Ledvance %s mit v%s: %s", ip, version, exc)
        if dps:
            break
    if not dps:
        raise RuntimeError(f"Keine Antwort von {ip}. Stimmen Geräte-ID und Local Key? Der Key "
                           "ändert sich, wenn das Gerät in der Ledvance-App neu eingerichtet wird.")
    info = {"vendor": "ledvance", "key": key, "ip": ip, "version": version}
    if looks_like_light(dps):
        info["category"], kind = "dj", "Lampe"
    else:
        category, mapping, specs = plug_meta(dps)
        if not mapping:
            raise RuntimeError("Das Gerät antwortet, aber die App kennt diesen Gerätetyp noch nicht "
                               f"(Datenpunkte: {', '.join(sorted(dps))}).")
        info.update(category=category, mapping=mapping, specs=specs)
        kind = "Steckdosenleiste" if category == "pc" else "Steckdose"
    info["name"] = name.strip() or f"Ledvance-{kind} {dev_id[-4:]}"
    info["model"] = f"WiFi-{kind}"
    return info


# --------------------------------------------------------------------------- #
# „Konto“: sammelt die von Hand eingetragenen Geräte, hat keine Zugangsdaten
# --------------------------------------------------------------------------- #
class LedvanceAccount:
    vendor = "ledvance"

    def __init__(self, acc: dict):
        self.id = acc.get("id", "")

    def discover(self) -> list[dict]:
        """Gespeicherte Geräte zurückgeben; IP/Version aus der LAN-Suche auffrischen."""
        from . import config
        own = {k: v for k, v in config.load_devices().items() if v.get("account") == self.id}
        if not own:
            return []
        try:
            lan = scan_lan()
        except Exception as exc:  # noqa: BLE001
            log.info("LAN-Suche für Ledvance: %s", exc)
            lan = {}
        out = []
        for dev_id, info in own.items():
            d = dict(info, id=dev_id)
            if dev_id in lan and not info.get("manual"):
                d.update(lan[dev_id])
            out.append(d)
        return out


class LedvanceLight(TuyaLight):
    vendor = "ledvance"


class LedvanceDevice(TuyaDevice):
    vendor = "ledvance"

    def label(self, code) -> str:
        if code == "switch_1" and len(self.main_switches()) == 1:
            return "Steckdose"
        return super().label(code)
