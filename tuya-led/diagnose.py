#!/usr/bin/env python3
"""Diagnose für die LED-Steuerung: prüft alle Konten und den LAN-Scan Schritt für Schritt.

Aufruf:  python3 diagnose.py
Die Ausgabe enthält keine Passwörter, Secrets oder Local Keys.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.append(str(Path.home() / ".local/share/tuya-led"))

from tuya_led import config  # noqa: E402
from tuya_led.backend import make_account, scan_lan  # noqa: E402

MODES = {"smartlife": "Smart-Life-App", "developer": "Tuya-Developer-Projekt", "tapo": "TP-Link Tapo"}


def step(title):
    print(f"\n=== {title} ===")


def versions():
    for mod, name in (("tinytuya", "tinytuya"), ("tuya_sharing", "tuya-device-sharing-sdk"),
                      ("kasa", "python-kasa")):
        try:
            m = __import__(mod)
            print(f"{name:25} {getattr(m, '__version__', 'installiert')}")
        except ImportError:
            print(f"{name:25} FEHLT")


def print_music_settings(account, ip):
    """Musik-/Sound-Einstellungen eines Tapo-Lichts zeigen (für Sync-to-Sound)."""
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
    print(f"      Musik-Einstellungen: {music or 'keine – Sync-to-Sound läuft hier nur über das Handy'}")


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
        name = acc.get("label") or acc["id"]
        print(f"\n--- {name}  [{MODES.get(acc.get('mode'), acc.get('mode'))}, id={acc['id']}]")
        try:
            obj = make_account(acc)
            found = obj.discover() if acc.get("mode") == "tapo" else obj.list_devices()
            for r in getattr(obj, "last_rejected", []) or []:
                print(f"ABGELEHNT: {r['ip']} ({r.get('type')}) – {r.get('error')}")
                print("  → In der Tapo-App „Drittanbieter-Kompatibilität“ (aus- und wieder) einschalten.")
        except Exception as exc:  # noqa: BLE001
            print("FEHLER:", exc)
            continue
        finally:
            # offene Tapo-Verbindungen schließen (sonst „Unclosed client session“)
            if acc.get("mode") == "tapo" and "obj" in locals() and hasattr(obj, "close"):
                obj.close()
        if acc.get("mode") != "tapo":
            tuya_ok = True
        print(f"{len(found)} Gerät(e):")
        for d in found:
            all_ids[d["id"]] = d.get("name")
            extra = f"IP={d.get('ip')}  Modell={d.get('model')}" if acc.get("mode") == "tapo" else \
                f"Local Key={'ja' if d.get('key') else 'NEIN'}"
            print(f"  - {d.get('name')!s:30} Kategorie={d.get('category')!s:8} {extra}")
            if acc.get("mode") == "tapo" and d.get("category") in ("dd", "dj"):
                print_music_settings(obj, d.get("ip"))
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


if __name__ == "__main__":
    main()
