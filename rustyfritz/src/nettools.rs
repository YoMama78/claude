//! Netzwerk-Tools: Befehle zusammenbauen, Eingaben prüfen, fehlende Programme erkennen.
//!
//! Die Programme laufen ohne Shell (Argumentliste), Eingaben werden vorher geprüft –
//! so kann ein Ziel wie „-f“ oder „x; rm …“ nie als Option oder Befehl wirken.
//! Gleiches Verhalten wie `fritzinfo/nettools.py`.

use std::net::IpAddr;
use std::path::PathBuf;

/// Schlüssel, Titel, Beschreibung
pub const TOOLS: &[(&str, &str, &str)] = &[
    ("ping", "Ping", "Erreichbarkeit und Antwortzeit prüfen"),
    ("traceroute", "Traceroute", "Weg der Pakete zum Ziel verfolgen"),
    ("dig", "DNS (dig)", "DNS-Einträge abfragen"),
    ("nslookup", "nslookup", "Namen in Adressen auflösen"),
    ("reverse", "Reverse", "Namen zu einer IP-Adresse suchen"),
    ("whois", "whois", "Inhaber von Domains und IP-Netzen"),
];
pub const RECORD_TYPES: &[&str] = &[
    "A", "AAAA", "MX", "TXT", "NS", "CNAME", "SOA", "CAA", "SRV", "PTR", "ANY",
];
pub const IP_VERSIONS: &[&str] = &["Automatisch", "Nur IPv4", "Nur IPv6"];

#[derive(Debug, Clone, Default)]
pub struct Options {
    pub count: u32,
    pub hops: u32,
    pub ipver: String,
    pub rtype: String,
    pub server: String,
    pub short: bool,
}

#[derive(Debug, PartialEq)]
pub enum BuildError {
    /// Ungültige Eingabe (Text für die Anzeige)
    Input(String),
    /// Programm fehlt
    Missing(&'static str),
}

pub fn description(tool: &str) -> &'static str {
    TOOLS
        .iter()
        .find(|(k, _, _)| *k == tool)
        .map(|t| t.2)
        .unwrap_or("")
}

/// Programm im PATH suchen (wie `shutil.which`).
pub fn which(prog: &str) -> Option<PathBuf> {
    let path = std::env::var_os("PATH")?;
    std::env::split_paths(&path)
        .map(|d| d.join(prog))
        .find(|p| {
            use std::os::unix::fs::PermissionsExt;
            p.metadata()
                .map(|m| m.is_file() && m.permissions().mode() & 0o111 != 0)
                .unwrap_or(false)
        })
}

pub fn distro() -> &'static str {
    let text = std::fs::read_to_string("/etc/os-release").unwrap_or_default();
    let ids: String = text
        .lines()
        .filter(|l| l.starts_with("ID=") || l.starts_with("ID_LIKE="))
        .map(|l| l.split_once('=').map(|x| x.1).unwrap_or("").trim_matches('"').to_lowercase())
        .collect::<Vec<_>>()
        .join(" ");
    for (key, words) in [
        ("fedora", &["fedora", "rhel", "centos"][..]),
        ("debian", &["debian", "ubuntu"][..]),
        ("arch", &["arch"][..]),
        ("suse", &["suse"][..]),
    ] {
        if words.iter().any(|w| ids.contains(w)) {
            return key;
        }
    }
    "fedora"
}

/// Installationsbefehl für ein fehlendes Programm
pub fn install_hint(program: &str) -> String {
    let d = distro();
    let pkg = match (program, d) {
        ("ping", "debian") => "iputils-ping",
        ("ping", _) => "iputils",
        ("tracepath", "debian") => "iputils-tracepath",
        ("tracepath", _) => "iputils",
        ("dig" | "nslookup", "debian") => "dnsutils",
        ("dig" | "nslookup", "arch") => "bind",
        ("dig" | "nslookup", _) => "bind-utils",
        (p, _) => p,
    };
    let cmd = match d {
        "debian" => "sudo apt install",
        "arch" => "sudo pacman -S",
        "suse" => "sudo zypper install",
        _ => "sudo dnf install",
    };
    format!("{cmd} {pkg}")
}

fn is_host(t: &str) -> bool {
    if t.contains("..") {
        return false;
    }
    // Ziffern/Hexziffern, Punkte und Doppelpunkte (IP-artig) …
    if t.chars().all(|c| c.is_ascii_hexdigit() || c == '.' || c == ':') {
        return true;
    }
    // … oder Hostname: beginnt mit Buchstabe/Ziffer, dann Buchstaben, Ziffern, „.“, „-“, „_“
    let mut it = t.chars();
    match it.next() {
        Some(c) if c.is_alphanumeric() => {}
        _ => return false,
    }
    it.all(|c| c.is_alphanumeric() || c == '.' || c == '-' || c == '_')
}

pub fn check_target(text: &str, need_ip: bool, label: &str) -> Result<String, BuildError> {
    let t = text.trim();
    if t.is_empty() {
        return Err(BuildError::Input(format!("Bitte ein {label} eingeben.")));
    }
    let invalid = || BuildError::Input(format!("„{t}“ ist kein gültiger Hostname und keine IP-Adresse."));
    if t.starts_with('-') || t.chars().count() > 253 {
        return Err(invalid());
    }
    if t.parse::<IpAddr>().is_ok() {
        return Ok(t.to_string());
    }
    if need_ip {
        return Err(BuildError::Input(
            "Für die Rückwärtssuche bitte eine IPv4- oder IPv6-Adresse eingeben.".into(),
        ));
    }
    if !is_host(t) {
        return Err(invalid());
    }
    Ok(t.to_string())
}

/// -> (Argumentliste, Hinweis)
pub fn build(tool: &str, target: &str, o: &Options) -> Result<(Vec<String>, Option<String>), BuildError> {
    build_with(tool, target, o, &|p| which(p).is_some())
}

/// wie `build`, aber mit eigener Prüfung „Programm vorhanden?“ (für Tests)
pub fn build_with(
    tool: &str,
    target: &str,
    o: &Options,
    have: &dyn Fn(&str) -> bool,
) -> Result<(Vec<String>, Option<String>), BuildError> {
    let target = check_target(target, tool == "reverse", "Ziel")?;
    let server = if o.server.trim().is_empty() {
        None
    } else {
        Some(check_target(&o.server, false, "DNS-Server")?)
    };
    let ipv = match o.ipver.as_str() {
        "Nur IPv4" => Some("-4"),
        "Nur IPv6" => Some("-6"),
        _ => None,
    };
    let rtype = if RECORD_TYPES.contains(&o.rtype.as_str()) {
        o.rtype.clone()
    } else {
        "A".to_string()
    };
    let s = |x: &str| x.to_string();
    let mut argv: Vec<String>;
    match tool {
        "ping" => {
            if !have("ping") {
                return Err(BuildError::Missing("ping"));
            }
            argv = vec![s("ping"), s("-c"), o.count.clamp(1, 100).to_string()];
            argv.extend(ipv.map(s));
            argv.push(target);
            Ok((argv, None))
        }
        "traceroute" => {
            let hops = o.hops.clamp(1, 64).to_string();
            let prog = if have("traceroute") {
                "traceroute"
            } else if have("tracepath") {
                "tracepath"
            } else {
                return Err(BuildError::Missing("traceroute"));
            };
            argv = vec![s(prog)];
            argv.extend(ipv.map(s));
            argv.extend([s("-m"), hops, target]);
            let note = (prog == "tracepath").then(|| {
                format!(
                    "traceroute ist nicht installiert – verwende tracepath. Für traceroute: {}",
                    install_hint("traceroute")
                )
            });
            Ok((argv, note))
        }
        "dig" => {
            if !have("dig") {
                return Err(BuildError::Missing("dig"));
            }
            argv = vec![s("dig")];
            argv.extend(server.map(|x| format!("@{x}")));
            argv.extend([target, rtype]);
            if o.short {
                argv.push(s("+short"));
            }
            Ok((argv, None))
        }
        "nslookup" => {
            if !have("nslookup") {
                return Err(BuildError::Missing("nslookup"));
            }
            argv = vec![s("nslookup"), format!("-type={rtype}"), target];
            argv.extend(server);
            Ok((argv, None))
        }
        "reverse" => {
            if have("nslookup") {
                argv = vec![s("nslookup"), target];
                argv.extend(server);
            } else if have("dig") {
                argv = vec![s("dig")];
                argv.extend(server.map(|x| format!("@{x}")));
                argv.extend([s("-x"), target]);
            } else {
                return Err(BuildError::Missing("nslookup"));
            }
            Ok((argv, None))
        }
        "whois" => {
            if !have("whois") {
                return Err(BuildError::Missing("whois"));
            }
            Ok((vec![s("whois"), target], None))
        }
        _ => Err(BuildError::Input(format!("Unbekanntes Werkzeug: {tool}"))),
    }
}

/// Anzeige eines Befehls (Argumente mit Leerzeichen in Anführungszeichen)
pub fn display(argv: &[String]) -> String {
    argv.iter()
        .map(|a| if a.contains(' ') { format!("'{a}'") } else { a.clone() })
        .collect::<Vec<_>>()
        .join(" ")
}

/// Erfundene Beispielausgaben (Dokumentationsadressen) für den Demo-Modus
pub fn demo_output(tool: &str, target: &str, o: &Options) -> Vec<String> {
    let t = if target.trim().is_empty() { "fritz.box" } else { target.trim() };
    match tool {
        "ping" => {
            let n = o.count.clamp(1, 100) as usize;
            let times = [0.412, 0.388, 0.402, 0.395, 0.421, 0.377, 0.409, 0.398];
            let mut v = vec![format!("PING {t} (192.168.178.1) 56(84) bytes of data.")];
            for i in 0..n {
                v.push(format!(
                    "64 bytes from {t} (192.168.178.1): icmp_seq={} ttl=64 time={:.3} ms",
                    i + 1,
                    times[i % times.len()]
                ));
            }
            v.extend([
                String::new(),
                format!("--- {t} ping statistics ---"),
                format!("{n} packets transmitted, {n} received, 0% packet loss, time {}ms", (n - 1) * 1001),
                "rtt min/avg/max/mdev = 0.377/0.400/0.421/0.014 ms".into(),
            ]);
            v
        }
        "traceroute" => {
            let hops = [
                ("fritz.box", "192.168.178.1", 0.512),
                ("_gateway.isp.example", "198.51.100.1", 9.874),
                ("core1.isp.example", "198.51.100.17", 11.203),
                ("ix.example.net", "203.0.113.5", 13.887),
                (t, "203.0.113.80", 14.512),
            ];
            let mut v = vec![format!("traceroute to {t} (203.0.113.80), 30 hops max, 60 byte packets")];
            for (i, (name, ip, ms)) in hops.iter().enumerate() {
                v.push(format!(
                    " {}  {name} ({ip})  {ms:.3} ms  {:.3} ms  {:.3} ms",
                    i + 1,
                    ms + 0.21,
                    ms + 0.09
                ));
            }
            v
        }
        "dig" => {
            let rtype = if o.rtype.is_empty() { "A" } else { o.rtype.as_str() };
            let rec = match rtype {
                "AAAA" => "2001:db8:80::1",
                "MX" => "10 mail.example.org.",
                "TXT" => "\"v=spf1 mx -all\"",
                "NS" => "ns1.example.org.",
                _ => "203.0.113.80",
            };
            if o.short {
                return vec![rec.into()];
            }
            vec![
                format!("; <<>> DiG 9.18.33 <<>> {t} {rtype}"),
                ";; global options: +cmd".into(),
                ";; Got answer:".into(),
                ";; ->>HEADER<<- opcode: QUERY, status: NOERROR, id: 4711".into(),
                ";; flags: qr rd ra ad; QUERY: 1, ANSWER: 1, AUTHORITY: 0, ADDITIONAL: 1".into(),
                String::new(),
                ";; QUESTION SECTION:".into(),
                format!(";{t}.\t\t\tIN\t{rtype}"),
                String::new(),
                ";; ANSWER SECTION:".into(),
                format!("{t}.\t\t300\tIN\t{rtype}\t{rec}"),
                String::new(),
                ";; Query time: 12 msec".into(),
                ";; SERVER: 192.168.178.1#53(192.168.178.1) (UDP)".into(),
                ";; MSG SIZE  rcvd: 56".into(),
            ]
        }
        "nslookup" => vec![
            "Server:\t\t192.168.178.1".into(),
            "Address:\t192.168.178.1#53".into(),
            String::new(),
            "Non-authoritative answer:".into(),
            format!("Name:\t{t}"),
            "Address: 203.0.113.80".into(),
            format!("Name:\t{t}"),
            "Address: 2001:db8:80::1".into(),
        ],
        "reverse" => {
            let rev = if t.contains('.') {
                let mut parts: Vec<&str> = t.split('.').collect();
                parts.reverse();
                format!("{}.in-addr.arpa", parts.join("."))
            } else {
                "…ip6.arpa".into()
            };
            vec![
                format!("{rev}\tname = host-80.example.org."),
                String::new(),
                "Authoritative answers can be found from:".into(),
            ]
        }
        "whois" => [
            "% Beispielausgabe im Demo-Modus",
            "",
            &format!("Domain: {t}"),
            "Status: connect",
            "Changed: 2026-03-14T09:12:44+01:00",
            "",
            "[Tech-C]",
            "Type: ROLE",
            "Name: Beispiel Hostmaster",
            "Organisation: Example Hosting GmbH",
            "Address: Musterweg 1",
            "PostalCode: 12345",
            "City: Musterstadt",
            "CountryCode: DE",
            "",
            "[Zone-C]",
            "Type: ROLE",
            "Name: Beispiel Hostmaster",
        ]
        .iter()
        .map(|s| s.to_string())
        .collect(),
        _ => vec![],
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn all(_: &str) -> bool {
        true
    }

    fn opts() -> Options {
        Options { count: 4, hops: 30, ipver: "Automatisch".into(), rtype: "A".into(), ..Default::default() }
    }

    #[test]
    fn baut_befehle() {
        let mut o = opts();
        o.count = 3;
        o.ipver = "Nur IPv6".into();
        assert_eq!(build_with("ping", "fritz.box", &o, &all).unwrap().0, ["ping", "-c", "3", "-6", "fritz.box"]);
        let mut o = opts();
        o.rtype = "MX".into();
        o.server = "9.9.9.9".into();
        o.short = true;
        assert_eq!(
            build_with("dig", "example.org", &o, &all).unwrap().0,
            ["dig", "@9.9.9.9", "example.org", "MX", "+short"]
        );
        assert_eq!(
            build_with("nslookup", "example.org", &opts(), &all).unwrap().0,
            ["nslookup", "-type=A", "example.org"]
        );
        assert_eq!(build_with("reverse", "192.0.2.1", &opts(), &all).unwrap().0, ["nslookup", "192.0.2.1"]);
        assert_eq!(build_with("whois", "bücher.de", &opts(), &all).unwrap().0, ["whois", "bücher.de"]);
        assert_eq!(build_with("ping", "2001:db8::1", &opts(), &all).unwrap().0[3], "2001:db8::1");
    }

    #[test]
    fn lehnt_gefaehrliche_eingaben_ab() {
        for bad in ["-f", "x; rm -rf ~", "a b", "$(id)", "`id`", "a|b", "..", "a..b", ""] {
            assert!(
                matches!(build_with("ping", bad, &opts(), &all), Err(BuildError::Input(_))),
                "{bad:?} wurde nicht abgelehnt"
            );
        }
        let mut o = opts();
        o.server = "--help".into();
        assert!(matches!(build_with("dig", "example.org", &o, &all), Err(BuildError::Input(_))));
        o.server.clear();
        o.rtype = "A; ls".into();
        assert_eq!(build_with("dig", "example.org", &o, &all).unwrap().0, ["dig", "example.org", "A"]);
        assert!(matches!(build_with("reverse", "example.org", &opts(), &all), Err(BuildError::Input(_))));
    }

    #[test]
    fn fehlende_programme() {
        let none = |_: &str| false;
        assert_eq!(build_with("whois", "example.org", &opts(), &none), Err(BuildError::Missing("whois")));
        let only_tp = |p: &str| p == "tracepath";
        let (argv, note) = build_with("traceroute", "example.org", &opts(), &only_tp).unwrap();
        assert_eq!(argv[0], "tracepath");
        assert!(note.is_some());
        let only_dig = |p: &str| p == "dig";
        assert_eq!(
            build_with("reverse", "192.0.2.1", &opts(), &only_dig).unwrap().0,
            ["dig", "-x", "192.0.2.1"]
        );
    }

    #[test]
    fn demo_ausgaben() {
        let o = opts();
        let v = demo_output("ping", "fritz.box", &o);
        assert_eq!(v.len(), 1 + 4 + 4);
        assert!(demo_output("reverse", "192.0.2.1", &o)[0].starts_with("1.2.0.192.in-addr.arpa"));
    }
}
