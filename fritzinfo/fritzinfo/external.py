"""Öffentliche Adressen „aus Sicht des Internets“ über ipify.org.

Nur auf ausdrücklichen Wunsch (Einstellung „external_ip“): Der Dienst erfährt dabei die
Adressen dieses Rechners. api.ipify.org antwortet nur über IPv4, api6.ipify.org nur über
IPv6 – so kommen beide Adressen getrennt zurück.
"""

import ipaddress
import json
import urllib.error
import urllib.request
from datetime import datetime

SERVICE = "ipify.org"
URLS = {4: "https://api.ipify.org?format=json", 6: "https://api6.ipify.org?format=json"}


def _ask(url, version, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "FritzInfo"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ip = json.loads(resp.read().decode()).get("ip", "")
    except urllib.error.URLError as e:
        if version == 6:
            return None, "keine IPv6-Verbindung ins Internet"
        return None, f"nicht erreichbar ({e.reason})"
    except (TimeoutError, OSError):
        return None, "keine Antwort"
    except ValueError:
        return None, "ungültige Antwort"
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return None, "ungültige Antwort"
    if addr.version != version:
        return None, f"lieferte eine IPv{addr.version}-Adresse"
    return str(addr), None


def fetch(timeout=8) -> dict:
    out = {"time": datetime.now(), "service": SERVICE, "errors": {}}
    for version, url in URLS.items():
        ip, err = _ask(url, version, timeout)
        out[f"ipv{version}"] = ip
        if err:
            out["errors"][f"ipv{version}"] = err
    return out


def describe(ext: dict, conn: dict) -> dict:
    """Erklärende Hinweise: Wie hängen die Adressen mit denen der FRITZ!Box zusammen?"""
    hints = {}
    v4 = ext.get("ipv4")
    if v4:
        mode = (conn or {}).get("ipv4_mode")
        if conn and v4 == conn.get("ipv4"):
            hints["ipv4"] = "entspricht der öffentlichen IPv4-Adresse der FRITZ!Box"
        elif mode == "none":
            hints["ipv4"] = ("gemeinsam genutzte Adresse des Anbieters (DS-Lite) – "
                             "die FRITZ!Box selbst kennt sie nicht")
        elif mode == "cgnat":
            hints["ipv4"] = "Adresse des Anbieters hinter Carrier-NAT"
        else:
            hints["ipv4"] = "weicht von der Adresse der FRITZ!Box ab (z. B. VPN aktiv?)"
    v6 = ext.get("ipv6")
    if v6:
        prefix = (conn or {}).get("ipv6_prefix")
        try:
            in_prefix = bool(prefix) and ipaddress.ip_address(v6) in ipaddress.ip_network(prefix, strict=False)
        except ValueError:
            in_prefix = False
        if in_prefix:
            hints["ipv6"] = "Adresse dieses Rechners aus deinem Heimnetz-Präfix"
        elif conn and v6 == conn.get("ipv6"):
            hints["ipv6"] = "Adresse der FRITZ!Box selbst"
        elif prefix:
            hints["ipv6"] = "liegt nicht in deinem Heimnetz-Präfix (z. B. VPN aktiv?)"
    return hints
