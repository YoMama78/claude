//! Betreiber bekannter öffentlicher DNS-Resolver.
//!
//! Nur Adressen, die beim Anbieter selbst oder in verlässlichen Übersichten belegt sind
//! (Stand 12/2026). Quellen:
//!   Quad9      quad9.net/service/service-addresses-and-features, docs.quad9.net/services
//!   DNS4EU     joindns4.eu/for-public, joindns4.eu/dns-guidelines
//!   AdGuard    adguard-dns.io/public-dns.html, adguard-dns.io/blog/adguard-dns-new-addresses.html
//!   NextDNS    Netze AS34939 (45.90.28.0/22, 2a07:a8c0::/29)
//!   DNS.SB     dns.sb/guide
//!   Cloudflare 1.1.1.1 / 1.0.0.1 / 2606:4700:4700::/48 (1.1.1.1 for Families: .2/.3)
//!   Google     8.8.8.8 / 8.8.4.4 / 2001:4860:4860::8888, ::8844
//!   IPv64.net  ipv64.net/dns-server (srv01–srv04.dns64.de, Hetzner Falkenstein/Nürnberg)
//! Unbekannte Adressen werden über Reverse-DNS (PTR) gedeutet.

use crate::model::DnsServer;
use crate::net;
use std::collections::HashMap;
use std::net::IpAddr;
use std::sync::mpsc;
use std::time::{Duration, Instant};

/// (Netz, Betreiber) – spezifischere Einträge stehen in VARIANTS
const NETWORKS: &[(&str, &str)] = &[
    ("9.9.9.0/24", "Quad9"),
    ("149.112.112.0/24", "Quad9"),
    ("149.112.149.0/24", "Quad9"),
    ("2620:fe::/48", "Quad9"),
    ("86.54.11.0/24", "DNS4EU"),
    ("2a13:1001::86:54:11:0/112", "DNS4EU"),
    ("94.140.14.0/24", "AdGuard DNS"),
    ("94.140.15.0/24", "AdGuard DNS"),
    ("2a10:50c0::/32", "AdGuard DNS"),
    ("45.90.28.0/22", "NextDNS"),
    ("2a07:a8c0::/29", "NextDNS"),
    ("185.222.222.222/32", "DNS.SB"),
    ("45.11.45.11/32", "DNS.SB"),
    ("2a09::/128", "DNS.SB"),
    ("2a11::/128", "DNS.SB"),
    ("1.1.1.0/24", "Cloudflare"),
    ("1.0.0.0/24", "Cloudflare"),
    ("2606:4700:4700::/48", "Cloudflare"),
    ("8.8.8.8/32", "Google Public DNS"),
    ("8.8.4.4/32", "Google Public DNS"),
    ("2001:4860:4860::8888/128", "Google Public DNS"),
    ("2001:4860:4860::8844/128", "Google Public DNS"),
    // IPv64.net – einzelne Adressen, weil die Netze zu Hetzner gehören
    ("91.98.80.88/32", "IPv64.net"),
    ("2a01:4f8:1c17:6917::1/128", "IPv64.net"),
    ("46.225.85.81/32", "IPv64.net"),
    ("2a01:4f8:1c1c:b173::1/128", "IPv64.net"),
    ("49.13.56.8/32", "IPv64.net"),
    ("2a01:4f8:c014:1eb3::1/128", "IPv64.net"),
    ("46.225.29.2/32", "IPv64.net"),
    ("2a01:4f8:1c19:50d4::1/128", "IPv64.net"),
];

const VARIANTS: &[(&[&str], &str)] = &[
    // Quad9
    (
        &["9.9.9.9", "149.112.112.112", "2620:fe::fe", "2620:fe::9"],
        "Schutz vor Schadseiten",
    ),
    (
        &[
            "9.9.9.10",
            "149.112.112.10",
            "2620:fe::10",
            "2620:fe::fe:10",
        ],
        "ohne Filter",
    ),
    (
        &[
            "9.9.9.11",
            "149.112.112.11",
            "2620:fe::11",
            "2620:fe::fe:11",
        ],
        "Schutz + ECS",
    ),
    (
        &[
            "9.9.9.12",
            "149.112.112.12",
            "2620:fe::12",
            "2620:fe::fe:12",
        ],
        "ohne Filter + ECS",
    ),
    // DNS4EU
    (
        &[
            "86.54.11.1",
            "86.54.11.201",
            "2a13:1001::86:54:11:1",
            "2a13:1001::86:54:11:201",
        ],
        "Schutz",
    ),
    (
        &[
            "86.54.11.12",
            "86.54.11.212",
            "2a13:1001::86:54:11:12",
            "2a13:1001::86:54:11:212",
        ],
        "Schutz + Jugendschutz",
    ),
    (
        &[
            "86.54.11.13",
            "86.54.11.213",
            "2a13:1001::86:54:11:13",
            "2a13:1001::86:54:11:213",
        ],
        "Schutz + Werbeblocker",
    ),
    (
        &[
            "86.54.11.11",
            "86.54.11.211",
            "2a13:1001::86:54:11:11",
            "2a13:1001::86:54:11:211",
        ],
        "Schutz + Jugendschutz + Werbeblocker",
    ),
    (
        &[
            "86.54.11.100",
            "86.54.11.200",
            "2a13:1001::86:54:11:100",
            "2a13:1001::86:54:11:200",
        ],
        "ohne Filter",
    ),
    // AdGuard
    (
        &[
            "94.140.14.14",
            "94.140.15.15",
            "2a10:50c0::ad1:ff",
            "2a10:50c0::ad2:ff",
        ],
        "Werbe- und Trackerblocker",
    ),
    (
        &[
            "94.140.14.15",
            "94.140.15.16",
            "2a10:50c0::bad1:ff",
            "2a10:50c0::bad2:ff",
        ],
        "Familienschutz",
    ),
    (
        &[
            "94.140.14.140",
            "94.140.14.141",
            "2a10:50c0::1:ff",
            "2a10:50c0::2:ff",
        ],
        "ohne Filter",
    ),
    // IPv64.net – Standort laut Anbieter
    (
        &["91.98.80.88", "2a01:4f8:1c17:6917::1"],
        "srv01, Falkenstein",
    ),
    (
        &["46.225.85.81", "2a01:4f8:1c1c:b173::1"],
        "srv02, Nürnberg",
    ),
    (
        &["49.13.56.8", "2a01:4f8:c014:1eb3::1"],
        "srv03, Falkenstein",
    ),
    (&["46.225.29.2", "2a01:4f8:1c19:50d4::1"], "srv04, Nürnberg"),
    // Cloudflare
    (
        &[
            "1.1.1.2",
            "1.0.0.2",
            "2606:4700:4700::1112",
            "2606:4700:4700::1002",
        ],
        "Schutz vor Schadseiten",
    ),
    (
        &[
            "1.1.1.3",
            "1.0.0.3",
            "2606:4700:4700::1113",
            "2606:4700:4700::1003",
        ],
        "Familienschutz",
    ),
];

/// Domains (DoT-Auflösungsnamen, Reverse-DNS) -> Betreiber
const DOMAINS: &[(&str, &str)] = &[
    ("quad9.net", "Quad9"),
    ("joindns4.eu", "DNS4EU"),
    ("adguard-dns.com", "AdGuard DNS"),
    ("adguard.com", "AdGuard DNS"),
    ("nextdns.io", "NextDNS"),
    ("dns.sb", "DNS.SB"),
    ("dot.sb", "DNS.SB"),
    ("cloudflare-dns.com", "Cloudflare"),
    ("one.one.one.one", "Cloudflare"),
    ("dns.google", "Google Public DNS"),
    ("mullvad.net", "Mullvad DNS"),
    ("dns64.de", "IPv64.net"),
    ("ipv64.net", "IPv64.net"),
    ("dns0.eu", "dns0.eu"),
    ("digitale-gesellschaft.ch", "Digitale Gesellschaft"),
];

/// -> (Betreiber, Variante)
pub fn by_address(addr: &str) -> Option<(&'static str, Option<&'static str>)> {
    let ip = net::ip(addr)?;
    for (n, op) in NETWORKS {
        if net::in_net_str(&ip, n) {
            let variant = VARIANTS
                .iter()
                .find(|(addrs, _)| addrs.iter().any(|a| net::ip(a) == Some(ip)))
                .map(|(_, v)| *v);
            return Some((op, variant));
        }
    }
    None
}

pub fn by_name(hostname: &str) -> Option<&'static str> {
    let h = hostname.to_lowercase();
    let h = h.trim_end_matches('.');
    DOMAINS
        .iter()
        .find(|(d, _)| h == *d || h.ends_with(&format!(".{d}")))
        .map(|(_, op)| *op)
}

fn ptr(addr: &IpAddr) -> Option<String> {
    let name = dns_lookup::lookup_addr(addr).ok()?;
    // getnameinfo liefert ohne PTR-Eintrag die Adresse selbst zurück
    (net::ip(&name).is_none() && !name.is_empty()).then_some(name)
}

/// PTR-Namen parallel nachschlagen (über den normalen DNS des Rechners), höchstens `timeout`.
pub fn reverse_lookup(addrs: &[String], timeout: Duration) -> HashMap<String, Option<String>> {
    let mut out = HashMap::new();
    let (tx, rx) = mpsc::channel();
    for a in addrs {
        let Some(ip) = net::ip(a) else {
            out.insert(a.clone(), None);
            continue;
        };
        let tx = tx.clone();
        let a = a.clone();
        std::thread::spawn(move || {
            let _ = tx.send((a, ptr(&ip)));
        });
    }
    drop(tx);
    let deadline = Instant::now() + timeout;
    while let Some(left) = deadline.checked_duration_since(Instant::now()) {
        match rx.recv_timeout(left) {
            Ok((a, name)) => {
                out.insert(a, name);
            }
            Err(_) => break,
        }
    }
    out
}

/// Ergänzt jeden Server um Betreiber, Variante, Quelle und PTR-Namen.
pub fn annotate(
    servers: &mut [DnsServer],
    cache: &mut HashMap<String, Option<String>>,
    use_ptr: bool,
) {
    let mut unknown = Vec::new();
    for (i, s) in servers.iter_mut().enumerate() {
        match by_address(&s.addr) {
            Some((op, var)) => {
                s.operator = Some(op.into());
                s.variant = var.map(String::from);
                s.operator_source = "liste".into();
            }
            None => unknown.push(i),
        }
    }
    if !use_ptr || unknown.is_empty() {
        return;
    }
    let todo: Vec<String> = unknown
        .iter()
        .map(|&i| servers[i].addr.clone())
        .filter(|a| !cache.contains_key(a))
        .collect();
    cache.extend(reverse_lookup(&todo, Duration::from_secs(3)));
    for i in unknown {
        let s = &mut servers[i];
        let Some(Some(name)) = cache.get(&s.addr).cloned() else {
            continue;
        };
        s.ptr = Some(name.clone());
        match by_name(&name) {
            Some(op) => {
                s.operator = Some(op.into());
                s.operator_source = "reverse-dns-bekannt".into();
            }
            None => {
                s.operator = Some(name);
                s.operator_source = "reverse-dns".into();
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn betreiber() {
        assert_eq!(
            by_address("86.54.11.13"),
            Some(("DNS4EU", Some("Schutz + Werbeblocker")))
        );
        assert_eq!(
            by_address("2a13:1001::86:54:11:13"),
            Some(("DNS4EU", Some("Schutz + Werbeblocker")))
        );
        assert_eq!(by_address("45.90.30.7"), Some(("NextDNS", None)));
        assert_eq!(
            by_address("46.225.85.81"),
            Some(("IPv64.net", Some("srv02, Nürnberg")))
        );
        assert_eq!(by_address("192.0.2.1"), None);
        assert_eq!(by_name("noads.joindns4.eu."), Some("DNS4EU"));
        assert_eq!(by_name("dns.quad9.net"), Some("Quad9"));
    }
}
