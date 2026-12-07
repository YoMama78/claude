#!/usr/bin/env python3
"""Diagnose für die LED-Steuerung: prüft alle Konten und den LAN-Scan Schritt für Schritt.

Aufruf:  python3 diagnose.py   (oder in der App: Menü → Konten → Diagnose ausführen)
Die Ausgabe enthält keine Passwörter, Secrets, Local Keys oder Tokens.
"""

import platform
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)   # python-miio u. a.

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(Path.home() / ".local/share/tuya-led"))

from tuya_led import config  # noqa: E402
from tuya_led.backend import make_account  # noqa: E402
from tuya_led.tuya import scan_lan  # noqa: E402

MODES = {"smartlife": "Smart-Life-App", "developer": "Tuya-Developer-Projekt", "tapo": "TP-Link Tapo",
         "wiz": "Philips WiZ", "ledvance": "Ledvance", "xiaomi": "Xiaomi", "govee": "Govee",
         "nanoleaf": "Nanoleaf"}
LOCAL = ("tapo", "wiz", "ledvance", "xiaomi", "govee", "nanoleaf")   # Suche über discover() statt Cloud-Geräteliste


def step(title):
    print(f"\n=== {title} ===")


def versions():
    from importlib import metadata
    import re
    import tuya_led
    app_py = Path(tuya_led.__file__).with_name("app.py")
    m = re.search(r'^VERSION = "([^"]+)"', app_py.read_text(encoding="utf-8"), re.M)
    VERSION = m.group(1) if m else "?"
    print(f"{'LED-Steuerung':25} {VERSION}")
    print(f"{'Python':25} {platform.python_version()}  ({sys.executable})")
    try:
        import gi
        gi.require_version("Gtk", "4.0")
        gi.require_version("Adw", "1")
        from gi.repository import Adw, Gtk
        print(f"{'GTK / libadwaita':25} {Gtk.get_major_version()}.{Gtk.get_minor_version()}"
              f" / {Adw.get_major_version()}.{Adw.get_minor_version()}")
    except Exception as exc:  # noqa: BLE001
        print(f"{'GTK / libadwaita':25} FEHLT ({exc})")
    for mod, dist, use in (("tinytuya", "tinytuya", "Tuya, Ledvance"),
                           ("tuya_sharing", "tuya-device-sharing-sdk", "Smart-Life-Anmeldung"),
                           ("kasa", "python-kasa", "Tapo"), ("pywizlight", "pywizlight", "WiZ"),
                           ("miio", "python-miio", "Xiaomi")):
        try:
            __import__(mod)
            try:
                ver = metadata.version(dist)
            except metadata.PackageNotFoundError:
                ver = "installiert"
            print(f"{dist:25} {ver}")
        except Exception as exc:  # noqa: BLE001
            print(f"{dist:25} FEHLT – nötig für {use} ({type(exc).__name__})")


def print_music_settings(account, ip):
    """Musik- und Effektdaten eines Tapo-Lichts zeigen (für Sync-to-Sound und eigene Effekte)."""
    from tuya_led.tapo import device_info
    try:
        async def read(dev):
            await dev.update()
            return device_info(dev)
        info = account.run(read, ip)
    except Exception as exc:  # noqa: BLE001
        print(f"      (Geräteinfos nicht lesbar: {exc})")
        return
    music = {k: v for k, v in info.items() if any(w in k.lower() for w in ("music", "rhythm", "sound"))}
    print(f"      Musik-Einstellungen: {music or 'keine'}")
    fx_keys = [k for k in info if k.endswith("_effect")]
    for key in fx_keys:
        print(f"      {key}: {info[key]}")
    if not fx_keys:
        print("      Lichteffekte: keine in der Geräteinfo")
    for method in ("get_lighting_effect", "get_segment_effect_rule"):
        try:
            async def fx(dev, m=method):
                return await dev._query_helper(m)
            print(f"      {method}: {account.run(fx, ip)}")
        except Exception as exc:  # noqa: BLE001
            print(f"      {method}: nicht abrufbar ({exc})")


def print_tuya_dps(d):
    """Alle Datenpunkte einer lokalen Tuya-Lampe zeigen (für Szenen aus der App)."""
    if not (d.get("ip") and d.get("key")):
        return
    try:
        import tinytuya
        from tuya_led.tuya_scenes import PROBE_DPS
        dev = tinytuya.Device(d["id"], address=d["ip"], local_key=d["key"],
                              version=float(d.get("version") or 3.3))
        dev.set_socketTimeout(4)
        res = dev.status()
        print(f"      Datenpunkte: {res.get('dps') if isinstance(res, dict) else res}")
        dev.updatedps(PROBE_DPS)
        res = dev.status()
        print(f"      nach Nachfrage: {res.get('dps') if isinstance(res, dict) else res}")
        print(f"      gemerkte Szenen: {list((d.get('scenes') or {}))}")
    except Exception as exc:  # noqa: BLE001
        print(f"      Datenpunkte nicht lesbar: {exc}")


def print_reachable(info, acc, obj):
    """Geräte einmal lokal abfragen (Ledvance, Xiaomi, Govee, Nanoleaf)."""
    from tuya_led.devices import build_device
    dev = build_device(info["id"], dict(info, account=acc["id"]), {acc["id"]: obj})
    try:
        dev.refresh()
    except Exception as exc:  # noqa: BLE001
        print(f"      erreichbar: NEIN ({exc})")
        return
    print(f"      erreichbar: {'ja' if dev.state.online else 'NEIN – IP, Key/Token und Netz prüfen'}")


def main():
    step("Pakete")
    versions()

    accounts = config.load_accounts()
    step(f"Konten ({len(accounts)})")
    if not accounts:
        print("Keine Konten gespeichert → in der App unter Menü → Konten hinzufügen.")
        return

    all_ids = {}
    tuya_ok = False
    for acc in accounts:
        obj = None
        found = []
        name = acc.get("label") or acc["id"]
        print(f"\n--- {name}  [{MODES.get(acc.get('mode'), acc.get('mode'))}, id={acc['id']}]")
        try:
            obj = make_account(acc)
            found = obj.discover() if acc.get("mode") in LOCAL else obj.list_devices()
            for r in getattr(obj, "last_rejected", []) or []:
                print(f"ABGELEHNT: {r['ip']} ({r.get('type')}) – {r.get('error')}")
                print("  → In der Tapo-App „Drittanbieter-Kompatibilität“ (aus- und wieder) einschalten.")
        except Exception as exc:  # noqa: BLE001
            print("FEHLER:", exc)
            continue
        finally:
            # offene Tapo-/WiZ-Verbindungen schließen (sonst „Unclosed client session“)
            if acc.get("mode") in ("tapo", "wiz") and obj is not None and hasattr(obj, "close"):
                obj.close()
        if acc.get("mode") not in LOCAL or acc.get("mode") == "ledvance":
            tuya_ok = True
        print(f"{len(found)} Gerät(e):")
        for d in found:
            all_ids[d["id"]] = d.get("name")
            mode = acc.get("mode")
            if mode in ("tapo", "wiz", "govee"):
                extra = f"IP={d.get('ip')}  Modell={d.get('model')}"
            elif mode == "nanoleaf":
                extra = f"IP={d.get('ip')}  Modell={d.get('model')}  Token={'ja' if d.get('key') else 'NEIN'}"
            elif mode == "xiaomi":
                extra = f"IP={d.get('ip')}  Modell={d.get('model')}  Token={'ja' if d.get('key') else 'NEIN'}"
            elif mode == "ledvance":
                extra = f"IP={d.get('ip')}  v{d.get('version')}  Local Key={'ja' if d.get('key') else 'NEIN'}"
            else:
                extra = f"Local Key={'ja' if d.get('key') else 'NEIN'}"
            print(f"  - {d.get('name')!s:30} Kategorie={d.get('category')!s:8} {extra}")
            if mode == "tapo" and d.get("category") in ("dd", "dj"):
                print_music_settings(obj, d.get("ip"))
            if mode in ("ledvance", "xiaomi", "govee", "nanoleaf"):
                print_reachable(d, acc, obj)
        if acc.get("mode") == "tapo":
            obj.close()   # Verbindungen der Musik-Abfrage wieder schließen

    if tuya_ok:
        step("LAN-Scan Tuya (ca. 20 Sekunden)")
        lan = scan_lan()
        print(f"{len(lan)} Tuya-Gerät(e) im LAN gefunden:")
        for dev_id, info in lan.items():
            print(f"  - {info['ip']:15} v{info['version']}  {all_ids.get(dev_id, '(in keinem Konto) ' + dev_id)}")

    step("Gespeicherte Geräte der App")
    saved = config.load_devices()
    print(f"{len(saved)} Gerät(e) in {config.DEVICES_FILE}")
    loc = {"keyring": "im Schlüsselbund", "file": "in den Konfigurationsdateien",
           "mixed": "teils im Schlüsselbund, teils in den Dateien"}[config.secrets_location()]
    print(f"Kennwörter und Schlüssel: {loc} (Schlüsselbund erreichbar: "
          f"{'ja' if config.keyring.available() else 'nein'})")
    from tuya_led.backend import LIGHT_CATEGORIES
    for dev_id, d in saved.items():
        if d.get("vendor", "tuya") in ("tuya", "ledvance") and d.get("category") in LIGHT_CATEGORIES \
                and d.get("ip") and d.get("key"):
            print(f"  - {d.get('name')!s:30} {d.get('ip')}  (Tuya-Lampe)")
            print_tuya_dps(dict(d, id=dev_id))


if __name__ == "__main__":
    main()
