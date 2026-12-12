"""Demo-Backend mit realistischen Beispieldaten (FRITZ!Box 6690 Cable).

Hat dieselbe Schnittstelle wie fritzbox.FritzBox, damit sich die App
ohne echte Box ausprobieren lässt:  fritzinfo --demo
"""

import math
import random
import time
from datetime import datetime, timedelta

from . import dnsproviders
from .fritzbox import parse_docsis, guess_category


class DemoBox:
    host = "demo"
    user = "demo"

    def __init__(self):
        self.raw = {}
        self._t0 = time.time() - 3 * 86400 - 4 * 3600 - 17 * 60
        self._rx_total = 48_300_000_000
        self._tx_total = 3_900_000_000
        self._last = time.monotonic()
        rnd = random.Random(42)
        self._rnd = rnd

    def connect(self):
        return "FRITZ!Box 6690 Cable (Demo)"

    def get_connection(self):
        up = int(time.time() - self._t0)
        conn = {
            "model": "FRITZ!Box 6690 Cable", "firmware": "8.03", "hardware": "236",
            "serial": "DEMO-1234567890", "box_uptime": up + 7200,
            "access_type": "X_AVM-DE_Cable", "physical_status": "Up",
            "max_down": 1_000_000_000, "max_up": 50_000_000,
            "status": "Connected", "uptime": up, "last_error": "ERROR_NONE",
            "ipv4": "203.0.113.42", "ipv6": "2001:db8:1234:5600::1",
            "ipv6_prefix": "2001:db8:1234:5600::/56",
            "dns4": ["198.51.100.53", "198.51.100.54"], "dns6": ["2001:db8:ff00::53"],
            "ipv4_mode": "public",
            "dns": {
                "servers": [
                    {"addr": "1.1.1.1", "version": 4, "dot": True, "state": "1", "domains": ""},
                    {"addr": "9.9.9.9", "version": 4, "dot": True, "state": "1", "domains": ""},
                    {"addr": "2606:4700:4700::1111", "version": 6, "dot": True, "state": "best", "domains": "",
                     "best": True},
                    {"addr": "2620:fe::fe", "version": 6, "dot": True, "state": "1", "domains": ""},
                ],
                "dot_enabled": True, "dot_names": ["one.one.one.one", "dns.quad9.net"],
                "dot_strict": True, "dot_fallback": False,
                "configured": ["1.1.1.1", "9.9.9.9", "2606:4700:4700::1111", "2620:fe::fe"],
            },
        }
        dnsproviders.annotate(conn["dns"]["servers"], use_ptr=False)
        return conn

    def get_external(self):
        return {"time": datetime.now(), "service": "ipify.org", "errors": {},
                "ipv4": "203.0.113.42", "ipv6": "2001:db8:1234:5600:83bf:489a:6333:5f50"}

    def get_rates(self):
        t = time.time()
        now = time.monotonic()
        dt = now - self._last
        self._last = now
        base = 9e6 + 6e6 * math.sin(t / 23) + self._rnd.random() * 4e6
        if int(t / 40) % 3 == 0:
            base += 60e6 * abs(math.sin(t / 7))  # gelegentlicher Download
        rx = max(base, 0.2e6)
        tx = max(0.6e6 + 0.5e6 * math.sin(t / 11) + self._rnd.random() * 0.6e6, 0.05e6)
        self._rx_total += int(rx * dt)
        self._tx_total += int(tx * dt)
        return {"rx_rate": rx, "tx_rate": tx, "rx_total": self._rx_total, "tx_total": self._tx_total}

    def get_docsis(self):
        r = random.Random(7)
        ds30 = []
        for i in range(32):
            freq = 114 + i * 8
            pw = round(3.5 + 4 * math.sin(i / 5) + r.uniform(-1, 1), 1)
            if i == 27:
                pw = 15.8
            ds30.append({"channelID": i + 1, "frequency": str(freq), "modulation": "256QAM",
                         "powerLevel": str(pw), "mse": str(round(-37 + r.uniform(-1.5, 1.5), 1)),
                         "latency": "0.32", "corrErrors": r.randint(0, 4000),
                         "nonCorrErrors": 0 if i != 27 else 1284})
        ds31 = [{"channelID": 33, "frequency": "751 - 942", "modulation": "4096QAM",
                 "powerLevel": "6.2", "mer": "41.0", "plc": "758", "fft": "4K",
                 "latency": "0", "corrErrors": 912345, "nonCorrErrors": 12}]
        us30 = [{"channelID": n, "frequency": str(f), "modulation": "64QAM",
                 "multiplex": "ATDMA", "powerLevel": str(p)}
                for n, f, p in ((1, 51.0, 44.5), (2, 44.6, 44.0), (3, 37.0, 43.8), (4, 30.6, 43.0))]
        us31 = [{"channelID": 9, "frequency": "29.8 - 64.8", "modulation": "1024QAM",
                 "powerLevel": "39.8", "fft": "2K", "multiplex": ""}]
        js = {"data": {"channelDs": {"docsis30": ds30, "docsis31": ds31},
                       "channelUs": {"docsis30": us30, "docsis31": us31}}}
        self.raw["DOCSIS"] = js
        return parse_docsis(js["data"])

    def get_hosts(self):
        hosts = [
            ("andy-workstation", "192.168.178.20", "lan", True, 2, 1000, None),
            ("pve-node1", "192.168.178.5", "lan", True, 1, 2500, None),
            ("synology-nas", "192.168.178.6", "lan", True, 3, 1000, None),
            ("LG-OLED-TV", "192.168.178.40", "lan", True, 4, 100, None),
            ("drucker-brother", "192.168.178.30", "lan", False, None, None, None),
            ("fritz.repeater", "192.168.178.3", "lan", True, 4, 1000, None),
            ("iPhone-Andy", "192.168.178.51", "wlan", True, None, None, (78, 1201, "ax", "5 GHz")),
            ("Galaxy-Tab", "192.168.178.52", "wlan", True, None, None, (54, 573, "ac", "5 GHz")),
            ("ThinkPad-X1", "192.168.178.53", "wlan", True, None, None, (88, 2402, "ax", "5 GHz")),
            ("tapo-c220", "192.168.178.60", "wlan", True, None, None, (61, 72, "n", "2,4 GHz")),
            ("LSC-LED-Strip", "192.168.178.61", "wlan", True, None, None, (46, 65, "n", "2,4 GHz")),
            ("wiz-lampe-flur", "192.168.178.62", "wlan", True, None, None, (35, 58, "n", "2,4 GHz")),
            ("Xiaomi-Fan", "192.168.178.63", "wlan", False, None, None, None),
            ("Gast-Handy", "192.168.179.20", "wlan", True, None, None, (70, 433, "ac", "5 GHz")),
        ]
        out = []
        for i, (name, ip, kind, active, port, speed, w) in enumerate(hosts):
            d = {"name": name, "ip": ip, "mac": f"3C:A6:2F:{i:02X}:1E:{(i * 37) % 256:02X}",
                 "active": active, "kind": kind, "iface": "802.11" if kind == "wlan" else "Ethernet",
                 "port": port, "speed": speed, "guest": ip.startswith("192.168.179"),
                 "wan_access": "granted", "update": name == "fritz.repeater", "source": "DHCP"}
            if w:
                d.update({"signal": w[0], "wlan_speed": w[1], "standard": w[2], "band": w[3],
                          "ssid": "FRITZ!Box Gast" if d["guest"] else "Andys WLAN"})
            out.append(d)
        wlans = [
            {"index": 1, "ssid": "Andys WLAN", "band": "2,4 GHz", "enabled": True, "status": "Up",
             "channel": "6", "standard": "ax", "clients": 3},
            {"index": 2, "ssid": "Andys WLAN", "band": "5 GHz", "enabled": True, "status": "Up",
             "channel": "36", "standard": "ax", "clients": 3},
            {"index": 3, "ssid": "FRITZ!Box Gast", "band": "2,4 + 5 GHz", "enabled": True,
             "status": "Up", "channel": "36", "standard": "ax", "clients": 1},
        ]
        return {"hosts": out, "wlans": wlans}

    def get_events(self):
        now = datetime.now().replace(microsecond=0)
        msgs = [
            ("net", "Internetverbindung (IPv6) wurde erfolgreich hergestellt. Präfix: 2001:db8:1234:5600::/56"),
            ("net", "Internetverbindung wurde erfolgreich hergestellt. IP-Adresse: 203.0.113.42"),
            ("net", "Kabel-Modem: DOCSIS-Ranging erfolgreich abgeschlossen."),
            ("wlan", "WLAN-Gerät angemeldet (5 GHz), 1201 Mbit/s, iPhone-Andy, IP 192.168.178.51, MAC 3C:A6:2F:06:1E:DE."),
            ("wlan", "WLAN-Gerät hat sich abgemeldet (2,4 GHz), Xiaomi-Fan, IP 192.168.178.63."),
            ("sys", "Anmeldung der Benutzerin/des Benutzers andy an der FRITZ!Box-Benutzeroberfläche von IP-Adresse 192.168.178.20."),
            ("sys", "Zeitserver 0.europe.pool.ntp.org erfolgreich synchronisiert."),
            ("fon", "Internetrufnummer 030123456 wurde erfolgreich registriert."),
            ("net", "Die Kabelverbindung wurde neu synchronisiert (Upstream 50 Mbit/s, Downstream 1000 Mbit/s)."),
            ("wlan", "WLAN-Autokanal: Kanal 36 (5 GHz) ausgewählt."),
            ("usb", "USB-Gerät „Speicherstick 32 GB“ wurde angeschlossen."),
            ("sys", "FRITZ!Box-Update auf FRITZ!OS 8.03 erfolgreich."),
        ]
        out = []
        for i in range(60):
            g, m = msgs[(i * 7) % len(msgs)]
            dt = now - timedelta(minutes=i * 47 + (i % 5) * 3)
            out.append({"dt": dt, "date": dt.strftime("%d.%m.%y"), "time": dt.strftime("%H:%M:%S"),
                        "text": m, "group": g,
                        "category": {"net": "Internet", "wlan": "WLAN", "sys": "System",
                                     "fon": "Telefonie", "usb": "USB"}.get(g, guess_category(m)),
                        "code": str(100 + i)})
        return out

    def get_system(self):
        r = random.Random(3)
        n = 96
        temp = [round(58 + 6 * math.sin(i / 12) + r.uniform(-1.5, 1.5)) for i in range(n)]
        cpu = [max(2, round(14 + 10 * math.sin(i / 7) + r.uniform(-5, 12))) for i in range(n)]
        used = [round(38 + 3 * math.sin(i / 20) + r.uniform(-1, 1)) for i in range(n)]
        cache = [round(29 + 2 * math.cos(i / 15) + r.uniform(-1, 1)) for i in range(n)]
        free = [max(0, 100 - a - b) for a, b in zip(used, cache)]
        G = 1_000_000_000
        return {"temp": temp, "cpu": cpu, "freq": [1500], "interval": 900,
                "ram_used": used, "ram_cache": cache, "ram_free": free,
                "storage": [{"name": "Interner Speicher", "type": "FRITZ!Box", "total": int(0.45 * G),
                             "used": int(0.12 * G), "free": int(0.33 * G)},
                            {"name": "SanDisk Ultra", "type": "USB 3.0 · ext4", "total": 64 * G,
                             "used": int(51.8 * G), "free": int(12.2 * G)}]}

    def get_usage(self):
        G = 1_000_000_000
        rows = [
            ("Today", "Heute", 31.2 * G, 2.4 * G, 870, 1),
            ("Yesterday", "Gestern", 58.9 * G, 4.8 * G, 1440, 0),
            ("ThisWeek", "Aktuelle Woche", 241.5 * G, 19.7 * G, 6630, 1),
            ("ThisMonth", "Aktueller Monat", 612.3 * G, 51.0 * G, 15390, 2),
            ("LastMonth", "Vormonat", 1487.0 * G, 122.6 * G, 44640, 3),
        ]
        return {"periods": [{"key": k, "label": l, "rx": int(rx), "tx": int(tx),
                             "online": o, "connections": c} for k, l, rx, tx, o, c in rows]}
