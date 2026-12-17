"""WLAN-Grundlagen ohne GTK: Netz-Datensatz, Kanalrechnung, Sicherheit, Herstellersuche und die Parser
für die Ausgaben von `nmcli` und `iw … scan dump`.
"""

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

# ------------------------------------------------------------------ Datensatz


@dataclass
class Network:
    bssid: str
    ssid: str = ""
    hidden: bool = False
    mode: str = "Infrastruktur"
    freq: int = 0                 # MHz, Primärkanal
    channel: int = 0
    band: str = ""                # "2.4", "5", "6"
    width: int = 20               # MHz
    center: int = 0               # Mittenfrequenz in MHz (bei 40/80/160 MHz)
    signal: float = -100.0        # dBm
    signal_estimated: bool = False  # nur aus nmcli-Prozent umgerechnet
    security: str = ""            # Zusammenfassung, z. B. „WPA2/WPA3-Personal“
    auth: str = ""                # z. B. „PSK SAE“
    ciphers: str = ""             # z. B. „CCMP“
    pmf: str = ""                 # Schutz der Management-Frames
    standard: str = ""            # „Wi-Fi 6“ …
    rate: str = ""                # Max. Datenrate laut NetworkManager
    stations: int | None = None   # BSS Load
    utilization: int | None = None  # Kanalauslastung in %
    country: str = ""
    beacon: int | None = None     # Beacon-Intervall in TU
    wps: bool = False
    wps_device: str = ""
    vendor: str = ""
    in_use: bool = False
    age_ms: int | None = None     # wie lange das letzte Beacon her ist (iw)
    sources: list = field(default_factory=list)

    @property
    def name(self):
        return self.ssid if self.ssid and not self.hidden else "(verborgen)"

    @property
    def low_security(self):
        s = self.security
        return s.startswith("Offen") or s.startswith("WEP") or s == "WPA" or "TKIP" in self.ciphers and "CCMP" not in self.ciphers

    def span(self):
        """Belegter Frequenzbereich (von, bis) in MHz."""
        c = self.center or self.freq
        return c - self.width / 2, c + self.width / 2

    def to_dict(self):
        return asdict(self)


# ------------------------------------------------------------------ Kanäle

BANDS = {"2.4": "2,4 GHz", "5": "5 GHz", "6": "6 GHz"}
BAND_RANGES = {"2.4": (2400, 2495), "5": (5150, 5895), "6": (5925, 7125)}
DFS_5GHZ = (5250, 5730)   # Kanäle 52–144 brauchen DFS (Radar-Erkennung)


def band_of(freq):
    if 2400 <= freq < 2500:
        return "2.4"
    if 5150 <= freq < 5925:
        return "5"
    if 5925 <= freq <= 7125:
        return "6"
    return ""


def freq_to_channel(freq):
    freq = int(round(freq))
    if freq == 2484:
        return 14
    if 2400 <= freq < 2484:
        return (freq - 2407) // 5
    if freq == 5935:
        return 2
    if 5925 < freq <= 7125:
        return (freq - 5950) // 5
    if 4900 <= freq < 5925:
        return (freq - 5000) // 5
    return 0


def channel_to_freq(ch, band):
    if band == "2.4":
        return 2484 if ch == 14 else 2407 + 5 * ch
    if band == "5":
        return 5000 + 5 * ch
    if band == "6":
        return 5935 if ch == 2 else 5950 + 5 * ch
    return 0


def center_channel(ch, band, width, above=None):
    """Kanalnummer der Mitte eines breiten Kanals nach den üblichen Blöcken."""
    if width <= 20:
        return ch
    if band == "2.4":
        if above is None:
            above = ch <= 7
        return ch + 2 if above else ch - 2
    if band == "5":
        base = 149 if ch >= 149 else 36
        size = width // 5            # 40 → 8, 80 → 16, 160 → 32 Kanalnummern
        return base + ((ch - base) // size) * size + size // 2 - 2
    if band == "6":
        size = width // 5
        return 1 + ((ch - 1) // size) * size + size // 2 - 2
    return ch


def fill_geometry(n, above=None):
    """Kanal, Band und Mittenfrequenz aus Frequenz und Breite ergänzen."""
    n.band = band_of(n.freq)
    n.channel = freq_to_channel(n.freq)
    if not n.center:
        cc = center_channel(n.channel, n.band, n.width, above)
        n.center = channel_to_freq(cc, n.band) if cc else n.freq


# ------------------------------------------------------------------ Signal

def percent_to_dbm(pct):
    """Umkehrung von NetworkManagers Umrechnung (−100 dBm = 0 %, −40 dBm = 100 %)."""
    return round(-40 - (100 - max(0, min(100, pct))) * 0.6)


def dbm_to_percent(dbm):
    return int(max(0, min(100, 100 - abs(max(-100, min(-40, dbm)) + 40) * 100 / 60)))


def quality_text(dbm):
    if dbm >= -55:
        return "sehr gut"
    if dbm >= -67:
        return "gut"
    if dbm >= -75:
        return "mäßig"
    if dbm >= -85:
        return "schwach"
    return "sehr schwach"


# ------------------------------------------------------------------ Sicherheit

def security_from_iw(privacy, rsn_auth, wpa1, ciphers):
    auth = set(a.upper() for a in rsn_auth)
    has = lambda *names: any(any(x in a for x in names) for a in auth)  # noqa: E731
    if has("802.1X", "SUITE-B", "EAP"):
        return "WPA3-Enterprise" if has("SUITE-B", "SHA-384") else ("WPA/WPA2-Enterprise" if wpa1 else "WPA2-Enterprise")
    if has("SAE") and has("PSK"):
        return "WPA2/WPA3-Personal"
    if has("SAE"):
        return "WPA3-Personal"
    if has("PSK"):
        return "WPA/WPA2-Personal" if wpa1 else "WPA2-Personal"
    if has("OWE"):
        return "OWE (Enhanced Open)"
    if wpa1:
        return "WPA"
    if privacy:
        return "WEP"
    return "Offen"


def security_from_nmcli(sec, rsn_flags, wpa_flags):
    sec = (sec or "").strip()
    flags = f"{rsn_flags} {wpa_flags}".lower()
    if sec in ("", "--"):
        return "OWE (Enhanced Open)" if "owe" in flags else "Offen"
    words = sec.split()
    if "802.1X" in words:
        return "WPA3-Enterprise" if "WPA3" in words and "WPA2" not in words else "WPA2-Enterprise"
    if "WPA3" in words and "WPA2" in words:
        return "WPA2/WPA3-Personal"
    if "WPA3" in words:
        return "WPA3-Personal"
    if "WPA2" in words:
        return "WPA/WPA2-Personal" if "WPA1" in words else "WPA2-Personal"
    if "WPA1" in words:
        return "WPA"
    if "WEP" in words:
        return "WEP"
    if "OWE" in words:
        return "OWE (Enhanced Open)"
    return sec


def _nm_flag_parts(flags):
    f = flags.lower().split()
    auth = [name for key, name in (("psk", "PSK"), ("sae", "SAE"), ("802.1x", "802.1X"), ("owe", "OWE")) if key in f]
    ciph = sorted({x.split("_", 1)[1].upper() for x in f if x.startswith(("pair_",)) and "_" in x})
    return auth, ciph


# ------------------------------------------------------------------ Hersteller (OUI)

OUI_FILES = ("/usr/share/hwdata/oui.txt", "/usr/share/ieee-data/oui.txt", "/usr/share/misc/oui.txt",
             "/usr/share/wireshark/manuf", "/usr/share/nmap/nmap-mac-prefixes")
_oui = None


def _load_oui():
    global _oui
    _oui = {}
    for path in OUI_FILES:
        p = Path(path)
        if not p.exists():
            continue
        try:
            with p.open(encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    if "(hex)" in line:          # IEEE: "00-1A-4F   (hex)\t\tAVM GmbH"
                        pre, _, name = line.partition("(hex)")
                        key = pre.strip().replace("-", "").upper()
                    elif path.endswith("manuf") and not line.startswith("#"):
                        parts = line.rstrip("\n").split("\t")
                        if len(parts) < 2 or "/" in parts[0]:
                            continue
                        key = parts[0].replace(":", "").upper()
                        name = parts[2] if len(parts) > 2 else parts[1]
                    elif path.endswith("prefixes") and not line.startswith("#"):
                        key, _, name = line.strip().partition(" ")
                        key = key.upper()
                    else:
                        continue
                    if len(key) == 6 and key not in _oui:
                        _oui[key] = name.strip()
        except OSError:
            continue
        if _oui:
            break
    return _oui


def is_local_mac(bssid):
    try:
        return bool(int(bssid.split(":")[0], 16) & 0x02)
    except (ValueError, IndexError):
        return False


def vendor_of(bssid):
    if _oui is None:
        _load_oui()
    key = bssid.replace(":", "").upper()[:6]
    if key in _oui:
        return _oui[key]
    if is_local_mac(bssid):
        return "Lokale Adresse"
    return ""


def oui_available():
    if _oui is None:
        _load_oui()
    return bool(_oui)


# ------------------------------------------------------------------ nmcli

NM_FIELDS = ["IN-USE", "BSSID", "SSID", "MODE", "CHAN", "FREQ", "RATE", "SIGNAL", "SECURITY",
             "WPA-FLAGS", "RSN-FLAGS", "BANDWIDTH"]


def split_terse(line):
    """Eine Zeile aus `nmcli -t -e yes` an nicht maskierten Doppelpunkten trennen."""
    out, cur, esc = [], [], False
    for ch in line:
        if esc:
            cur.append(ch)
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return out


def _int(s, default=0):
    m = re.search(r"-?\d+", s or "")
    return int(m.group()) if m else default


def parse_nmcli(text, fields=NM_FIELDS):
    nets = {}
    for line in text.splitlines():
        if not line.strip():
            continue
        vals = split_terse(line)
        if len(vals) < len(fields):
            continue
        row = dict(zip(fields, vals))
        bssid = row["BSSID"].lower()
        if not re.fullmatch(r"[0-9a-f]{2}(:[0-9a-f]{2}){5}", bssid):
            continue
        n = Network(bssid=bssid)
        n.ssid = row["SSID"]
        n.hidden = not n.ssid
        n.mode = {"Infra": "Infrastruktur", "Ad-Hoc": "Ad-hoc", "Mesh": "Mesh"}.get(row["MODE"], row["MODE"])
        n.freq = _int(row["FREQ"])
        n.width = _int(row.get("BANDWIDTH", ""), 20) or 20
        pct = _int(row["SIGNAL"])
        n.signal = percent_to_dbm(pct)
        n.signal_estimated = True
        n.security = security_from_nmcli(row["SECURITY"], row["RSN-FLAGS"], row["WPA-FLAGS"])
        auth, ciph = _nm_flag_parts(row["RSN-FLAGS"] + " " + row["WPA-FLAGS"])
        n.auth = " ".join(auth)
        n.ciphers = " ".join(ciph)
        n.rate = row["RATE"].replace("Mbit/s", "Mbit/s").strip()
        n.in_use = row["IN-USE"].strip() == "*"
        n.sources = ["nmcli"]
        fill_geometry(n)
        # bei mehreren Einträgen (z. B. Sicherheitsvarianten) den stärksten behalten
        if bssid not in nets or n.signal > nets[bssid].signal or n.in_use:
            nets[bssid] = n
    return nets


# ------------------------------------------------------------------ iw scan dump

def decode_iw_ssid(raw):
    data = bytearray()
    i = 0
    while i < len(raw):
        if raw[i] == "\\" and raw[i + 1:i + 2] == "x" and i + 3 < len(raw) + 1:
            try:
                data.append(int(raw[i + 2:i + 4], 16))
                i += 4
                continue
            except ValueError:
                pass
        data.extend(raw[i].encode())
        i += 1
    return bytes(data).decode("utf-8", errors="replace")


def parse_iw(text):
    """Ausgabe von `iw dev <if> scan dump` (oder `scan`) in Network-Objekte zerlegen."""
    nets = {}
    blocks = re.split(r"^BSS ", text, flags=re.M)
    for block in blocks[1:]:
        head, _, body = block.partition("\n")
        m = re.match(r"([0-9a-fA-F:]{17})", head)
        if not m:
            continue
        n = Network(bssid=m.group(1).lower(), signal_estimated=False)
        n.in_use = "associated" in head
        n.sources = ["iw"]
        lines = body.splitlines()
        section = ""
        privacy = False
        wpa1 = False
        rsn_auth, rsn_ciph = [], []
        ht_offset = None
        ht_width_any = False
        vht_width = None
        vht_seg1 = vht_seg2 = 0
        he6_width = he6_center = None
        has = set()
        ssid_seen = False
        wps = {}
        for raw in lines:
            line = raw.strip()
            indent = len(raw) - len(raw.lstrip("\t"))
            key, _, val = line.partition(":")
            key_l = key.strip().lower().lstrip("* ").strip()
            val = val.strip()
            if indent <= 1 and line:
                section = key_l
            if indent <= 1:
                if key_l == "freq":
                    n.freq = int(round(float(val.split()[0])))
                elif key_l == "signal":
                    try:
                        n.signal = float(val.split()[0])
                    except ValueError:
                        pass
                elif key_l == "last seen" and val.endswith("ms ago"):
                    n.age_ms = _int(val)
                elif key_l == "beacon interval":
                    n.beacon = _int(val)
                elif key_l == "capability":
                    privacy = "Privacy" in val
                    if "IBSS" in val:
                        n.mode = "Ad-hoc"
                elif key_l == "ssid" and not ssid_seen:
                    ssid_seen = True
                    raw_ssid = raw.split("SSID:", 1)[1].lstrip(" ") if "SSID:" in raw else ""
                    n.ssid = decode_iw_ssid(raw_ssid)
                    n.hidden = not n.ssid.strip("\x00")
                    if n.hidden:
                        n.ssid = ""
                elif key_l == "mesh id":
                    n.mode = "Mesh"
                elif key_l == "country":
                    n.country = val.split()[0] if val else ""
                elif key_l == "wpa":
                    wpa1 = True
                elif key_l.startswith("ht capabilities") or key_l.startswith("ht operation"):
                    has.add("ht")
                elif key_l.startswith("vht capabilities") or key_l.startswith("vht operation"):
                    has.add("vht")
                elif key_l.startswith("he capabilities") or key_l.startswith("he operation"):
                    has.add("he")
                elif key_l.startswith("eht capabilities") or key_l.startswith("eht operation"):
                    has.add("eht")
                elif key_l == "wps":
                    n.wps = True
                if section == "rsn" and "authentication suites" in line.lower():
                    rsn_auth = val.split()
            # verschachtelte Zeilen der aktuellen Sektion (auch RSN steht oft in der Kopfzeile)
            low = line.lower()
            if section in ("rsn", "wpa"):
                if "authentication suites" in low:
                    rsn_auth = line.split(":", 1)[1].split()
                elif "pairwise ciphers" in low:
                    rsn_ciph = line.split(":", 1)[1].split()
                elif low.lstrip("* ").startswith("capabilities"):
                    if "MFP-required" in line:
                        n.pmf = "erforderlich"
                    elif "MFP-capable" in line:
                        n.pmf = "möglich"
            elif section == "bss load":
                if "station count" in low:
                    n.stations = _int(line.split(":", 1)[1])
                elif "channel utilisation" in low or "channel utilization" in low:
                    m2 = re.search(r"(\d+)\s*/\s*255", line)
                    if m2:
                        n.utilization = round(int(m2.group(1)) * 100 / 255)
            elif section == "ht operation":
                if "secondary channel offset" in low:
                    ht_offset = "above" if "above" in low else ("below" if "below" in low else None)
                elif "sta channel width" in low:
                    ht_width_any = "any" in low
            elif section == "vht operation":
                if "channel width" in low:
                    vht_width = _int(line.split(":", 1)[1])
                elif "center freq segment 1" in low:
                    vht_seg1 = _int(line.split(":", 1)[1])
                elif "center freq segment 2" in low:
                    vht_seg2 = _int(line.split(":", 1)[1])
            elif section.startswith("he operation") or section.startswith("eht operation"):
                if "channel width" in low:
                    mw = re.search(r"(\d+)\s*mhz", low)
                    if mw:
                        he6_width = int(mw.group(1))
                    else:
                        code = _int(line.split(":", 1)[1], -1)
                        he6_width = {0: 20, 1: 40, 2: 80, 3: 160, 4: 320}.get(code, he6_width)
                elif "center frequency segment 0" in low or "center freq segment 0" in low:
                    he6_center = _int(line.split(":", 1)[1]) or he6_center
                elif ("center frequency segment 1" in low or "center freq segment 1" in low) \
                        and _int(line.split(":", 1)[1]) and he6_width and he6_width >= 160:
                    he6_center = _int(line.split(":", 1)[1])
            elif section == "wps":
                for wk in ("manufacturer", "model", "device name", "model number"):
                    if low.lstrip("* ").startswith(wk + ":"):
                        wps[wk] = line.split(":", 1)[1].strip()

        n.band = band_of(n.freq)
        n.channel = freq_to_channel(n.freq)
        # Kanalbreite und Mitte
        width, center_ch = 20, None
        if ht_offset and ht_width_any:
            width = 40
        if vht_width == 1:
            width, center_ch = 80, vht_seg1
            if vht_seg2 and abs(vht_seg2 - vht_seg1) == 8:
                width, center_ch = 160, vht_seg2
            elif vht_seg2:
                width = 160          # 80+80: als 160 MHz zählen
        elif vht_width in (2, 3):
            width, center_ch = 160, vht_seg1
        if n.band == "6" and he6_width:
            width = he6_width
            center_ch = he6_center or None
        n.width = width
        if center_ch:
            n.center = channel_to_freq(center_ch, n.band)
        fill_geometry(n, above=(ht_offset == "above") if ht_offset else None)

        if "eht" in has:
            n.standard = "Wi-Fi 7"
        elif "he" in has:
            n.standard = "Wi-Fi 6E" if n.band == "6" else "Wi-Fi 6"
        elif "vht" in has:
            n.standard = "Wi-Fi 5"
        elif "ht" in has:
            n.standard = "Wi-Fi 4"
        elif n.freq:
            n.standard = "802.11a" if n.band == "5" else "802.11b/g"
        n.auth = " ".join(rsn_auth)
        n.ciphers = " ".join(rsn_ciph)
        n.security = security_from_iw(privacy, rsn_auth, wpa1, rsn_ciph)
        if wps:
            dev = wps.get("device name") or wps.get("model", "")
            man = wps.get("manufacturer", "")
            n.wps_device = f"{dev} ({man})" if dev and man and man.lower() not in dev.lower() else (dev or man)
        nets[n.bssid] = n
    return nets


def merge(nm, iw):
    """nmcli- und iw-Ergebnisse zusammenführen; iw liefert echte dBm und mehr Details."""
    out = dict(nm)
    for b, x in iw.items():
        base = out.get(b)
        if base is None:
            out[b] = x
            continue
        merged = Network(**{**base.to_dict()})
        for name in ("signal", "freq", "channel", "band", "width", "center", "standard", "stations",
                     "utilization", "country", "beacon", "wps", "wps_device", "age_ms", "pmf"):
            setattr(merged, name, getattr(x, name))
        merged.signal_estimated = False
        if not merged.ssid and x.ssid:
            merged.ssid, merged.hidden = x.ssid, x.hidden
        if x.auth:
            merged.auth, merged.ciphers = x.auth, x.ciphers
        merged.in_use = base.in_use or x.in_use
        merged.sources = ["nmcli", "iw"]
        out[b] = merged
    return out


def parse_iw_dev(text):
    """Schnittstellen aus `iw dev`."""
    return re.findall(r"^\s*Interface\s+(\S+)", text, flags=re.M)
