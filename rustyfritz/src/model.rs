//! Datenmodell: Fehlerarten und alle Werte, die die FRITZ!Box liefert.

use chrono::{DateTime, Local, NaiveDateTime};
use serde::Serialize;
use std::collections::BTreeMap;
use std::fmt;

/// Fehler bei der Kommunikation mit der FRITZ!Box.
#[derive(Debug, Clone)]
pub enum FritzError {
    /// Allgemeiner Fehler
    General(String),
    /// Die Box hat nicht rechtzeitig geantwortet
    Timeout(String),
    /// Anmeldung fehlgeschlagen oder fehlende Berechtigung
    Auth(String),
    /// Dienst/Aktion gibt es auf dieser Box bzw. diesem FRITZ!OS nicht
    NotSupported(String),
}

impl FritzError {
    pub fn is_auth(&self) -> bool {
        matches!(self, FritzError::Auth(_))
    }
    pub fn is_not_supported(&self) -> bool {
        matches!(self, FritzError::NotSupported(_))
    }
}

impl fmt::Display for FritzError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            FritzError::General(m)
            | FritzError::Timeout(m)
            | FritzError::Auth(m)
            | FritzError::NotSupported(m) => f.write_str(m),
        }
    }
}

impl std::error::Error for FritzError {}

pub type Result<T> = std::result::Result<T, FritzError>;

pub fn general<T>(msg: impl Into<String>) -> Result<T> {
    Err(FritzError::General(msg.into()))
}

// ------------------------------------------------------------- Verbindung
#[derive(Debug, Clone, Default, Serialize)]
pub struct DnsServer {
    pub addr: String,
    pub version: Option<u8>,
    pub dot: Option<bool>,
    pub dot_source: String,
    pub state: String,
    pub domains: String,
    pub best: bool,
    pub count: u32,
    pub operator: Option<String>,
    pub variant: Option<String>,
    pub operator_source: String,
    pub ptr: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct DnsInfo {
    pub servers: Vec<DnsServer>,
    pub dot_enabled: Option<bool>,
    pub dot_names: Vec<String>,
    pub dot_strict: Option<bool>,
    pub dot_fallback: Option<bool>,
    pub configured: Vec<String>,
    pub error: Option<String>,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct Connection {
    pub model: String,
    pub firmware: String,
    pub hardware: String,
    pub serial: String,
    pub box_uptime: i64,
    pub access_type: String,
    pub physical_status: String,
    pub max_down: i64,
    pub max_up: i64,
    pub status: String,
    pub uptime: i64,
    pub last_error: String,
    pub ipv4: String,
    pub ipv4_mode: String,
    pub ipv6: String,
    pub ipv6_prefix: String,
    pub dns4: Vec<String>,
    pub dns6: Vec<String>,
    pub dns: DnsInfo,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct Rates {
    pub rx_rate: f64,
    pub tx_rate: f64,
    pub rx_total: u64,
    pub tx_total: u64,
}

#[derive(Debug, Clone, Serialize)]
pub struct External {
    pub time: DateTime<Local>,
    pub ipv4: Option<String>,
    pub ipv6: Option<String>,
    pub errors: BTreeMap<String, String>,
}

// ----------------------------------------------------------------- DOCSIS
#[derive(Debug, Clone, Default, Serialize)]
pub struct Channel {
    pub version: String,
    pub id: Option<String>,
    pub freq: Option<String>,
    pub freq_mhz: Option<f64>,
    pub power: Option<f64>,
    pub mse: Option<f64>,
    pub mer: Option<f64>,
    pub latency: Option<f64>,
    pub modulation: Option<String>,
    pub corr: Option<i64>,
    pub noncorr: Option<i64>,
    pub multiplex: Option<String>,
    pub fft: Option<String>,
    pub plc: Option<String>,
    pub extra: serde_json::Map<String, serde_json::Value>,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct Docsis {
    pub ds: Vec<Channel>,
    pub us: Vec<Channel>,
}

// ----------------------------------------------------------------- Geräte
#[derive(Debug, Clone, Default, Serialize)]
pub struct Host {
    pub name: String,
    pub ip: String,
    pub mac: String,
    pub active: bool,
    pub iface: String,
    /// "lan" oder "wlan"
    pub kind: String,
    pub port: Option<i64>,
    pub speed: Option<i64>,
    pub guest: bool,
    pub wan_access: String,
    pub update: bool,
    pub source: String,
    pub signal: Option<i64>,
    pub wlan_speed: Option<i64>,
    pub standard: String,
    pub band: String,
    pub ssid: String,
    pub channel_width: String,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct Wlan {
    pub index: u32,
    pub ssid: String,
    pub band: String,
    pub enabled: bool,
    pub status: String,
    pub channel: String,
    pub standard: String,
    pub clients: usize,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct Hosts {
    pub hosts: Vec<Host>,
    pub wlans: Vec<Wlan>,
}

// ------------------------------------------------------------- Ereignisse
#[derive(Debug, Clone, Default, Serialize)]
pub struct Event {
    pub dt: Option<NaiveDateTime>,
    pub date: String,
    pub time: String,
    pub text: String,
    pub group: String,
    pub category: String,
    pub code: String,
}

// ---------------------------------------------------------- Onlinezähler
#[derive(Debug, Clone, Default, Serialize)]
pub struct Period {
    pub key: String,
    pub label: String,
    pub rx: u64,
    pub tx: u64,
    /// Minuten oder schon „hh:mm“
    pub online: Option<String>,
    pub connections: Option<i64>,
}

#[derive(Debug, Clone, Default, Serialize)]
pub struct Usage {
    pub periods: Vec<Period>,
    pub source: String,
}

// ----------------------------------------------------------------- System
#[derive(Debug, Clone, Default, Serialize)]
pub struct Storage {
    pub name: String,
    pub kind: String,
    pub total: i64,
    pub used: Option<i64>,
    pub free: Option<i64>,
}

/// Verläufe: erster Wert = aktuellster
#[derive(Debug, Clone, Default, Serialize)]
pub struct System {
    pub temp: Vec<f64>,
    pub cpu: Vec<f64>,
    pub freq: Vec<f64>,
    pub ram_free: Vec<f64>,
    pub ram_cache: Vec<f64>,
    pub ram_used: Vec<f64>,
    pub interval: Option<i64>,
    pub storage: Vec<Storage>,
}
