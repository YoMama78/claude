//! Öffentliche Adressen „aus Sicht des Internets“ über ipify.org.
//!
//! Nur auf ausdrücklichen Wunsch (Einstellung „external_ip“): Der Dienst erfährt dabei die
//! Adressen dieses Rechners. api.ipify.org antwortet nur über IPv4, api6.ipify.org nur über
//! IPv6 – so kommen beide Adressen getrennt zurück.

use crate::model::{Connection, External};
use crate::net;
use std::collections::BTreeMap;
use std::time::Duration;

pub const SERVICE: &str = "ipify.org";
const URLS: [(u8, &str); 2] = [
    (4, "https://api.ipify.org?format=json"),
    (6, "https://api6.ipify.org?format=json"),
];

fn ask(agent: &ureq::Agent, url: &str, version: u8) -> Result<String, String> {
    let resp = agent.get(url).header("User-Agent", "RustyFritz").call();
    let body = match resp {
        Ok(mut r) => r
            .body_mut()
            .read_to_string()
            .map_err(|_| "keine Antwort".to_string())?,
        Err(ureq::Error::Timeout(_)) => return Err("keine Antwort".into()),
        Err(e) => {
            if version == 6 {
                return Err("keine IPv6-Verbindung ins Internet".into());
            }
            return Err(format!("nicht erreichbar ({e})"));
        }
    };
    let js: serde_json::Value =
        serde_json::from_str(&body).map_err(|_| "ungültige Antwort".to_string())?;
    let ip = js.get("ip").and_then(|v| v.as_str()).unwrap_or("");
    let addr = net::ip(ip).ok_or_else(|| "ungültige Antwort".to_string())?;
    if net::version(&addr) != version {
        return Err(format!("lieferte eine IPv{}-Adresse", net::version(&addr)));
    }
    Ok(addr.to_string())
}

pub fn fetch() -> External {
    let agent: ureq::Agent = ureq::Agent::config_builder()
        .timeout_global(Some(Duration::from_secs(8)))
        .build()
        .into();
    let mut out = External {
        time: chrono::Local::now(),
        ipv4: None,
        ipv6: None,
        errors: BTreeMap::new(),
    };
    for (version, url) in URLS {
        match ask(&agent, url, version) {
            Ok(ip) => {
                if version == 4 {
                    out.ipv4 = Some(ip)
                } else {
                    out.ipv6 = Some(ip)
                }
            }
            Err(e) => {
                out.errors.insert(format!("ipv{version}"), e);
            }
        }
    }
    out
}

/// Erklärende Hinweise: Wie hängen die Adressen mit denen der FRITZ!Box zusammen?
pub fn describe(ext: &External, conn: Option<&Connection>) -> BTreeMap<&'static str, String> {
    let mut hints = BTreeMap::new();
    if let Some(v4) = &ext.ipv4 {
        let text = match conn {
            Some(c) if *v4 == c.ipv4 => "entspricht der öffentlichen IPv4-Adresse der FRITZ!Box",
            Some(c) if c.ipv4_mode == "none" => "gemeinsam genutzte Adresse des Anbieters (DS-Lite) – die FRITZ!Box selbst kennt sie nicht",
            Some(c) if c.ipv4_mode == "cgnat" => "Adresse des Anbieters hinter Carrier-NAT",
            _ => "weicht von der Adresse der FRITZ!Box ab (z. B. VPN aktiv?)",
        };
        hints.insert("ipv4", text.to_string());
    }
    if let Some(v6) = &ext.ipv6 {
        let prefix = conn.map(|c| c.ipv6_prefix.as_str()).unwrap_or("");
        let in_prefix = !prefix.is_empty()
            && net::ip(v6)
                .map(|a| net::in_net_str(&a, prefix))
                .unwrap_or(false);
        if in_prefix {
            hints.insert(
                "ipv6",
                "Adresse dieses Rechners aus deinem Heimnetz-Präfix".into(),
            );
        } else if conn.map(|c| c.ipv6 == *v6).unwrap_or(false) {
            hints.insert("ipv6", "Adresse der FRITZ!Box selbst".into());
        } else if !prefix.is_empty() {
            hints.insert(
                "ipv6",
                "liegt nicht in deinem Heimnetz-Präfix (z. B. VPN aktiv?)".into(),
            );
        }
    }
    hints
}
