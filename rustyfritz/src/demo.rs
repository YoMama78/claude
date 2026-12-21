//! Demo-Backend mit realistischen Beispieldaten (FRITZ!Box 6690 Cable).
//! Gleiche Schnittstelle wie die echte Box:  rustyfritz --demo

use crate::backend::Backend;
use crate::dnsproviders;
use crate::model::*;
use crate::parse;
use chrono::{Duration, Local, Timelike};
use serde_json::{json, Map, Value};
use std::collections::{BTreeMap, HashMap};
use std::sync::Mutex;
use std::time::{Instant, SystemTime, UNIX_EPOCH};

/// Kleiner, reproduzierbarer Zufallsgenerator (xorshift) für die Beispieldaten.
pub struct Rng(u64);

impl Rng {
    pub fn new(seed: u64) -> Self {
        Rng(seed.wrapping_mul(0x9E37_79B9_7F4A_7C15) | 1)
    }
    pub fn next(&mut self) -> f64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) as f64 / (1u64 << 53) as f64
    }
    pub fn uniform(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * self.next()
    }
    pub fn int(&mut self, a: i64, b: i64) -> i64 {
        a + ((b - a + 1) as f64 * self.next()) as i64
    }
}

fn now_secs() -> f64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

struct State {
    rx_total: u64,
    tx_total: u64,
    last: Instant,
    rng: Rng,
}

pub struct DemoBox {
    t0: f64,
    state: Mutex<State>,
    raw: Mutex<Map<String, Value>>,
}

impl DemoBox {
    pub fn new() -> Self {
        DemoBox {
            t0: now_secs() - (3 * 86400 + 4 * 3600 + 17 * 60) as f64,
            state: Mutex::new(State {
                rx_total: 48_300_000_000,
                tx_total: 3_900_000_000,
                last: Instant::now(),
                rng: Rng::new(42),
            }),
            raw: Mutex::new(Map::new()),
        }
    }
}

fn round1(x: f64) -> f64 {
    (x * 10.0).round() / 10.0
}

impl Backend for DemoBox {
    fn connect(&self) -> Result<String> {
        Ok("FRITZ!Box 6690 Cable (Demo)".into())
    }

    fn is_demo(&self) -> bool {
        true
    }

    fn get_connection(&self) -> Result<Connection> {
        let up = (now_secs() - self.t0) as i64;
        let srv = |addr: &str, version: u8, state: &str| DnsServer {
            addr: addr.into(),
            version: Some(version),
            dot: Some(true),
            state: state.into(),
            best: state == "best",
            count: 1,
            ..Default::default()
        };
        let mut servers = vec![
            srv("1.1.1.1", 4, "1"),
            srv("9.9.9.9", 4, "1"),
            srv("2606:4700:4700::1111", 6, "best"),
            srv("2620:fe::fe", 6, "1"),
        ];
        dnsproviders::annotate(&mut servers, &mut HashMap::new(), false);
        Ok(Connection {
            model: "FRITZ!Box 6690 Cable".into(),
            firmware: "8.03".into(),
            hardware: "236".into(),
            serial: "DEMO-1234567890".into(),
            box_uptime: up + 7200,
            access_type: "X_AVM-DE_Cable".into(),
            physical_status: "Up".into(),
            max_down: 1_000_000_000,
            max_up: 50_000_000,
            status: "Connected".into(),
            uptime: up,
            last_error: "ERROR_NONE".into(),
            ipv4: "203.0.113.42".into(),
            ipv4_mode: "public".into(),
            ipv6: "2001:db8:1234:5600::1".into(),
            ipv6_prefix: "2001:db8:1234:5600::/56".into(),
            dns4: vec!["198.51.100.53".into(), "198.51.100.54".into()],
            dns6: vec!["2001:db8:ff00::53".into()],
            dns: DnsInfo {
                servers,
                dot_enabled: Some(true),
                dot_names: vec!["one.one.one.one".into(), "dns.quad9.net".into()],
                dot_strict: Some(true),
                dot_fallback: Some(false),
                configured: vec![
                    "1.1.1.1".into(),
                    "9.9.9.9".into(),
                    "2606:4700:4700::1111".into(),
                    "2620:fe::fe".into(),
                ],
                error: None,
            },
        })
    }

    fn get_external(&self) -> Result<External> {
        Ok(External {
            time: Local::now(),
            ipv4: Some("203.0.113.42".into()),
            ipv6: Some("2001:db8:1234:5600:a1b2:c3d4:e5f6:7a8b".into()),
            errors: BTreeMap::new(),
        })
    }

    fn get_rates(&self) -> Result<Rates> {
        let t = now_secs();
        let mut s = self.state.lock().unwrap();
        let dt = s.last.elapsed().as_secs_f64();
        s.last = Instant::now();
        let mut base = 9e6 + 6e6 * (t / 23.0).sin() + s.rng.next() * 4e6;
        if ((t / 40.0) as i64) % 3 == 0 {
            base += 60e6 * (t / 7.0).sin().abs(); // gelegentlicher Download
        }
        let rx = base.max(0.2e6);
        let tx = (0.6e6 + 0.5e6 * (t / 11.0).sin() + s.rng.next() * 0.6e6).max(0.05e6);
        s.rx_total += (rx * dt) as u64;
        s.tx_total += (tx * dt) as u64;
        Ok(Rates {
            rx_rate: rx,
            tx_rate: tx,
            rx_total: s.rx_total,
            tx_total: s.tx_total,
        })
    }

    fn get_docsis(&self) -> Result<Docsis> {
        let mut r = Rng::new(7);
        let mut ds30 = Vec::new();
        for i in 0..32 {
            let freq = 114 + i * 8;
            let mut pw = round1(3.5 + 4.0 * (i as f64 / 5.0).sin() + r.uniform(-1.0, 1.0));
            if i == 27 {
                pw = 15.8;
            }
            ds30.push(json!({"channelID": i + 1, "frequency": freq.to_string(), "modulation": "256QAM",
                "powerLevel": pw.to_string(), "mse": round1(-37.0 + r.uniform(-1.5, 1.5)).to_string(),
                "latency": "0.32", "corrErrors": r.int(0, 4000), "nonCorrErrors": if i == 27 { 1284 } else { 0 }}));
        }
        let ds31 = json!([{"channelID": 33, "frequency": "751 - 942", "modulation": "4096QAM", "powerLevel": "6.2",
            "mer": "41.0", "plc": "758", "fft": "4K", "latency": "0", "corrErrors": 912345, "nonCorrErrors": 12}]);
        let us30: Vec<Value> = [(1, 51.0, 44.5), (2, 44.6, 44.0), (3, 37.0, 43.8), (4, 30.6, 43.0)].iter()
            .map(|(n, f, p)| json!({"channelID": n, "frequency": format!("{f:.1}"), "modulation": "64QAM", "multiplex": "ATDMA", "powerLevel": p.to_string()}))
            .collect();
        let us31 = json!([{"channelID": 9, "frequency": "29.8 - 64.8", "modulation": "1024QAM", "powerLevel": "39.8", "fft": "2K", "multiplex": ""}]);
        let js = json!({"data": {"channelDs": {"docsis30": ds30, "docsis31": ds31}, "channelUs": {"docsis30": us30, "docsis31": us31}}});
        let d = parse::parse_docsis(&js["data"]);
        self.raw.lock().unwrap().insert("DOCSIS".into(), js);
        Ok(d)
    }

    fn get_hosts(&self) -> Result<Hosts> {
        type W = Option<(i64, i64, &'static str, &'static str)>;
        let hosts: [(&str, &str, &str, bool, Option<i64>, Option<i64>, W); 14] = [
            (
                "andy-workstation",
                "192.168.178.20",
                "lan",
                true,
                Some(2),
                Some(1000),
                None,
            ),
            (
                "pve-node1",
                "192.168.178.5",
                "lan",
                true,
                Some(1),
                Some(2500),
                None,
            ),
            (
                "synology-nas",
                "192.168.178.6",
                "lan",
                true,
                Some(3),
                Some(1000),
                None,
            ),
            (
                "LG-OLED-TV",
                "192.168.178.40",
                "lan",
                true,
                Some(4),
                Some(100),
                None,
            ),
            (
                "drucker-brother",
                "192.168.178.30",
                "lan",
                false,
                None,
                None,
                None,
            ),
            (
                "fritz.repeater",
                "192.168.178.3",
                "lan",
                true,
                Some(4),
                Some(1000),
                None,
            ),
            (
                "iPhone-Andy",
                "192.168.178.51",
                "wlan",
                true,
                None,
                None,
                Some((78, 1201, "ax", "5 GHz")),
            ),
            (
                "Galaxy-Tab",
                "192.168.178.52",
                "wlan",
                true,
                None,
                None,
                Some((54, 573, "ac", "5 GHz")),
            ),
            (
                "ThinkPad-X1",
                "192.168.178.53",
                "wlan",
                true,
                None,
                None,
                Some((88, 2402, "ax", "5 GHz")),
            ),
            (
                "tapo-c220",
                "192.168.178.60",
                "wlan",
                true,
                None,
                None,
                Some((61, 72, "n", "2,4 GHz")),
            ),
            (
                "LSC-LED-Strip",
                "192.168.178.61",
                "wlan",
                true,
                None,
                None,
                Some((46, 65, "n", "2,4 GHz")),
            ),
            (
                "wiz-lampe-flur",
                "192.168.178.62",
                "wlan",
                true,
                None,
                None,
                Some((35, 58, "n", "2,4 GHz")),
            ),
            (
                "Xiaomi-Fan",
                "192.168.178.63",
                "wlan",
                false,
                None,
                None,
                None,
            ),
            (
                "Gast-Handy",
                "192.168.179.20",
                "wlan",
                true,
                None,
                None,
                Some((70, 433, "ac", "5 GHz")),
            ),
        ];
        let mut out = Vec::new();
        for (i, (name, ip, kind, active, port, speed, w)) in hosts.into_iter().enumerate() {
            let guest = ip.starts_with("192.168.179");
            let mut d = Host {
                name: name.into(),
                ip: ip.into(),
                mac: format!("3C:A6:2F:{i:02X}:1E:{:02X}", (i * 37) % 256),
                active,
                kind: kind.into(),
                iface: if kind == "wlan" { "802.11" } else { "Ethernet" }.into(),
                port,
                speed,
                guest,
                wan_access: "granted".into(),
                update: name == "fritz.repeater",
                source: "DHCP".into(),
                ..Default::default()
            };
            if let Some((sig, rate, std, band)) = w {
                d.signal = Some(sig);
                d.wlan_speed = Some(rate);
                d.standard = std.into();
                d.band = band.into();
                d.ssid = if guest {
                    "FRITZ!Box Gast"
                } else {
                    "Andys WLAN"
                }
                .into();
            }
            out.push(d);
        }
        let wlan = |index, ssid: &str, band: &str, channel: &str, clients| Wlan {
            index,
            ssid: ssid.into(),
            band: band.into(),
            enabled: true,
            status: "Up".into(),
            channel: channel.into(),
            standard: "ax".into(),
            clients,
        };
        Ok(Hosts {
            hosts: out,
            wlans: vec![
                wlan(1, "Andys WLAN", "2,4 GHz", "6", 3),
                wlan(2, "Andys WLAN", "5 GHz", "36", 3),
                wlan(3, "FRITZ!Box Gast", "2,4 + 5 GHz", "36", 1),
            ],
        })
    }

    fn get_events(&self) -> Result<Vec<Event>> {
        let now = Local::now().naive_local().with_nanosecond(0).unwrap();
        let msgs: [(&str, &str); 12] = [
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
        ];
        Ok((0..60i64)
            .map(|i| {
                let (g, m) = msgs[((i * 7) % 12) as usize];
                let dt = now - Duration::minutes(i * 47 + (i % 5) * 3);
                Event {
                    dt: Some(dt),
                    date: dt.format("%d.%m.%y").to_string(),
                    time: dt.format("%H:%M:%S").to_string(),
                    text: m.into(),
                    group: g.into(),
                    category: parse::log_group(g)
                        .map(String::from)
                        .unwrap_or_else(|| parse::guess_category(m)),
                    code: (100 + i).to_string(),
                }
            })
            .collect())
    }

    fn get_system(&self) -> Result<System> {
        let mut r = Rng::new(3);
        let n = 96;
        let mut temp = Vec::new();
        let mut cpu = Vec::new();
        let mut used = Vec::new();
        let mut cache = Vec::new();
        for i in 0..n {
            let x = i as f64;
            temp.push((58.0 + 6.0 * (x / 12.0).sin() + r.uniform(-1.5, 1.5)).round());
            cpu.push(
                (14.0 + 10.0 * (x / 7.0).sin() + r.uniform(-5.0, 12.0))
                    .round()
                    .max(2.0),
            );
            used.push((38.0 + 3.0 * (x / 20.0).sin() + r.uniform(-1.0, 1.0)).round());
            cache.push((29.0 + 2.0 * (x / 15.0).cos() + r.uniform(-1.0, 1.0)).round());
        }
        let free = used
            .iter()
            .zip(&cache)
            .map(|(a, b)| (100.0 - a - b).max(0.0))
            .collect();
        const G: f64 = 1e9;
        Ok(System {
            temp,
            cpu,
            freq: vec![1500.0],
            interval: Some(900),
            ram_used: used,
            ram_cache: cache,
            ram_free: free,
            storage: vec![
                Storage {
                    name: "Interner Speicher".into(),
                    kind: "FRITZ!Box".into(),
                    total: (0.45 * G) as i64,
                    used: Some((0.12 * G) as i64),
                    free: Some((0.33 * G) as i64),
                },
                Storage {
                    name: "SanDisk Ultra".into(),
                    kind: "USB 3.0 · ext4".into(),
                    total: (64.0 * G) as i64,
                    used: Some((51.8 * G) as i64),
                    free: Some((12.2 * G) as i64),
                },
            ],
        })
    }

    fn get_usage(&self) -> Result<Usage> {
        const G: f64 = 1e9;
        let rows = [
            ("Today", "Heute", 31.2, 2.4, 870, 1),
            ("Yesterday", "Gestern", 58.9, 4.8, 1440, 0),
            ("ThisWeek", "Aktuelle Woche", 241.5, 19.7, 6630, 1),
            ("ThisMonth", "Aktueller Monat", 612.3, 51.0, 15390, 2),
            ("LastMonth", "Vormonat", 1487.0, 122.6, 44640, 3),
        ];
        Ok(Usage {
            periods: rows
                .iter()
                .map(|(k, l, rx, tx, o, c)| Period {
                    key: (*k).into(),
                    label: (*l).into(),
                    rx: (rx * G) as u64,
                    tx: (tx * G) as u64,
                    online: Some(o.to_string()),
                    connections: Some(*c),
                })
                .collect(),
            source: "demo".into(),
        })
    }

    fn raw(&self) -> Value {
        Value::Object(self.raw.lock().unwrap().clone())
    }
}
