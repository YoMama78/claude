"""Betreiber bekannter öffentlicher DNS-Resolver.

Nur Adressen, die beim Anbieter selbst oder in verlässlichen Übersichten belegt sind
(Stand 12/2026). Quellen:
  Quad9      quad9.net/service/service-addresses-and-features, docs.quad9.net/services
  DNS4EU     joindns4.eu/for-public, joindns4.eu/dns-guidelines
  AdGuard    adguard-dns.io/public-dns.html, adguard-dns.io/blog/adguard-dns-new-addresses.html
  NextDNS    Netze AS34939 (45.90.28.0/22, 2a07:a8c0::/29)
  DNS.SB     dns.sb/guide
  Cloudflare 1.1.1.1 / 1.0.0.1 / 2606:4700:4700::/48 (1.1.1.1 for Families: .2/.3)
  Google     8.8.8.8 / 8.8.4.4 / 2001:4860:4860::8888, ::8844
  IPv64.net  ipv64.net/dns-server (srv01–srv04.dns64.de, Hetzner Falkenstein/Nürnberg)
Unbekannte Adressen werden über Reverse-DNS (PTR) gedeutet, siehe lookup().
"""

import concurrent.futures
import ipaddress
import socket

# (Netz, Betreiber) – spezifischere Einträge stehen in VARIANTS
NETWORKS = [
    ("9.9.9.0/24", "Quad9"), ("149.112.112.0/24", "Quad9"), ("149.112.149.0/24", "Quad9"),
    ("2620:fe::/48", "Quad9"),
    ("86.54.11.0/24", "DNS4EU"), ("2a13:1001::86:54:11:0/112", "DNS4EU"),
    ("94.140.14.0/24", "AdGuard DNS"), ("94.140.15.0/24", "AdGuard DNS"),
    ("2a10:50c0::/32", "AdGuard DNS"),
    ("45.90.28.0/22", "NextDNS"), ("2a07:a8c0::/29", "NextDNS"),
    ("185.222.222.222/32", "DNS.SB"), ("45.11.45.11/32", "DNS.SB"),
    ("2a09::/128", "DNS.SB"), ("2a11::/128", "DNS.SB"),
    ("1.1.1.0/24", "Cloudflare"), ("1.0.0.0/24", "Cloudflare"), ("2606:4700:4700::/48", "Cloudflare"),
    ("8.8.8.8/32", "Google Public DNS"), ("8.8.4.4/32", "Google Public DNS"),
    ("2001:4860:4860::8888/128", "Google Public DNS"), ("2001:4860:4860::8844/128", "Google Public DNS"),
    # IPv64.net – einzelne Adressen, weil die Netze zu Hetzner gehören
    ("91.98.80.88/32", "IPv64.net"), ("2a01:4f8:1c17:6917::1/128", "IPv64.net"),
    ("46.225.85.81/32", "IPv64.net"), ("2a01:4f8:1c1c:b173::1/128", "IPv64.net"),
    ("49.13.56.8/32", "IPv64.net"), ("2a01:4f8:c014:1eb3::1/128", "IPv64.net"),
    ("46.225.29.2/32", "IPv64.net"), ("2a01:4f8:1c19:50d4::1/128", "IPv64.net"),
]

VARIANTS = {}
for addrs, name in (
    # Quad9
    (("9.9.9.9", "149.112.112.112", "2620:fe::fe", "2620:fe::9"), "Schutz vor Schadseiten"),
    (("9.9.9.10", "149.112.112.10", "2620:fe::10", "2620:fe::fe:10"), "ohne Filter"),
    (("9.9.9.11", "149.112.112.11", "2620:fe::11", "2620:fe::fe:11"), "Schutz + ECS"),
    (("9.9.9.12", "149.112.112.12", "2620:fe::12", "2620:fe::fe:12"), "ohne Filter + ECS"),
    # DNS4EU
    (("86.54.11.1", "86.54.11.201", "2a13:1001::86:54:11:1", "2a13:1001::86:54:11:201"), "Schutz"),
    (("86.54.11.12", "86.54.11.212", "2a13:1001::86:54:11:12", "2a13:1001::86:54:11:212"),
     "Schutz + Jugendschutz"),
    (("86.54.11.13", "86.54.11.213", "2a13:1001::86:54:11:13", "2a13:1001::86:54:11:213"),
     "Schutz + Werbeblocker"),
    (("86.54.11.11", "86.54.11.211", "2a13:1001::86:54:11:11", "2a13:1001::86:54:11:211"),
     "Schutz + Jugendschutz + Werbeblocker"),
    (("86.54.11.100", "86.54.11.200", "2a13:1001::86:54:11:100", "2a13:1001::86:54:11:200"), "ohne Filter"),
    # AdGuard
    (("94.140.14.14", "94.140.15.15", "2a10:50c0::ad1:ff", "2a10:50c0::ad2:ff"), "Werbe- und Trackerblocker"),
    (("94.140.14.15", "94.140.15.16", "2a10:50c0::bad1:ff", "2a10:50c0::bad2:ff"), "Familienschutz"),
    (("94.140.14.140", "94.140.14.141", "2a10:50c0::1:ff", "2a10:50c0::2:ff"), "ohne Filter"),
    # IPv64.net – Standort laut Anbieter
    (("91.98.80.88", "2a01:4f8:1c17:6917::1"), "srv01, Falkenstein"),
    (("46.225.85.81", "2a01:4f8:1c1c:b173::1"), "srv02, Nürnberg"),
    (("49.13.56.8", "2a01:4f8:c014:1eb3::1"), "srv03, Falkenstein"),
    (("46.225.29.2", "2a01:4f8:1c19:50d4::1"), "srv04, Nürnberg"),
    # Cloudflare
    (("1.1.1.2", "1.0.0.2", "2606:4700:4700::1112", "2606:4700:4700::1002"), "Schutz vor Schadseiten"),
    (("1.1.1.3", "1.0.0.3", "2606:4700:4700::1113", "2606:4700:4700::1003"), "Familienschutz"),
):
    for a in addrs:
        VARIANTS[str(ipaddress.ip_address(a))] = name

_NETS = [(ipaddress.ip_network(n), op) for n, op in NETWORKS]

# Domains (DoT-Auflösungsnamen, Reverse-DNS) -> Betreiber
DOMAINS = {
    "quad9.net": "Quad9", "joindns4.eu": "DNS4EU", "adguard-dns.com": "AdGuard DNS",
    "adguard.com": "AdGuard DNS", "nextdns.io": "NextDNS", "dns.sb": "DNS.SB", "dot.sb": "DNS.SB",
    "cloudflare-dns.com": "Cloudflare", "one.one.one.one": "Cloudflare", "dns.google": "Google Public DNS",
    "mullvad.net": "Mullvad DNS", "dns64.de": "IPv64.net", "ipv64.net": "IPv64.net", "dns0.eu": "dns0.eu", "digitale-gesellschaft.ch": "Digitale Gesellschaft",
}


def by_address(addr: str):
    """-> (Betreiber, Variante) oder (None, None)"""
    try:
        ip = ipaddress.ip_address(addr.split("%")[0])
    except ValueError:
        return None, None
    for net, op in _NETS:
        if ip.version == net.version and ip in net:
            return op, VARIANTS.get(str(ip))
    return None, None


def by_name(hostname: str):
    h = (hostname or "").lower().rstrip(".")
    for dom, op in DOMAINS.items():
        if h == dom or h.endswith("." + dom):
            return op
    return None


def _ptr(addr):
    try:
        return socket.gethostbyaddr(addr)[0]
    except (OSError, UnicodeError):
        return None


def reverse_lookup(addrs, timeout=3.0) -> dict:
    """PTR-Namen parallel nachschlagen (über den normalen DNS des Rechners)."""
    out = {}
    if not addrs:
        return out
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=min(8, len(addrs)))
    futures = {pool.submit(_ptr, a): a for a in addrs}
    done, _ = concurrent.futures.wait(futures, timeout=timeout)
    for f in done:
        out[futures[f]] = f.result()
    pool.shutdown(wait=False, cancel_futures=True)
    return out


def annotate(servers: list, cache: dict | None = None, use_ptr=True) -> None:
    """Ergänzt jeden Server um operator, variant, operator_source, ptr."""
    cache = {} if cache is None else cache
    unknown = []
    for srv in servers:
        op, var = by_address(srv["addr"])
        if op:
            srv.update(operator=op, variant=var, operator_source="liste")
        else:
            unknown.append(srv)
    if not (use_ptr and unknown):
        return
    todo = [s["addr"] for s in unknown if s["addr"] not in cache]
    cache.update(reverse_lookup(todo))
    for srv in unknown:
        name = cache.get(srv["addr"])
        if not name:
            continue
        srv["ptr"] = name
        op = by_name(name)
        srv.update(operator=op or name, operator_source="reverse-dns-bekannt" if op else "reverse-dns")
