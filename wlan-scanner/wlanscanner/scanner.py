"""Scannen im Hintergrund und die Sammlung aller gesehenen Netze mit Signalverlauf.

Quellen (ohne Root-Rechte):
  * NetworkManager (`nmcli`): stößt Scans an, liefert Sicherheit, Datenrate, verbundenes Netz
  * `iw dev <if> scan dump`: liest den Scan-Speicher des Kernels – echte dBm, Kanalbreite,
    WLAN-Standard, Auslastung, Land, WPS-Gerätename
Optional „Schnellscan“: ein kleiner Root-Helfer (einmal per pkexec freigegeben) löst alle
2 Sekunden einen Scan aus, ohne auf die Drosselung von NetworkManager zu warten.
"""

import math
import os
import random
import shutil
import subprocess
import threading
import time
from collections import deque

from . import wifi

DEMO = os.environ.get("WLANSCANNER_DEMO") == "1"
ENV = dict(os.environ, LC_ALL="C", LANG="C")


def _run(cmd, timeout=25):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=ENV)
        return p.returncode, p.stdout, p.stderr
    except (OSError, subprocess.TimeoutExpired) as exc:
        return -1, "", str(exc)


def tool(name):
    return shutil.which(name) or next((p for p in (f"/usr/sbin/{name}", f"/sbin/{name}") if os.path.exists(p)), None)


def interfaces():
    """WLAN-Schnittstellen (Name, Beschreibung)."""
    if DEMO:
        return [("wlp3s0", "wlp3s0")]
    found = []
    iw = tool("iw")
    if iw:
        rc, out, _ = _run([iw, "dev"], 5)
        if rc == 0:
            found = wifi.parse_iw_dev(out)
    nm = tool("nmcli")
    if not found and nm:
        rc, out, _ = _run([nm, "-t", "-f", "DEVICE,TYPE", "device"], 5)
        if rc == 0:
            found = [wifi.split_terse(line)[0] for line in out.splitlines() if line.endswith(":wifi")]
    if not found:
        try:
            found = sorted(d for d in os.listdir("/sys/class/net") if os.path.isdir(f"/sys/class/net/{d}/wireless"))
        except OSError:
            pass
    return [(f, f) for f in dict.fromkeys(found) if not f.startswith("p2p-")]


def backends():
    nm, iw = tool("nmcli"), tool("iw")
    return {"nmcli": nm, "iw": iw}


# ------------------------------------------------------------------ ein Scan

class ScanResult:
    def __init__(self, nets, source, error=""):
        self.nets = nets
        self.source = source
        self.error = error
        self.time = time.time()


def scan_once(iface, rescan=True):
    if DEMO:
        return ScanResult(_demo.scan(), "Demo")
    b = backends()
    nm_nets, iw_nets, errors, used = {}, {}, [], []
    if b["nmcli"]:
        fields = wifi.NM_FIELDS
        base = [b["nmcli"], "-t", "-e", "yes", "-f", ",".join(fields), "device", "wifi", "list"]
        if iface:
            base += ["ifname", iface]
        rc, out, err = _run(base + ["--rescan", "yes" if rescan else "no"])
        if rc != 0 and "BANDWIDTH" in err:            # ältere NetworkManager ohne Feld BANDWIDTH
            fields = [f for f in fields if f != "BANDWIDTH"]
            base[5] = ",".join(fields)
            rc, out, err = _run(base + ["--rescan", "yes" if rescan else "no"])
        if rc != 0 and rescan:                         # z. B. „Scanning not allowed …“ – Liste trotzdem holen
            rc, out, err = _run(base + ["--rescan", "no"])
        if rc == 0:
            nm_nets = wifi.parse_nmcli(out, fields)
            used.append("NetworkManager")
        else:
            errors.append(err.strip().splitlines()[-1] if err.strip() else "nmcli fehlgeschlagen")
    if b["iw"] and iface:
        rc, out, err = _run([b["iw"], "dev", iface, "scan", "dump"], 10)
        if rc == 0:
            iw_nets = wifi.parse_iw(out)
            # alte Einträge aus dem Kernel-Speicher (über 60 s) nicht als „gesehen“ werten
            iw_nets = {k: v for k, v in iw_nets.items() if v.age_ms is None or v.age_ms < 60000}
            used.append("iw")
        else:
            errors.append(err.strip() or "iw fehlgeschlagen")
    nets = wifi.merge(nm_nets, iw_nets)
    for n in nets.values():
        n.vendor = wifi.vendor_of(n.bssid)
    if not used:
        return ScanResult({}, "", "; ".join(errors) or "Weder nmcli noch iw gefunden")
    return ScanResult(nets, " + ".join(used), "" if nets else "; ".join(errors))


class Scanner:
    """Führt Scans in einem Hintergrund-Thread aus; das Ergebnis geht an `on_result` (im GTK-Thread)."""

    def __init__(self, on_result, idle_add):
        self.on_result = on_result
        self.idle_add = idle_add
        self.busy = False

    def scan(self, iface, rescan=True):
        if self.busy:
            return False
        self.busy = True

        def work():
            try:
                res = scan_once(iface, rescan)
            except Exception as exc:  # noqa: BLE001
                res = ScanResult({}, "", str(exc))
            self.idle_add(self._done, res)

        threading.Thread(target=work, daemon=True).start()
        return True

    def _done(self, res):
        self.busy = False
        self.on_result(res)
        return False


# ------------------------------------------------------------------ Schnellscan (Root)

class RootTrigger:
    """Startet per pkexec eine kleine Schleife, die alle `interval` Sekunden `iw scan trigger` aufruft.

    Sie endet von selbst, sobald die App die Leitung schließt (printf bekommt SIGPIPE).
    """

    SCRIPT = 'while printf "t\\n"; do "$0" dev "$1" scan trigger >/dev/null 2>&1; sleep "$2"; done'

    def __init__(self, on_stopped, idle_add):
        self.proc = None
        self.on_stopped = on_stopped
        self.idle_add = idle_add
        self.started_ok = False

    @staticmethod
    def available():
        return bool(tool("pkexec") and tool("iw")) or DEMO

    @property
    def running(self):
        return self.proc is not None

    def start(self, iface, interval=2):
        if self.proc or DEMO:
            self.started_ok = DEMO
            return
        try:
            self.proc = subprocess.Popen([tool("pkexec"), "/bin/sh", "-c", self.SCRIPT, tool("iw"), iface, str(interval)],
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL)
        except OSError:
            self.proc = None
            self.idle_add(self.on_stopped, "pkexec ließ sich nicht starten")
            return
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()

    def _reader(self, proc):
        lines = 0
        try:
            for _ in proc.stdout:
                lines += 1
                self.started_ok = True
        except (OSError, ValueError):
            pass
        rc = proc.wait()
        if self.proc is proc:            # nicht von uns beendet
            self.proc = None
            msg = "Schnellscan nicht freigegeben" if lines == 0 and rc in (126, 127) else "Schnellscan beendet"
            self.idle_add(self.on_stopped, msg)

    def stop(self):
        proc, self.proc = self.proc, None
        self.started_ok = False
        if proc:
            try:
                proc.stdout.close()      # Schleife endet beim nächsten printf
            except OSError:
                pass


# ------------------------------------------------------------------ gesammelte Netze

class Record:
    def __init__(self, net, color, now):
        self.net = net
        self.color = color
        self.first_seen = now
        self.last_seen = now
        self.history = deque(maxlen=4000)   # (Zeit, dBm)
        self.min = self.max = net.signal
        self.sum = 0.0
        self.count = 0
        self.add(net, now)

    def add(self, net, now):
        seen = now - (net.age_ms or 0) / 1000
        self.net = net
        self.last_seen = max(self.last_seen, seen)
        if self.history and self.history[-1][0] >= seen - 0.2:
            return
        self.history.append((seen, net.signal))
        self.min = min(self.min, net.signal)
        self.max = max(self.max, net.signal)
        self.sum += net.signal
        self.count += 1

    @property
    def avg(self):
        return self.sum / self.count if self.count else self.net.signal

    def age(self, now=None):
        return (now or time.time()) - self.last_seen

    def to_dict(self):
        d = self.net.to_dict()
        d.update(first_seen=self.first_seen, last_seen=self.last_seen, signal_min=self.min,
                 signal_max=self.max, signal_avg=round(self.avg, 1),
                 history=[(round(t, 1), s) for t, s in self.history])
        return d


class NetworkStore:
    def __init__(self, n_colors=12):
        self.records = {}
        self.n_colors = n_colors
        self._next_color = 0

    def update(self, res):
        """Scan-Ergebnis übernehmen; gibt (neue, geänderte) BSSIDs zurück."""
        new, changed = [], []
        now = res.time
        for b, net in res.nets.items():
            rec = self.records.get(b)
            if rec is None:
                self.records[b] = Record(net, self._next_color % self.n_colors, now)
                self._next_color += 1
                new.append(b)
            else:
                rec.add(net, now)
                changed.append(b)
        # „verbunden“ nur beim aktuell verbundenen Netz
        if res.nets:
            for b, rec in self.records.items():
                if b not in res.nets and rec.net.in_use:
                    rec.net.in_use = False
                    changed.append(b)
        return new, changed

    def clear(self):
        self.records.clear()
        self._next_color = 0


# ------------------------------------------------------------------ Demo-Daten

class _Demo:
    """Erfundene Netze für Screenshots und Tests (keine echten Adressen)."""

    NETS = [
        # ssid, bssid, freq, width, dbm, security, standard, vendor, wps, stations, util
        ("FRITZ!Box 7590 KL", "02:5a:00:10:20:01", 5180, 80, -48, "WPA2/WPA3-Personal", "Wi-Fi 6", "AVM GmbH", "FRITZ!Box 7590 AX", 6, 18),
        ("FRITZ!Box 7590 KL", "02:5a:00:10:20:02", 2437, 20, -44, "WPA2/WPA3-Personal", "Wi-Fi 6", "AVM GmbH", "FRITZ!Box 7590 AX", 3, 34),
        ("Vodafone-7C2A", "02:5a:00:11:30:01", 2412, 20, -71, "WPA2-Personal", "Wi-Fi 5", "Sagemcom", "", 2, 41),
        ("Vodafone-7C2A", "02:5a:00:11:30:02", 5500, 80, -78, "WPA2-Personal", "Wi-Fi 5", "Sagemcom", "", 1, 9),
        ("o2-WLAN48", "02:5a:00:12:40:01", 2462, 40, -66, "WPA2-Personal", "Wi-Fi 4", "Zyxel", "", None, None),
        ("MagentaWLAN-Q7RP", "02:5a:00:13:50:01", 5260, 80, -74, "WPA2/WPA3-Personal", "Wi-Fi 6", "Arcadyan", "Speedport Smart 4", 4, 22),
        ("MagentaWLAN-Q7RP", "02:5a:00:13:50:02", 2412, 20, -69, "WPA2/WPA3-Personal", "Wi-Fi 6", "Arcadyan", "Speedport Smart 4", 2, 47),
        ("Telekom_FON", "02:5a:00:13:50:03", 2412, 20, -70, "Offen", "Wi-Fi 6", "Arcadyan", "", 0, 47),
        ("Gäste-WLAN", "02:5a:00:10:20:03", 2437, 20, -45, "WPA2-Personal", "Wi-Fi 6", "AVM GmbH", "", 1, 34),
        ("Leitungsnetz 3", "02:5a:00:14:60:01", 5745, 80, -82, "WPA3-Personal", "Wi-Fi 6", "TP-Link", "", None, None),
        ("Hausverwaltung", "02:5a:00:15:70:01", 2462, 20, -84, "WPA2-Enterprise", "Wi-Fi 5", "Ubiquiti", "", 7, 30),
        ("DIRECT-4F-HP OfficeJet", "02:5a:00:16:80:01", 2437, 20, -76, "WPA2-Personal", "Wi-Fi 4", "Hewlett Packard", "HP OfficeJet Pro", None, None),
        ("", "02:5a:00:17:90:01", 2462, 20, -80, "WPA2-Personal", "Wi-Fi 4", "Lokale Adresse", "", None, None),
        ("Café Linde", "02:5a:00:18:a0:01", 2412, 20, -88, "Offen", "Wi-Fi 4", "Netgear", "", None, None),
        ("FRITZ!Repeater 6000", "02:5a:00:10:20:04", 5955, 160, -63, "WPA3-Personal", "Wi-Fi 6E", "AVM GmbH", "FRITZ!Repeater 6000", 2, 5),
        ("WLAN-Altbau", "02:5a:00:19:b0:01", 2472, 20, -86, "WEP", "802.11b/g", "D-Link", "", None, None),
        ("Lindenhof-5G", "02:5a:00:1a:c0:01", 5580, 40, -80, "WPA2-Personal", "Wi-Fi 5", "ASUSTek", "", None, None),
        ("Mesh-Netz", "02:5a:00:1b:d0:01", 5220, 40, -77, "WPA2/WPA3-Personal", "Wi-Fi 6", "Google", "", 3, 12),
    ]

    def __init__(self):
        self.t = 0
        self.rng = random.Random(7)

    def scan(self):
        self.t += 1
        out = {}
        for i, (ssid, bssid, freq, width, dbm, sec, std, vendor, wps, st, ut) in enumerate(self.NETS):
            if ssid == "Café Linde" and (self.t // 6) % 2:
                continue                  # taucht auf und verschwindet
            n = wifi.Network(bssid=bssid, ssid=ssid, hidden=not ssid, freq=freq, width=width,
                             security=sec, standard=std, vendor=vendor, wps=bool(wps), wps_device=wps,
                             stations=st, utilization=ut, country="DE", beacon=100,
                             in_use=(i == 0), sources=["Demo"])
            n.signal = round(dbm + 3 * math.sin(self.t / 3 + i) + self.rng.uniform(-1.5, 1.5))
            n.auth = {"WPA2/WPA3-Personal": "PSK SAE", "WPA3-Personal": "SAE", "WPA2-Enterprise": "IEEE 802.1X",
                      "WPA2-Personal": "PSK"}.get(sec, "")
            n.ciphers = "CCMP" if n.auth else ""
            n.pmf = "erforderlich" if "WPA3" in sec else ""
            n.rate = {"Wi-Fi 6": "1201 Mbit/s", "Wi-Fi 6E": "2402 Mbit/s", "Wi-Fi 5": "866 Mbit/s"}.get(std, "130 Mbit/s")
            wifi.fill_geometry(n)
            out[bssid] = n
        return out


_demo = _Demo()


def demo_backfill(store, minutes=3, step=5):
    """Für Screenshots: einen Signalverlauf der letzten Minuten vortäuschen."""
    now = time.time()
    t0 = now - minutes * 60
    for k in range(int(minutes * 60 / step)):
        res = ScanResult(_demo.scan(), "Demo")
        res.time = t0 + k * step
        store.update(res)
