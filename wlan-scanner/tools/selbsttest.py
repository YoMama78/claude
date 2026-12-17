#!/usr/bin/env python3
"""Selbsttest ohne WLAN: prüft die Parser für nmcli und iw, die Kanalrechnung, die Sicherheitsangaben,
die Netzsammlung und den CSV-Export. Alle Adressen sind erfunden.

Aufruf: python3 tools/selbsttest.py
"""

import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wlanscanner import scanner, wifi  # noqa: E402

IW = """\
BSS 02:5a:00:aa:bb:01(on wlp3s0) -- associated
	last seen: 1234.567s [boottime]
	TSF: 1234 usec (0d, 00:00:00)
	freq: 5180.0
	beacon interval: 100 TUs
	capability: ESS Privacy SpectrumMgmt ShortSlotTime RadioMeasure (0x1511)
	signal: -54.00 dBm
	last seen: 120 ms ago
	Information elements from Probe Response frame:
	SSID: Mein\\x20WLAN \\xc3\\xa4
	Supported rates: 6.0* 9.0 12.0* 18.0 24.0* 36.0 48.0 54.0 
	DS Parameter set: channel 36
	Country: DE	Environment: Indoor/Outdoor
		Channels [36 - 48] @ 23 dBm
	BSS Load:
		 * station count: 3
		 * channel utilisation: 28/255
		 * available admission capacity: 0 [*32us]
	HT capabilities:
		Capabilities: 0x9ef
	HT operation:
		 * primary channel: 36
		 * secondary channel offset: above
		 * STA channel width: any
	VHT capabilities:
		VHT Capabilities (0x0f8b69b6):
	VHT operation:
		 * channel width: 1 (80 MHz)
		 * center freq segment 1: 42
		 * center freq segment 2: 50
		 * VHT basic MCS set: 0xfffc
	HE capabilities:
		HE MAC Capabilities (0x000801185018):
	RSN:	 * Version: 1
		 * Group cipher: CCMP
		 * Pairwise ciphers: CCMP
		 * Authentication suites: PSK SAE
		 * Capabilities: 1-PTKSA-RC 1-GTKSA-RC MFP-capable (0x0080)
	WPS:	 * Version: 1.0
		 * Wi-Fi Protected Setup State: 2 (Configured)
		 * Manufacturer: AVM
		 * Model: FRITZ!Box
		 * Device name: FRITZ!Box 7590
BSS 02:5a:00:aa:bb:02(on wlp3s0)
	freq: 2462
	capability: ESS Privacy ShortSlotTime (0x0411)
	signal: -71.00 dBm
	last seen: 2300 ms ago
	SSID: 
	HT operation:
		 * primary channel: 11
		 * secondary channel offset: below
		 * STA channel width: any
	WPA:	 * Version: 1
		 * Group cipher: TKIP
		 * Pairwise ciphers: TKIP CCMP
		 * Authentication suites: PSK
"""

NMCLI = (
    "*:02\\:5A\\:00\\:AA\\:BB\\:01:Mein WLAN ä:Infra:36:5180 MHz:540 Mbit/s:72:WPA2 WPA3:(none):"
    "pair_ccmp group_ccmp psk sae:80 MHz\n"
    " :02\\:5A\\:00\\:AA\\:BB\\:03:a\\:b:Infra:6:2437 MHz:130 Mbit/s:40:--:(none):(none):20 MHz\n"
    " :02\\:5A\\:00\\:AA\\:BB\\:04::Infra:44:5220 MHz:270 Mbit/s:55:WPA2 802.1X:(none):pair_ccmp group_ccmp 802.1X:40 MHz\n"
)

fails = 0


def check(name, got, want):
    global fails
    ok = got == want
    fails += not ok
    print(f"{'✓' if ok else '✗'} {name}" + ("" if ok else f": erwartet {want!r}, bekommen {got!r}"))


# --- iw
iw = wifi.parse_iw(IW)
a = iw["02:5a:00:aa:bb:01"]
check("iw: SSID mit Leerzeichen und Umlaut", a.ssid, "Mein WLAN ä")
check("iw: Signal", a.signal, -54.0)
check("iw: Kanal 36 / 5 GHz", (a.channel, a.band), (36, "5"))
check("iw: 160 MHz über VHT-Segment 2", (a.width, a.center), (160, 5250))
check("iw: WPA2/WPA3", a.security, "WPA2/WPA3-Personal")
check("iw: PMF", a.pmf, "möglich")
check("iw: Wi-Fi 6", a.standard, "Wi-Fi 6")
check("iw: BSS Load", (a.stations, a.utilization), (3, 11))
check("iw: Land, Beacon", (a.country, a.beacon), ("DE", 100))
check("iw: WPS-Gerät", a.wps_device, "FRITZ!Box 7590 (AVM)")
check("iw: verbunden", a.in_use, True)
b = iw["02:5a:00:aa:bb:02"]
check("iw: verborgenes Netz", (b.hidden, b.name), (True, "(verborgen)"))
check("iw: 40 MHz unterhalb von Kanal 11", (b.width, b.center), (40, 2452))
check("iw: WPA1 + TKIP", (b.security, b.low_security), ("WPA/WPA2-Personal", False))

# --- nmcli
nm = wifi.parse_nmcli(NMCLI)
check("nmcli: drei Netze", len(nm), 3)
check("nmcli: maskierter Doppelpunkt in SSID", nm["02:5a:00:aa:bb:03"].ssid, "a:b")
check("nmcli: offenes Netz", nm["02:5a:00:aa:bb:03"].security, "Offen")
check("nmcli: Prozent → dBm", nm["02:5a:00:aa:bb:01"].signal, -57)
check("nmcli: Enterprise", nm["02:5a:00:aa:bb:04"].security, "WPA2-Enterprise")
check("nmcli: 40 MHz Mitte Kanal 46", nm["02:5a:00:aa:bb:04"].center, 5230)
check("nmcli: ohne Feld BANDWIDTH", len(wifi.parse_nmcli(
    " :02\\:5A\\:00\\:AA\\:BB\\:05:x:Infra:1:2412 MHz:54 Mbit/s:90:WPA2:(none):psk", wifi.NM_FIELDS[:-1])), 1)

# --- zusammenführen
m = wifi.merge(nm, iw)
c = m["02:5a:00:aa:bb:01"]
check("merge: echte dBm aus iw", (c.signal, c.signal_estimated), (-54.0, False))
check("merge: Datenrate aus nmcli", c.rate, "540 Mbit/s")
check("merge: Quellen", c.sources, ["nmcli", "iw"])
check("merge: alle Netze", len(m), 4)

# --- Kanäle
check("Kanal aus Frequenz", [wifi.freq_to_channel(f) for f in (2412, 2484, 5180, 5825, 5955, 5935, 7115)],
      [1, 14, 36, 165, 1, 2, 233])
check("Mitte 80 MHz (5 GHz)", [wifi.center_channel(c, "5", 80) for c in (36, 48, 100, 140, 149)], [42, 42, 106, 138, 155])
check("Mitte 160 MHz (5/6 GHz)", (wifi.center_channel(64, "5", 160), wifi.center_channel(37, "6", 160)), (50, 47))
check("Band", [wifi.band_of(f) for f in (2437, 5500, 6100, 900)], ["2.4", "5", "6", ""])
check("Umrechnung dBm ↔ %", (wifi.dbm_to_percent(-40), wifi.dbm_to_percent(-100), wifi.percent_to_dbm(50)), (100, 0, -70))
check("Lokale MAC", (wifi.is_local_mac("02:00:00:00:00:01"), wifi.is_local_mac("00:1a:4f:00:00:01")), (True, False))
check("Sicherheit iw: WEP / offen / OWE", (wifi.security_from_iw(True, [], False, []), wifi.security_from_iw(False, [], False, []),
                                           wifi.security_from_iw(False, ["OWE"], False, [])),
      ("WEP", "Offen", "OWE (Enhanced Open)"))
check("Schnittstellen aus iw dev", wifi.parse_iw_dev("phy#0\n\tInterface wlp3s0\n\t\tifindex 3\n"), ["wlp3s0"])

# --- Sammlung
store = scanner.NetworkStore()
r1 = scanner.ScanResult(dict(m), "Test")
r1.time = time.time() - 10
new, _ = store.update(r1)
check("Sammlung: neue Netze", len(new), 4)
r2 = scanner.ScanResult({k: v for k, v in m.items() if k != "02:5a:00:aa:bb:03"}, "Test")
new, changed = store.update(r2)
check("Sammlung: keine doppelten", (len(new), len(store.records)), (0, 4))
rec = store.records["02:5a:00:aa:bb:01"]
check("Sammlung: zwei Messungen", rec.count, 2)
check("Sammlung: Farben verschieden", len({r.color for r in store.records.values()}), 4)

# --- Export
from wlanscanner.export import write_csv  # noqa: E402

out = Path(tempfile.mkdtemp()) / "scan.csv"
write_csv(out, list(store.records.values()))
lines = out.read_text(encoding="utf-8-sig").splitlines()
check("CSV: Kopfzeile + 4 Netze", len(lines), 5)
check("CSV: Semikolon", lines[0].split(";")[0:2], ["SSID", "BSSID"])

# --- Demo
d = scanner.scan_once("x") if scanner.DEMO else scanner.ScanResult(scanner._demo.scan(), "Demo")
check("Demo: Netze vorhanden", len(d.nets) >= 15, True)

print()
print("Alles in Ordnung." if not fails else f"{fails} Prüfung(en) fehlgeschlagen.")
sys.exit(1 if fails else 0)
