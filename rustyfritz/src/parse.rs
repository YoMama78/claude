//! Tolerante Parser für die Antworten der FRITZ!Box (TR-064-XML, data.lua, query.lua).
//!
//! Die Weboberflächen-Seiten sind keine offizielle API und ändern sich mit FRITZ!OS-Updates,
//! deshalb wird hier großzügig gelesen – genau wie in FritzInfo.

use crate::model::*;
use crate::net;
use chrono::{Datelike, NaiveDateTime};
use regex::Regex;
use serde_json::{Map, Value};
use std::sync::LazyLock;

// ================================================================ Werte
/// Beliebiger JSON-Wert als Text (wie Pythons str(), aber null -> "").
pub fn jstr(v: &Value) -> String {
    match v {
        Value::Null => String::new(),
        Value::String(s) => s.clone(),
        Value::Bool(b) => {
            if *b {
                "True".into()
            } else {
                "False".into()
            }
        }
        Value::Number(n) => n.to_string(),
        other => other.to_string(),
    }
}

/// „leer“ im Sinne von FritzInfo: null oder "".
pub fn is_blank(v: Option<&Value>) -> bool {
    match v {
        None | Some(Value::Null) => true,
        Some(Value::String(s)) => s.is_empty(),
        _ => false,
    }
}

pub fn int_str(s: &str) -> Option<i64> {
    let t = s.trim().replace(',', ".");
    if let Ok(i) = t.parse::<i64>() {
        return Some(i);
    }
    t.parse::<f64>()
        .ok()
        .filter(|f| f.is_finite())
        .map(|f| f.trunc() as i64)
}

pub fn to_int(v: &Value) -> Option<i64> {
    match v {
        Value::Number(n) => n.as_i64().or_else(|| n.as_f64().map(|f| f.trunc() as i64)),
        Value::Bool(b) => Some(*b as i64),
        Value::Null => None,
        other => int_str(&jstr(other)),
    }
}

static NUM: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"-?\d+(?:[.,]\d+)?").unwrap());

pub fn float_str(s: &str) -> Option<f64> {
    let t = s.trim().replace(',', ".");
    if let Ok(f) = t.parse::<f64>() {
        return Some(f);
    }
    NUM.find(s)
        .and_then(|m| m.as_str().replace(',', ".").parse().ok())
}

pub fn to_float(v: &Value) -> Option<f64> {
    match v {
        Value::Null => None,
        Value::Number(n) => n.as_f64(),
        other => float_str(&jstr(other)),
    }
}

/// „1“, „true“, „on“ … -> Some(true); „0“, „false“ … -> Some(false); sonst None
pub fn flag(v: &Value) -> Option<bool> {
    if let Value::Bool(b) = v {
        return Some(*b);
    }
    match jstr(v).trim().to_lowercase().as_str() {
        "1" | "true" | "yes" | "on" => Some(true),
        "0" | "false" | "no" | "off" => Some(false),
        _ => None,
    }
}

fn is_ip_value(v: &Value) -> bool {
    matches!(v, Value::String(s) if net::ip(s).is_some())
}

// ======================================================== XML-Felder
/// Felder eines XML-Elements (Name ohne Namensraum -> Text), Reihenfolge bleibt erhalten.
#[derive(Debug, Clone, Default)]
pub struct Fields(pub Vec<(String, String)>);

impl Fields {
    pub fn get(&self, key: &str) -> Option<&str> {
        self.0
            .iter()
            .find(|(k, _)| k == key)
            .map(|(_, v)| v.as_str())
    }
    pub fn s(&self, key: &str) -> String {
        self.get(key).unwrap_or("").to_string()
    }
    pub fn int(&self, key: &str) -> Option<i64> {
        self.get(key).and_then(int_str)
    }
    pub fn int0(&self, key: &str) -> i64 {
        self.int(key).unwrap_or(0)
    }
    /// erster nicht leerer Wert
    pub fn pick(&self, keys: &[&str]) -> String {
        keys.iter()
            .filter_map(|k| self.get(k))
            .find(|v| !v.is_empty())
            .unwrap_or("")
            .to_string()
    }
    pub fn strip_prefix(&self, prefix: &str) -> Fields {
        Fields(
            self.0
                .iter()
                .map(|(k, v)| (k.strip_prefix(prefix).unwrap_or(k).to_string(), v.clone()))
                .collect(),
        )
    }
    /// Werte aus `other` überschreiben, sofern nicht leer.
    pub fn merged(&self, other: &Fields) -> Fields {
        let mut out = self.clone();
        for (k, v) in &other.0 {
            if v.is_empty() {
                continue;
            }
            if let Some(e) = out.0.iter_mut().find(|(ek, _)| ek == k) {
                e.1 = v.clone();
            } else {
                out.0.push((k.clone(), v.clone()));
            }
        }
        out
    }
    pub fn to_json(&self) -> Value {
        Value::Object(
            self.0
                .iter()
                .map(|(k, v)| (k.clone(), Value::String(v.clone())))
                .collect(),
        )
    }
}

pub fn xml_fields(node: roxmltree::Node) -> Fields {
    Fields(
        node.children()
            .filter(|c| c.is_element())
            .map(|c| {
                (
                    c.tag_name().name().to_string(),
                    c.text().unwrap_or("").trim().to_string(),
                )
            })
            .collect(),
    )
}

pub fn parse_xml(text: &str) -> Result<roxmltree::Document<'_>> {
    roxmltree::Document::parse(text)
        .map_err(|e| FritzError::General(format!("Ungültige XML-Antwort der FRITZ!Box: {e}")))
}

/// <List><Item><A>1</A>…</Item>…</List> -> Liste von Feldern
pub fn items(xml: &str) -> Result<Vec<Fields>> {
    let doc = parse_xml(xml)?;
    Ok(doc
        .descendants()
        .filter(|n| n.is_element() && n.tag_name().name() == "Item")
        .map(xml_fields)
        .collect())
}

// ================================================================== DNS
pub const DNS_STATE: &[(&str, &str)] = &[
    ("best", "aktuell genutzt für Standardanfragen"),
    ("enabled", ""),
    ("1", ""),
    ("active", ""),
    ("disabled", "deaktiviert"),
    ("0", "deaktiviert"),
    ("unreachable", "nicht erreichbar"),
    ("failed", "gestört"),
];

pub fn dns_state_text(state: &str) -> String {
    let low = state.to_lowercase();
    DNS_STATE
        .iter()
        .find(|(k, _)| *k == low)
        .map(|(_, v)| v.to_string())
        .unwrap_or_else(|| state.to_string())
}

pub fn parse_dns(js: &Value) -> DnsInfo {
    let mut servers: Vec<DnsServer> = Vec::new();
    if let Some(list) = js.get("servers").and_then(Value::as_array) {
        for e in list {
            let Some(o) = e.as_object() else { continue };
            let addr = o
                .get("addr")
                .map(jstr)
                .unwrap_or_default()
                .trim()
                .to_string();
            if addr.is_empty() {
                continue;
            }
            let ip = net::ip(&addr);
            let state = o
                .get("state")
                .map(jstr)
                .unwrap_or_default()
                .trim()
                .to_string();
            let entry = DnsServer {
                version: ip.as_ref().map(net::version),
                dot: o.get("dot").and_then(flag),
                best: state.to_lowercase() == "best",
                domains: o
                    .get("domains")
                    .map(jstr)
                    .unwrap_or_default()
                    .trim()
                    .to_string(),
                state,
                count: 1,
                addr,
                ..Default::default()
            };
            // doppelte Einträge zusammenfassen (z. B. als DNS- und als DoT-Server)
            if let Some(same) = servers
                .iter_mut()
                .find(|x| x.addr.eq_ignore_ascii_case(&entry.addr) && x.domains == entry.domains)
            {
                same.count += 1;
                same.best = same.best || entry.best;
                if let Some(d) = entry.dot {
                    same.dot = Some(same.dot.unwrap_or(false) || d);
                }
                continue;
            }
            servers.push(entry);
        }
    }
    let get = |k: &str| js.get(k).map(jstr).unwrap_or_default();
    let fqdns = Regex::new(r"[\s,;]+")
        .unwrap()
        .split(&get("dot_fqdns"))
        .map(|x| x.trim().to_string())
        .filter(|x| !x.is_empty())
        .collect();
    let configured = ["v4_first", "v4_second", "v6_first", "v6_second"]
        .iter()
        .map(|k| get(k).trim().to_string())
        .filter(|c| !c.is_empty() && c != "0.0.0.0" && c != "::")
        .collect();
    DnsInfo {
        servers,
        dot_enabled: js.get("dot_enabled").and_then(flag),
        dot_names: fqdns,
        dot_strict: js.get("dot_strict").and_then(flag),
        dot_fallback: js.get("dot_fallback").and_then(flag),
        configured,
        error: None,
    }
}

/// Bei aktivem DoT führt die Box eine eingetragene Adresse, die zugleich DoT-Server ist,
/// zweimal in der Serverliste. Die Box-Oberfläche zeigt sie dann als „verschlüsselt mit DoT“.
pub fn apply_dot_duplicates(info: &mut DnsInfo) {
    if info.dot_enabled == Some(true) {
        for s in info.servers.iter_mut() {
            if s.count > 1 && s.dot != Some(true) {
                s.dot = Some(true);
                s.dot_source = "doppelt gelistet".into();
            }
        }
    }
}

const DOT_WORDS: &[&str] = &["dot", "tls", "verschlüssel", "encrypt"];
static DOT_LINE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^\s*([0-9a-fA-F:.]+)\s*(?:\((.*)\))?\s*$").unwrap());

/// Durchsucht beliebiges JSON nach Einträgen mit IP-Adresse und DoT-Kennzeichen.
pub fn find_dot_flags(obj: &Value) -> Map<String, Value> {
    fn set(out: &mut Map<String, Value>, a: &str, f: bool) {
        let old = out.get(a).and_then(Value::as_bool).unwrap_or(false);
        out.insert(a.to_string(), Value::Bool(old || f));
    }
    fn visit(o: &Value, out: &mut Map<String, Value>) {
        match o {
            Value::Object(m) => {
                let mut addrs: Vec<String> = Vec::new();
                for v in m.values() {
                    if is_ip_value(v) {
                        let a = jstr(v).to_lowercase();
                        if !addrs.contains(&a) {
                            addrs.push(a);
                        }
                    }
                }
                // Nur Einträge mit genau EINER Adresse zählen – Blöcke mit mehreren Adressen
                // sind Einstellungen, deren Schalter nicht für den einzelnen Server gilt.
                if addrs.len() == 1 {
                    let mut fl: Option<bool> = None;
                    for (k, v) in m {
                        let kl = k.to_lowercase();
                        if ["dot", "tls", "encrypt", "secure"]
                            .iter()
                            .any(|w| kl.contains(w))
                        {
                            if let Some(f) = flag(v) {
                                fl = Some(f);
                            }
                        } else if let Value::String(s) = v {
                            if net::ip(s).is_none() {
                                let low = s.to_lowercase();
                                if DOT_WORDS.iter().any(|w| low.contains(w)) {
                                    fl = Some(true);
                                }
                            }
                        }
                    }
                    if let Some(f) = fl {
                        set(out, &addrs[0], f);
                    }
                }
                for v in m.values() {
                    visit(v, out);
                }
            }
            Value::Array(a) => a.iter().for_each(|v| visit(v, out)),
            Value::String(s) => {
                // z. B. „86.54.11.13 (verschlüsselt mit DoT)“
                if let Some(c) = DOT_LINE.captures(s) {
                    let a = c[1].to_lowercase();
                    if net::ip(&a).is_some() {
                        let note = c.get(2).map(|m| m.as_str().to_lowercase());
                        let dot = note
                            .as_ref()
                            .map(|n| DOT_WORDS.iter().any(|w| n.contains(w)))
                            .unwrap_or(false);
                        if note.is_some() || !out.contains_key(&a) {
                            set(out, &a, dot);
                        }
                    }
                }
            }
            _ => {}
        }
    }
    let mut out = Map::new();
    visit(obj, &mut out);
    out
}

/// Diagnose-Rohdaten kürzen (große Listen/Strings).
pub fn shorten(v: &Value, depth: usize) -> Value {
    if depth > 6 {
        return Value::String("…".into());
    }
    match v {
        Value::Object(m) => Value::Object(
            m.iter()
                .take(60)
                .map(|(k, v)| (k.clone(), shorten(v, depth + 1)))
                .collect(),
        ),
        Value::Array(a) => Value::Array(a.iter().take(25).map(|v| shorten(v, depth + 1)).collect()),
        Value::String(s) if s.chars().count() > 300 => {
            Value::String(s.chars().take(300).collect::<String>() + "…")
        }
        other => other.clone(),
    }
}

// =========================================================== Adressen
/// Carrier-NAT und private Bereiche (RFC 6598, RFC 1918)
const NON_PUBLIC_V4: &[&str] = &[
    "100.64.0.0/10",
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
];

/// Adressen nach ihrem tatsächlichen Typ einsortieren. Bei DS-Lite liefert TR-064 in
/// NewExternalIPAddress die IPv6-Adresse oder 0.0.0.0.
pub fn normalize_addresses(c: &mut Connection) {
    let mut ip4 = net::ip(&c.ipv4);
    if let Some(a) = ip4 {
        if a.is_ipv6() {
            if c.ipv6.is_empty() {
                c.ipv6 = a.to_string();
            }
            ip4 = None;
        }
    }
    if ip4.map(|a| a.is_unspecified()).unwrap_or(false) {
        ip4 = None;
    }
    c.ipv4 = ip4.map(|a| a.to_string()).unwrap_or_default();
    c.ipv4_mode = match ip4 {
        None => "none",
        Some(a) if NON_PUBLIC_V4.iter().any(|n| net::in_net_str(&a, n)) => "cgnat",
        Some(_) => "public",
    }
    .into();
    let mut all: Vec<String> = Vec::new();
    for d in c.dns4.iter().chain(c.dns6.iter()) {
        if !all.contains(d) {
            all.push(d.clone());
        }
    }
    c.dns4 = all
        .iter()
        .filter(|d| net::ip(d).map(|a| a.is_ipv4()).unwrap_or(false))
        .cloned()
        .collect();
    c.dns6 = all
        .iter()
        .filter(|d| net::ip(d).map(|a| a.is_ipv6()).unwrap_or(false))
        .cloned()
        .collect();
}

// ============================================================== System
/// „54,53,53,…“ -> [54.0, 53.0, …] (erster Wert = aktuellster)
pub fn series(v: Option<&Value>) -> Vec<f64> {
    let Some(v) = v else { return vec![] };
    let s = jstr(v);
    if s.is_empty() || s == "er" {
        return vec![];
    }
    s.split(',').filter_map(float_str).collect()
}

// ================================================================= WLAN
pub fn band_text(v: &str) -> Option<&'static str> {
    let low = v
        .trim()
        .to_lowercase()
        .replace("ghz", "")
        .replace("mhz", "");
    match low.trim() {
        "2400" | "2.4" | "2,4" => Some("2,4 GHz"),
        "5000" | "5" => Some("5 GHz"),
        "6000" | "6" => Some("6 GHz"),
        _ => None,
    }
}

/// Frequenzband aus einem Geräte-Eintrag, falls die Box es dort mitliefert.
pub fn item_band(d: &Fields) -> Option<&'static str> {
    d.0.iter().find_map(|(k, v)| {
        let kl = k.to_lowercase();
        if kl.contains("band") || kl.contains("frequency") {
            band_text(v)
        } else {
            None
        }
    })
}

pub fn wlan_band(info: &Fields, idx: u32) -> String {
    for (k, v) in &info.0 {
        if k.contains("FrequencyBand") {
            if let Some(b) = band_text(v) {
                return b.into();
            }
        }
    }
    let ch = info.int0("NewChannel");
    if ch != 0 {
        return if ch <= 14 { "2,4 GHz" } else { "5 GHz" }.into();
    }
    match idx {
        1 => "2,4 GHz",
        2 => "5 GHz",
        _ => "",
    }
    .into()
}

/// WLAN-Zusatzwerte eines Geräts (werden über den Host-Eintrag gelegt)
#[derive(Debug, Clone, Default)]
pub struct WlanDevice {
    pub signal: Option<i64>,
    pub wlan_speed: Option<i64>,
    pub standard: String,
    pub band: String,
    pub ssid: String,
    pub channel_width: String,
}

pub fn wlan_device(d: &Fields, band: Option<&str>, ssid: &str) -> WlanDevice {
    WlanDevice {
        signal: int_str(&d.pick(&["X_AVM-DE_SignalStrength", "SignalStrength"])),
        wlan_speed: int_str(&d.pick(&["X_AVM-DE_Speed", "Speed"])),
        standard: d.pick(&[
            "X_AVM-DE_Standard",
            "Standard",
            "X_AVM-DE_AssociatedDeviceStandard",
        ]),
        band: band.unwrap_or("").to_string(),
        ssid: ssid.to_string(),
        channel_width: d.pick(&["X_AVM-DE_ChannelWidth", "ChannelWidth"]),
    }
}

// =============================================================== DOCSIS
/// Zielfeld -> mögliche Schlüssel (in absteigender Priorität). Ältere FRITZ!OS-Versionen
/// nennen die Modulation „type“ und haben zusätzlich „channel“.
const DOCSIS_FIELDS: &[(&str, &[&str])] = &[
    ("id", &["channelID", "channelId", "channel"]),
    ("freq", &["frequency"]),
    ("power", &["powerLevel"]),
    ("modulation", &["modulation", "type"]),
    ("mse", &["mse"]),
    ("mer", &["mer"]),
    ("latency", &["latency"]),
    ("corr", &["corrErrors"]),
    ("noncorr", &["nonCorrErrors"]),
    ("multiplex", &["multiplex"]),
    ("fft", &["fft"]),
    ("plc", &["plc"]),
];

static K_QAM: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^(\d+)K$").unwrap());

fn freq_mhz(v: &Value) -> Option<f64> {
    let f = to_float(v)?;
    Some(if f > 1e5 { f / 1e6 } else { f })
}

fn channel(ch: &Map<String, Value>, version: &str) -> Channel {
    let mut n = Channel {
        version: version.into(),
        ..Default::default()
    };
    let mut used: Vec<&str> = Vec::new();
    for (target, keys) in DOCSIS_FIELDS {
        for k in *keys {
            let v = ch.get(*k);
            if is_blank(v) {
                continue;
            }
            let v = v.unwrap();
            used.push(k);
            match *target {
                "id" => n.id = Some(jstr(v)),
                "freq" => {
                    n.freq = Some(jstr(v));
                    n.freq_mhz = freq_mhz(v);
                }
                "power" => n.power = to_float(v),
                "modulation" => {
                    let m = jstr(v);
                    n.modulation = Some(match K_QAM.captures(&m) {
                        Some(c) => format!("{}QAM", c[1].parse::<i64>().unwrap_or(0) * 1024),
                        None => m,
                    });
                }
                "mse" => n.mse = to_float(v),
                "mer" => n.mer = to_float(v),
                "latency" => n.latency = to_float(v),
                "corr" => n.corr = Some(to_int(v).unwrap_or(0)),
                "noncorr" => n.noncorr = Some(to_int(v).unwrap_or(0)),
                "multiplex" => n.multiplex = Some(jstr(v)),
                "fft" => n.fft = Some(jstr(v)),
                "plc" => n.plc = Some(jstr(v)),
                _ => {}
            }
            break;
        }
    }
    n.extra = ch
        .iter()
        .filter(|(k, _)| !used.contains(&k.as_str()))
        .map(|(k, v)| (k.clone(), v.clone()))
        .collect();
    n
}

pub fn parse_docsis(data: &Value) -> Docsis {
    let mut out = Docsis::default();
    for (key, ds) in [("channelDs", true), ("channelUs", false)] {
        let mut list: Vec<Channel> = Vec::new();
        let groups: Vec<(String, &Value)> = match data.get(key) {
            Some(Value::Object(m)) => m.iter().map(|(k, v)| (k.clone(), v)).collect(),
            Some(v @ Value::Array(_)) => vec![("docsis30".into(), v)],
            _ => vec![],
        };
        for (ver_key, channels) in groups {
            let Some(arr) = channels.as_array() else {
                continue;
            };
            let version = if ver_key.contains("31") { "3.1" } else { "3.0" };
            for ch in arr {
                if let Some(o) = ch.as_object() {
                    list.push(channel(o, version));
                }
            }
        }
        list.sort_by(|a, b| {
            a.freq_mhz
                .unwrap_or(0.0)
                .partial_cmp(&b.freq_mhz.unwrap_or(0.0))
                .unwrap_or(std::cmp::Ordering::Equal)
                .then_with(|| {
                    a.id.clone()
                        .unwrap_or_default()
                        .cmp(&b.id.clone().unwrap_or_default())
                })
        });
        if ds {
            out.ds = list
        } else {
            out.us = list
        }
    }
    out
}

// =========================================================== Ereignisse
pub fn log_group(group: &str) -> Option<&'static str> {
    Some(match group {
        "sys" => "System",
        "net" => "Internet",
        "fon" => "Telefonie",
        "wlan" => "WLAN",
        "usb" => "USB",
        "lan" => "Netzwerk",
        "dect" => "DECT",
        "smart" => "Smart Home",
        _ => return None,
    })
}

fn capitalize(s: &str) -> String {
    let mut c = s.chars();
    match c.next() {
        Some(f) => f.to_uppercase().collect::<String>() + &c.as_str().to_lowercase(),
        None => String::new(),
    }
}

pub fn parse_dt(date: &str, tm: &str) -> Option<NaiveDateTime> {
    let s = format!("{date} {tm}");
    let s = s.trim();
    // %y vor %Y: „11.12.26“ ist zweistellig; vierstellige Jahre fallen auf das zweite Format
    for fmt in ["%d.%m.%y %H:%M:%S", "%d.%m.%Y %H:%M:%S", "%d.%m.%y %H:%M"] {
        if let Ok(dt) = NaiveDateTime::parse_from_str(s, fmt) {
            // „26“ mit %Y wäre das Jahr 26 – abfangen
            if fmt.contains("%Y") && dt.year() < 100 {
                continue;
            }
            return Some(dt);
        }
    }
    None
}

pub fn guess_category(msg: &str) -> String {
    let m = msg.to_lowercase();
    let any = |ws: &[&str]| ws.iter().any(|w| m.contains(w));
    if any(&["wlan", "wi-fi", "wifi"]) {
        "WLAN"
    } else if any(&[
        "internet", "docsis", "kabel", "ipv6", "ipv4", "dns", "pppoe", "cable",
    ]) {
        "Internet"
    } else if any(&["telefon", "anruf", "rufnummer", "sip", "dect"]) {
        "Telefonie"
    } else if m.contains("usb") {
        "USB"
    } else {
        "System"
    }
    .into()
}

fn event(
    date: String,
    time: String,
    text: String,
    group: String,
    code: String,
    fallback: impl Fn(&str) -> String,
) -> Event {
    let category = log_group(&group).map(String::from).unwrap_or_else(|| {
        let c = capitalize(&group);
        if c.is_empty() {
            fallback(&text)
        } else {
            c
        }
    });
    Event {
        dt: parse_dt(&date, &time),
        date,
        time,
        text,
        group,
        category,
        code,
    }
}

pub fn parse_log(data: &Value) -> Vec<Event> {
    let mut entries = match data {
        Value::Object(m) => m.get("log").cloned().unwrap_or(Value::Null),
        other => other.clone(),
    };
    if let Value::Object(m) = &entries {
        entries = m
            .get("log")
            .filter(|v| !is_blank(Some(v)))
            .or_else(|| m.get("entries").filter(|v| !is_blank(Some(v))))
            .cloned()
            .unwrap_or_else(|| Value::Array(m.values().cloned().collect()));
    }
    let mut out = Vec::new();
    for e in entries.as_array().into_iter().flatten() {
        let (date, tm, msg, code, group) = match e {
            Value::Object(o) => {
                let g = |k: &str| o.get(k).map(jstr).unwrap_or_default();
                let msg = if is_blank(o.get("msg")) {
                    g("text")
                } else {
                    g("msg")
                };
                let code = o
                    .get("id")
                    .or_else(|| o.get("code"))
                    .map(jstr)
                    .unwrap_or_default();
                (g("date"), g("time"), msg, code, g("group"))
            }
            Value::Array(a) if a.len() >= 3 => (
                jstr(&a[0]),
                jstr(&a[1]),
                jstr(&a[2]),
                a.get(3).map(jstr).unwrap_or_default(),
                a.get(4).map(jstr).unwrap_or_default(),
            ),
            _ => continue,
        };
        out.push(event(date, tm, msg, group, code, |_| "System".into()));
    }
    out
}

/// <DeviceLog><Event><id/><group/><date/><time/><msg/></Event>…</DeviceLog>
pub fn parse_log_xml(xml: &str) -> Result<Vec<Event>> {
    let doc = parse_xml(xml)?;
    Ok(doc
        .descendants()
        .filter(|n| n.is_element() && n.tag_name().name() == "Event")
        .map(|n| {
            let f = xml_fields(n);
            event(
                f.s("date"),
                f.s("time"),
                f.s("msg"),
                f.s("group"),
                f.s("id"),
                guess_category,
            )
        })
        .collect())
}

static LOG_LINE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"^(\d{2}\.\d{2}\.\d{2,4})\s+(\d{2}:\d{2}(?::\d{2})?)\s+(.*)$").unwrap()
});

pub fn parse_plain_log(text: &str) -> Vec<Event> {
    let mut out: Vec<Event> = Vec::new();
    for line in text.lines() {
        let l = line.trim();
        match LOG_LINE.captures(l) {
            Some(c) => {
                let msg = c[3].to_string();
                out.push(Event {
                    dt: parse_dt(&c[1], &c[2]),
                    date: c[1].into(),
                    time: c[2].into(),
                    category: guess_category(&msg),
                    text: msg,
                    ..Default::default()
                });
            }
            None => {
                if let Some(last) = out.last_mut() {
                    if !l.is_empty() {
                        last.text.push(' ');
                        last.text.push_str(l);
                    }
                }
            }
        }
    }
    out
}

// ========================================================= Onlinezähler
pub const PERIODS: &[(&str, &str)] = &[
    ("Today", "Heute"),
    ("Yesterday", "Gestern"),
    ("ThisWeek", "Aktuelle Woche"),
    ("ThisMonth", "Aktueller Monat"),
    ("LastMonth", "Vormonat"),
];

pub const STORAGE_TYPES: &[(&str, &str)] = &[
    ("internal_storage", "FRITZ!Box"),
    ("usb_storage", "USB-Speicher"),
    ("usb", "USB-Speicher"),
    ("online_storage", "Online-Speicher"),
    ("webdav", "Online-Speicher"),
];

/// Mögliche REST-Pfade des Onlinezählers ab FRITZ!OS 8.25 (nicht dokumentiert).
pub const REST_USAGE_PATHS: &[&str] = &[
    "generic/netcnt",
    "generic/netCnt",
    "generic/inetstat",
    "generic/onlinecounter",
    "monitor/counter",
    "netcnt",
];

fn bytes(d: &Map<String, Value>, name: &str) -> Option<u64> {
    let hi = d.get(&format!("{name}High"));
    let lo = d.get(&format!("{name}Low"));
    if hi.is_none() && lo.is_none() {
        return None;
    }
    let h = hi.and_then(to_int).unwrap_or(0).max(0) as u64;
    let l = lo.and_then(to_int).unwrap_or(0).max(0) as u64;
    Some(h * (1u64 << 32) + l)
}

fn is_period(d: &Map<String, Value>) -> bool {
    let keys: Vec<String> = d.keys().map(|k| k.to_lowercase()).collect();
    keys.iter().any(|k| k.starts_with("bytessent"))
        || (keys
            .iter()
            .any(|k| k.contains("sent") || k == "tx" || k == "upload")
            && keys
                .iter()
                .any(|k| k.contains("rec") || k == "rx" || k == "download"))
}

fn find_periods(obj: &Value, found: &mut Vec<(String, Map<String, Value>)>) {
    match obj {
        Value::Object(m) => {
            for (k, v) in m {
                match v {
                    Value::Object(inner) if is_period(inner) => {
                        if !found.iter().any(|(fk, _)| fk == k) {
                            found.push((k.clone(), inner.clone()));
                        }
                    }
                    _ => find_periods(v, found),
                }
            }
        }
        Value::Array(a) => a.iter().for_each(|v| find_periods(v, found)),
        _ => {}
    }
}

pub fn parse_netcnt(data: &Value) -> Usage {
    let mut found = Vec::new();
    find_periods(data, &mut found);
    let rank = |k: &str| {
        PERIODS
            .iter()
            .position(|(p, _)| p.eq_ignore_ascii_case(k))
            .unwrap_or(99)
    };
    found.sort_by_key(|(k, _)| rank(k)); // stabil wie Pythons sorted()
    let mut periods = Vec::new();
    for (key, d) in found {
        let label = PERIODS
            .iter()
            .find(|(p, _)| p.eq_ignore_ascii_case(&key))
            .map(|(_, l)| l.to_string())
            .unwrap_or_else(|| key.clone());
        let (mut rx, mut tx) = (bytes(&d, "BytesReceived"), bytes(&d, "BytesSent"));
        if rx.is_none() && tx.is_none() {
            // anderes Format: erstes passendes Zahlenfeld
            for (k, v) in &d {
                let kl = k.to_lowercase();
                if rx.is_none() && (kl.contains("rec") || kl == "rx" || kl == "download") {
                    rx = to_int(v).map(|x| x.max(0) as u64);
                }
                if tx.is_none() && (kl.contains("sent") || kl == "tx" || kl == "upload") {
                    tx = to_int(v).map(|x| x.max(0) as u64);
                }
            }
        }
        let mut online = None;
        let mut conns = None;
        for (k, v) in &d {
            let kl = k.to_lowercase();
            if kl.contains("time") {
                online = if v.is_null() { None } else { Some(jstr(v)) };
            }
            if kl.contains("conn") {
                conns = to_int(v);
            }
        }
        periods.push(Period {
            key,
            label,
            rx: rx.unwrap_or(0),
            tx: tx.unwrap_or(0),
            online,
            connections: conns,
        });
    }
    Usage {
        periods,
        source: String::new(),
    }
}

/// Lookup in einer (Schlüssel, Text)-Tabelle
pub fn lookup<'a>(table: &'a [(&'a str, &'a str)], key: &str) -> Option<&'a str> {
    table.iter().find(|(k, _)| *k == key).map(|(_, v)| *v)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn docsis() {
        let js = json!({"channelUs": {"docsis31": [{"powerLevel": "40.0", "type": "4K", "channel": 2, "channelID": 9, "frequency": "29.8 - 64.8"}]},
            "channelDs": {"docsis30": [{"type": "256QAM", "corrErrors": 12, "mse": "-37.6", "powerLevel": "5.4", "channel": 1, "nonCorrErrors": 0, "latency": 0.32, "channelID": 10, "frequency": "602.000"}]}});
        let d = parse_docsis(&js);
        assert_eq!(d.ds[0].id.as_deref(), Some("10"));
        assert_eq!(d.ds[0].power, Some(5.4));
        assert_eq!(d.ds[0].mse, Some(-37.6));
        assert_eq!(d.ds[0].corr, Some(12));
        assert_eq!(d.us[0].modulation.as_deref(), Some("4096QAM"));
        assert_eq!(d.us[0].freq_mhz, Some(29.8));
        assert_eq!(d.us[0].version, "3.1");
        assert!(d.ds[0].extra.contains_key("channel"));
    }

    #[test]
    fn log() {
        let js = json!({"log": [{"date": "11.12.26", "time": "14:01:02", "msg": "Kabel neu.", "group": "net", "id": 10},
                                ["11.12.26", "13:00:00", "System gestartet", 5, "sys"]]});
        let ev = parse_log(&js);
        assert_eq!(ev.len(), 2);
        assert_eq!(ev[0].category, "Internet");
        assert_eq!(ev[1].code, "5");
        assert_eq!(
            ev[0].dt.unwrap().format("%Y-%m-%d").to_string(),
            "2026-12-11"
        );
        let p = parse_plain_log("11.12.26 14:00:01 Internetverbindung hergestellt.\nweiter\n11.12.2026 13:58:00 WLAN-Gerät angemeldet.");
        assert_eq!(p.len(), 2);
        assert!(p[0].text.ends_with("weiter"));
        assert_eq!(p[1].category, "WLAN");
        assert_eq!(p[1].dt.unwrap().format("%Y").to_string(), "2026");
    }

    #[test]
    fn netcnt() {
        let js = json!({"data": {"Yesterday": {"BytesSentHigh": "1", "BytesSentLow": "0", "BytesReceivedHigh": "10", "BytesReceivedLow": "0"},
                                 "Today": {"BytesSentHigh": "0", "BytesSentLow": "1500000000", "BytesReceivedHigh": "3", "BytesReceivedLow": "100", "OnlineTime": 75}}});
        let u = parse_netcnt(&js);
        assert_eq!(u.periods[0].key, "Today");
        assert_eq!(u.periods[0].tx, 1_500_000_000);
        assert_eq!(u.periods[0].rx, 3 * (1u64 << 32) + 100);
        assert_eq!(u.periods[0].online.as_deref(), Some("75"));
        assert_eq!(u.periods[1].label, "Gestern");
    }

    #[test]
    fn dns() {
        let js = json!({"servers": [{"addr": "2a13:1001::86:54:11:13", "dot": "", "state": "best"},
                                    {"addr": "2a13:1001::86:54:11:13", "dot": "", "state": "1"},
                                    {"addr": "1.1.1.1", "dot": "0"}],
                        "dot_enabled": "1", "dot_fqdns": "noads.joindns4.eu, one.one.one.one", "v4_first": "0.0.0.0"});
        let mut d = parse_dns(&js);
        assert_eq!(d.servers.len(), 2);
        assert!(d.servers[0].best);
        assert_eq!(d.servers[0].dot, None);
        apply_dot_duplicates(&mut d);
        assert_eq!(d.servers[0].dot, Some(true));
        assert_eq!(d.servers[1].dot, Some(false));
        assert_eq!(d.dot_names.len(), 2);
        assert!(d.configured.is_empty());
    }

    #[test]
    fn dot_flags() {
        let js = json!({"a": {"ip": "86.54.11.13", "dotEnabled": "1"},
                        "b": {"x": "1.1.1.1", "y": "9.9.9.9", "dot": "1"},
                        "c": ["8.8.8.8 (verschlüsselt mit DoT)", "8.8.4.4"]});
        let f = find_dot_flags(&js);
        assert_eq!(f.get("86.54.11.13"), Some(&Value::Bool(true)));
        // Schalter eines Blocks mit mehreren Adressen gilt nicht für den einzelnen Server
        assert_eq!(f.get("1.1.1.1"), Some(&Value::Bool(false)));
        assert_eq!(f.get("8.8.8.8"), Some(&Value::Bool(true)));
        assert_eq!(f.get("8.8.4.4"), Some(&Value::Bool(false)));
    }

    #[test]
    fn adressen() {
        let mut c = Connection {
            ipv4: "2001:db8::1".into(),
            dns4: vec!["1.1.1.1".into(), "2620:fe::fe".into()],
            ..Default::default()
        };
        normalize_addresses(&mut c);
        assert_eq!(c.ipv4_mode, "none");
        assert_eq!(c.ipv6, "2001:db8::1");
        assert_eq!(c.dns6, vec!["2620:fe::fe".to_string()]);
        let mut c = Connection {
            ipv4: "100.70.1.2".into(),
            ..Default::default()
        };
        normalize_addresses(&mut c);
        assert_eq!(c.ipv4_mode, "cgnat");
    }
}
