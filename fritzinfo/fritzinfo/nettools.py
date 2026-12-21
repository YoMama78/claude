"""Netzwerk-Tools: Befehle zusammenbauen, Eingaben prüfen, fehlende Programme erkennen.

Die Programme laufen ohne Shell (Argumentliste), Eingaben werden vorher geprüft –
so kann ein Ziel wie „-f“ oder „x; rm …“ nie als Option oder Befehl wirken.
"""

import ipaddress
import re
import shutil
from pathlib import Path

TOOLS = [
    # Schlüssel, Titel, Beschreibung
    ("ping", "Ping", "Erreichbarkeit und Antwortzeit prüfen"),
    ("traceroute", "Traceroute", "Weg der Pakete zum Ziel verfolgen"),
    ("dig", "DNS (dig)", "DNS-Einträge abfragen"),
    ("nslookup", "nslookup", "Namen in Adressen auflösen"),
    ("reverse", "Reverse", "Namen zu einer IP-Adresse suchen"),
    ("whois", "whois", "Inhaber von Domains und IP-Netzen"),
]
RECORD_TYPES = ["A", "AAAA", "MX", "TXT", "NS", "CNAME", "SOA", "CAA", "SRV", "PTR", "ANY"]
IP_VERSIONS = ["Automatisch", "Nur IPv4", "Nur IPv6"]

# Programm -> Paket je Distribution
PACKAGES = {
    "ping": {"fedora": "iputils", "debian": "iputils-ping", "arch": "iputils", "suse": "iputils"},
    "tracepath": {"fedora": "iputils", "debian": "iputils-tracepath", "arch": "iputils", "suse": "iputils"},
    "traceroute": {"fedora": "traceroute", "debian": "traceroute", "arch": "traceroute", "suse": "traceroute"},
    "dig": {"fedora": "bind-utils", "debian": "dnsutils", "arch": "bind", "suse": "bind-utils"},
    "nslookup": {"fedora": "bind-utils", "debian": "dnsutils", "arch": "bind", "suse": "bind-utils"},
    "whois": {"fedora": "whois", "debian": "whois", "arch": "whois", "suse": "whois"},
}
INSTALL = {"fedora": "sudo dnf install {}", "debian": "sudo apt install {}",
           "arch": "sudo pacman -S {}", "suse": "sudo zypper install {}"}

_HOST = re.compile(r"^[^\W_][\w.\-]*$|^[0-9a-fA-F:.]+$", re.UNICODE)


class InputError(ValueError):
    pass


def distro() -> str:
    try:
        text = Path("/etc/os-release").read_text()
    except OSError:
        return "fedora"
    ids = " ".join(re.findall(r'^(?:ID|ID_LIKE)="?([^"\n]+)', text, re.M)).lower()
    for key, words in (("fedora", ("fedora", "rhel", "centos")), ("debian", ("debian", "ubuntu")),
                       ("arch", ("arch",)), ("suse", ("suse",))):
        if any(w in ids for w in words):
            return key
    return "fedora"


def install_hint(program: str) -> str:
    d = distro()
    pkg = PACKAGES.get(program, {}).get(d, program)
    return INSTALL[d].format(pkg)


def check_target(text: str, need_ip=False, label="Ziel") -> str:
    t = (text or "").strip()
    if not t:
        raise InputError(f"Bitte ein {label} eingeben.")
    if t.startswith("-") or len(t) > 253:
        raise InputError(f"„{t}“ ist kein gültiger Hostname und keine IP-Adresse.")
    try:
        ipaddress.ip_address(t)
        return t
    except ValueError:
        if need_ip:
            raise InputError("Für die Rückwärtssuche bitte eine IPv4- oder IPv6-Adresse eingeben.") from None
    if not _HOST.match(t) or ".." in t:
        raise InputError(f"„{t}“ ist kein gültiger Hostname und keine IP-Adresse.")
    return t


def build(tool: str, target: str, opts: dict):
    """-> (argv, hinweis). Wirft InputError bei ungültiger Eingabe und
    FileNotFoundError(programm) wenn nichts Passendes installiert ist."""
    need_ip = tool == "reverse"
    target = check_target(target, need_ip=need_ip)
    server = (opts.get("server") or "").strip()
    if server:
        server = check_target(server, label="DNS-Server")
    ipv = {"Nur IPv4": "-4", "Nur IPv6": "-6"}.get(opts.get("ipver"), None)

    if tool == "ping":
        if not shutil.which("ping"):
            raise FileNotFoundError("ping")
        argv = ["ping", "-c", str(int(opts.get("count", 4)))]
        if ipv:
            argv.append(ipv)
        return argv + [target], None

    if tool == "traceroute":
        hops = str(int(opts.get("hops", 30)))
        if shutil.which("traceroute"):
            return ["traceroute"] + ([ipv] if ipv else []) + ["-m", hops, target], None
        if shutil.which("tracepath"):
            return (["tracepath"] + ([ipv] if ipv else []) + ["-m", hops, target],
                    "traceroute ist nicht installiert – verwende tracepath. "
                    f"Für traceroute: {install_hint('traceroute')}")
        raise FileNotFoundError("traceroute")

    if tool == "dig":
        if not shutil.which("dig"):
            raise FileNotFoundError("dig")
        rtype = opts.get("rtype", "A")
        if rtype not in RECORD_TYPES:
            rtype = "A"
        argv = ["dig"] + ([f"@{server}"] if server else []) + [target, rtype]
        if opts.get("short"):
            argv.append("+short")
        return argv, None

    if tool == "nslookup":
        if not shutil.which("nslookup"):
            raise FileNotFoundError("nslookup")
        rtype = opts.get("rtype", "A")
        if rtype not in RECORD_TYPES:
            rtype = "A"
        return ["nslookup", f"-type={rtype}", target] + ([server] if server else []), None

    if tool == "reverse":
        if shutil.which("nslookup"):
            return ["nslookup", target] + ([server] if server else []), None
        if shutil.which("dig"):
            return ["dig"] + ([f"@{server}"] if server else []) + ["-x", target], None
        raise FileNotFoundError("nslookup")

    if tool == "whois":
        if not shutil.which("whois"):
            raise FileNotFoundError("whois")
        return ["whois", target], None

    raise InputError(f"Unbekanntes Werkzeug: {tool}")


# ------------------------------------------------------------------ Demo
def demo_output(tool: str, target: str, opts: dict) -> list[str]:
    """Erfundene Beispielausgaben (Dokumentationsadressen) für den Demo-Modus."""
    t = target or "fritz.box"
    if tool == "ping":
        n = int(opts.get("count", 4))
        lines = [f"PING {t} (192.168.178.1) 56(84) bytes of data."]
        times = [0.412, 0.388, 0.402, 0.395, 0.421, 0.377, 0.409, 0.398]
        for i in range(n):
            lines.append(f"64 bytes from {t} (192.168.178.1): icmp_seq={i + 1} ttl=64 "
                         f"time={times[i % len(times)]:.3f} ms")
        lines += ["", f"--- {t} ping statistics ---",
                  f"{n} packets transmitted, {n} received, 0% packet loss, time {(n - 1) * 1001}ms",
                  "rtt min/avg/max/mdev = 0.377/0.400/0.421/0.014 ms"]
        return lines
    if tool == "traceroute":
        hops = [("fritz.box", "192.168.178.1", "0.512"), ("_gateway.isp.example", "198.51.100.1", "9.874"),
                ("core1.isp.example", "198.51.100.17", "11.203"), ("ix.example.net", "203.0.113.5", "13.887"),
                (t, "203.0.113.80", "14.512")]
        lines = [f"traceroute to {t} (203.0.113.80), 30 hops max, 60 byte packets"]
        for i, (name, ip, ms) in enumerate(hops, 1):
            lines.append(f" {i}  {name} ({ip})  {ms} ms  {float(ms) + 0.21:.3f} ms  {float(ms) + 0.09:.3f} ms")
        return lines
    if tool == "dig":
        rtype = opts.get("rtype", "A")
        rec = {"A": "203.0.113.80", "AAAA": "2001:db8:80::1", "MX": "10 mail.example.org.",
               "TXT": '"v=spf1 mx -all"', "NS": "ns1.example.org."}.get(rtype, "203.0.113.80")
        if opts.get("short"):
            return [rec]
        return [f"; <<>> DiG 9.18.33 <<>> {t} {rtype}", ";; global options: +cmd", ";; Got answer:",
                ";; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 4711",
                ";; flags: qr rd ra ad; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1", "",
                ";; QUESTION SECTION:", f";{t}.\t\t\tIN\t{rtype}", "", ";; ANSWER SECTION:",
                f"{t}.\t\t300\tIN\t{rtype}\t{rec}", "", ";; Query time: 12 msec",
                ";; SERVER: 192.168.178.1#53(192.168.178.1) (UDP)", ";; MSG SIZE  rcvd: 56"]
    if tool == "nslookup":
        return ["Server:\t\t192.168.178.1", "Address:\t192.168.178.1#53", "", "Non-authoritative answer:",
                f"Name:\t{t}", "Address: 203.0.113.80", f"Name:\t{t}", "Address: 2001:db8:80::1"]
    if tool == "reverse":
        rev = ".".join(reversed(t.split("."))) + ".in-addr.arpa" if "." in t else "…ip6.arpa"
        return [f"{rev}\tname = host-80.example.org.", "", "Authoritative answers can be found from:"]
    if tool == "whois":
        return ["% Beispielausgabe im Demo-Modus", "", f"Domain: {t}", "Status: connect",
                "Changed: 2026-03-14T09:12:44+01:00", "", "[Tech-C]", "Type: ROLE",
                "Name: Beispiel Hostmaster", "Organisation: Example Hosting GmbH",
                "Address: Musterweg 1", "PostalCode: 12345", "City: Musterstadt", "CountryCode: DE",
                "", "[Zone-C]", "Type: ROLE", "Name: Beispiel Hostmaster"]
    return []
