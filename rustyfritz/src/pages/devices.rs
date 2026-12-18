//! Reiter „LAN“ und „WLAN“: Geräte im Heimnetz.

use crate::model::{Host, Hosts};
use crate::net;
use crate::util::fmt_mbit;
use crate::widgets::*;
use adw::prelude::*;
use regex::Regex;
use std::cell::RefCell;
use std::collections::BTreeSet;
use std::rc::Rc;
use std::sync::LazyLock;

static ICON_RULES: LazyLock<Vec<(Regex, &'static str)>> = LazyLock::new(|| {
    [
        (
            r"iphone|android|galaxy-?s|pixel|handy|phone|xiaomi-?\d|redmi|oneplus|smartphone",
            "phone-symbolic",
        ),
        (r"ipad|tab|tablet|kindle", "tablet-symbolic"),
        (
            r"tv|oled|bravia|fire-?tv|chromecast|roku|appletv|shield|receiver",
            "tv-symbolic",
        ),
        (
            r"drucker|printer|brother|epson|canon|hp-?\w*jet|laserjet|kyocera",
            "printer-symbolic",
        ),
        (
            r"nas|synology|qnap|server|pve|proxmox|truenas|unraid",
            "drive-multidisk-symbolic",
        ),
        (
            r"repeater|fritz|mesh|powerline|router|switch|access-?point|\bap\b",
            "fritz-lan-symbolic",
        ),
        (
            r"sonos|echo|alexa|homepod|speaker|lautsprecher|nest-?audio",
            "audio-speakers-symbolic",
        ),
        (r"cam|kamera|tapo-?c|ring|doorbell", "camera-web-symbolic"),
        (
            r"playstation|ps[45]|xbox|switch|steam-?deck|nintendo",
            "input-gaming-symbolic",
        ),
        (r"watch|uhr", "preferences-system-time-symbolic"),
        (
            r"laptop|notebook|macbook|thinkpad|x1|zenbook|xps|latitude",
            "computer-symbolic",
        ),
    ]
    .into_iter()
    .map(|(r, i)| (Regex::new(r).unwrap(), i))
    .collect()
});

pub fn device_icon(d: &Host) -> &'static str {
    let name = d.name.to_lowercase();
    if let Some((_, i)) = ICON_RULES.iter().find(|(r, _)| r.is_match(&name)) {
        return i;
    }
    if d.kind == "wlan" {
        "network-wireless-symbolic"
    } else {
        "computer-symbolic"
    }
}

fn signal_icon(pct: Option<i64>) -> &'static str {
    match pct {
        None => "network-wireless-symbolic",
        Some(p) if p >= 75 => "network-wireless-signal-excellent-symbolic",
        Some(p) if p >= 50 => "network-wireless-signal-good-symbolic",
        Some(p) if p >= 25 => "network-wireless-signal-ok-symbolic",
        Some(_) => "network-wireless-signal-weak-symbolic",
    }
}

fn ip_key(d: &Host) -> (u8, (u8, u128), String) {
    match net::sort_key(&d.ip) {
        Some(k) => (0, k, String::new()),
        None => (1, (0, 0), d.name.to_lowercase()),
    }
}

pub struct DevicesPage {
    pub page: Page,
    kind: &'static str,
    data: RefCell<Option<Hosts>>,
    search: gtk::SearchEntry,
    show_inactive: gtk::CheckButton,
    body: gtk::Box,
}

impl DevicesPage {
    pub fn new(kind: &'static str) -> Rc<Self> {
        let page = Page::new(
            if kind == "lan" {
                "network-wired-disconnected-symbolic"
            } else {
                "network-wireless-disabled-symbolic"
            },
            1100,
        );
        let bar = hbox(12);
        let search = gtk::SearchEntry::new();
        search.set_placeholder_text(Some("Name, IP- oder MAC-Adresse suchen"));
        search.set_hexpand(true);
        bar.append(&search);
        let show_inactive = gtk::CheckButton::with_label("Inaktive anzeigen");
        bar.append(&show_inactive);
        page.content.append(&bar);
        let body = vbox(24);
        page.content.append(&body);
        let me = Rc::new(DevicesPage {
            page,
            kind,
            data: RefCell::new(None),
            search,
            show_inactive,
            body,
        });
        let w = Rc::downgrade(&me);
        me.search.connect_search_changed(move |_| {
            if let Some(m) = w.upgrade() {
                m.render();
            }
        });
        let w = Rc::downgrade(&me);
        me.show_inactive.connect_toggled(move |_| {
            if let Some(m) = w.upgrade() {
                m.render();
            }
        });
        me
    }

    pub fn set_show_inactive(&self, on: bool) {
        self.show_inactive.set_active(on);
    }

    pub fn update(&self, data: Hosts) {
        *self.data.borrow_mut() = Some(data);
        self.render();
        self.page.show_content();
    }

    fn render(&self) {
        let guard = self.data.borrow();
        let Some(data) = guard.as_ref() else { return };
        clear_box(&self.body);
        let devs: Vec<&Host> = data.hosts.iter().filter(|d| d.kind == self.kind).collect();
        let active: Vec<&Host> = devs.iter().filter(|d| d.active).cloned().collect();
        let q = self.search.text().trim().to_lowercase();
        let matches = |d: &&Host| {
            q.is_empty()
                || [&d.name, &d.ip, &d.mac, &d.ssid]
                    .iter()
                    .any(|v| v.to_lowercase().contains(&q))
        };

        // Kennzahlen
        let tiles = if self.kind == "lan" {
            let gig = active
                .iter()
                .filter(|d| d.speed.unwrap_or(0) >= 1000)
                .count();
            let ports: BTreeSet<i64> = active
                .iter()
                .filter_map(|d| d.port.filter(|p| *p != 0))
                .collect();
            let ports: Vec<String> = ports.iter().map(|p| p.to_string()).collect();
            vec![
                tile(
                    "Aktiv verbunden",
                    &active.len().to_string(),
                    None,
                    Some("fritz-lan-symbolic"),
                ),
                tile("Bekannte Geräte", &devs.len().to_string(), None, None),
                tile("Mit ≥ 1 Gbit/s", &gig.to_string(), None, None),
                tile(
                    "Belegte LAN-Ports",
                    if ports.is_empty() {
                        "–".to_string()
                    } else {
                        ports.join(", ")
                    }
                    .as_str(),
                    None,
                    None,
                ),
            ]
        } else {
            let band = |b: &str| active.iter().filter(|d| d.band == b).count();
            let sig: Vec<i64> = active.iter().filter_map(|d| d.signal).collect();
            let avg = if sig.is_empty() {
                "–".to_string()
            } else {
                format!(
                    "{} %",
                    (sig.iter().sum::<i64>() as f64 / sig.len() as f64).round()
                )
            };
            let (b5, b6) = (band("5 GHz"), band("6 GHz"));
            vec![
                tile(
                    "Aktiv verbunden",
                    &active.len().to_string(),
                    None,
                    Some("network-wireless-symbolic"),
                ),
                tile("2,4 GHz", &band("2,4 GHz").to_string(), None, None),
                if b6 > 0 {
                    tile("5 / 6 GHz", &format!("{b5} / {b6}"), None, None)
                } else {
                    tile("5 GHz", &b5.to_string(), None, None)
                },
                tile("Ø Signalstärke", &avg, None, None),
            ]
        };
        self.body.append(&tile_row(&tiles, 2, 4));

        if self.kind == "wlan" && !data.wlans.is_empty() {
            let g = group(Some("Funknetze"), None);
            for w in &data.wlans {
                let r = action_row(&if w.ssid.is_empty() {
                    format!("Funknetz {}", w.index)
                } else {
                    w.ssid.clone()
                });
                let mut parts = Vec::new();
                if !w.band.is_empty() {
                    parts.push(w.band.clone());
                }
                if !w.channel.is_empty() {
                    parts.push(format!("Kanal {}", w.channel));
                }
                if !w.standard.is_empty() {
                    parts.push(format!("802.11{}", w.standard));
                }
                r.set_subtitle(&parts.join(" · "));
                r.add_prefix(&icon(if w.enabled {
                    "network-wireless-symbolic"
                } else {
                    "network-wireless-disabled-symbolic"
                }));
                let state = if w.enabled {
                    format!(
                        "{} Gerät{}",
                        w.clients,
                        if w.clients == 1 { "" } else { "e" }
                    )
                } else {
                    "Aus".into()
                };
                r.add_suffix(&label(
                    &state,
                    &[if w.enabled { "dim-label" } else { "warning" }],
                    0.0,
                ));
                g.add(&r);
            }
            self.body.append(&g);
        }

        let mut shown: Vec<&Host> = active.iter().filter(|d| matches(d)).cloned().collect();
        shown.sort_by_key(|d| ip_key(d));
        let g = group(Some(&format!("Verbunden ({})", shown.len())), None);
        if shown.is_empty() {
            g.add(&action_row("Keine passenden Geräte"));
        }
        for d in &shown {
            g.add(&self.row(d));
        }
        self.body.append(&g);

        if self.show_inactive.is_active() {
            let mut inactive: Vec<&Host> = devs
                .iter()
                .filter(|d| !d.active)
                .filter(|d| matches(d))
                .cloned()
                .collect();
            inactive.sort_by_key(|d| d.name.to_lowercase());
            let gi = group(Some(&format!("Nicht verbunden ({})", inactive.len())), None);
            if inactive.is_empty() {
                gi.add(&action_row("Keine"));
            }
            for d in &inactive {
                gi.add(&self.row(d));
            }
            self.body.append(&gi);
        }
    }

    fn row(&self, d: &Host) -> adw::ExpanderRow {
        let row = expander_row(&d.name);
        let sub = if !d.ip.is_empty() { &d.ip } else { &d.mac };
        row.set_subtitle(sub);
        row.add_prefix(&icon(device_icon(d)));
        if !d.active {
            row.add_css_class("dim-label");
        }
        let suffix = hbox(8);
        suffix.set_valign(gtk::Align::Center);
        if d.guest {
            suffix.append(&label("Gast", &["caption-heading", "accent"], 0.0));
        }
        if self.kind == "wlan" {
            if let (true, Some(s)) = (d.active, d.signal) {
                suffix.append(&icon(signal_icon(Some(s))));
                suffix.append(&label(&format!("{s} %"), &["numeric"], 0.0));
            }
            if d.active && !d.band.is_empty() {
                suffix.append(&label(&d.band, &["dim-label", "caption"], 0.0));
            }
        } else {
            let mut parts = Vec::new();
            if let Some(p) = d.port.filter(|p| *p != 0) {
                parts.push(format!("LAN {p}"));
            }
            if let (true, Some(s)) = (d.active, d.speed.filter(|s| *s != 0)) {
                parts.push(fmt_mbit(Some(s)));
            }
            if !parts.is_empty() {
                suffix.append(&label(&parts.join(" · "), &["dim-label", "numeric"], 0.0));
            }
        }
        row.add_suffix(&suffix);

        let opt = |v: &str| (!v.is_empty()).then(|| v.to_string());
        let mut details: Vec<(&str, Option<String>)> = vec![
            ("IPv4-Adresse", opt(&d.ip)),
            ("MAC-Adresse", opt(&d.mac)),
            (
                "Status",
                Some(
                    if d.active {
                        "Verbunden"
                    } else {
                        "Nicht verbunden"
                    }
                    .into(),
                ),
            ),
        ];
        if self.kind == "lan" {
            details.push((
                "Anschluss",
                d.port
                    .filter(|p| *p != 0)
                    .map(|p| format!("LAN {p}"))
                    .or_else(|| opt(&d.iface)),
            ));
            details.push((
                "Verbindungsgeschwindigkeit",
                d.speed.filter(|s| *s != 0).map(|s| fmt_mbit(Some(s))),
            ));
        } else {
            details.push(("Funknetz (SSID)", opt(&d.ssid)));
            details.push(("Frequenzband", opt(&d.band)));
            details.push(("Signalstärke", d.signal.map(|s| format!("{s} %"))));
            details.push((
                "Datenrate",
                d.wlan_speed.filter(|s| *s != 0).map(|s| fmt_mbit(Some(s))),
            ));
            details.push((
                "WLAN-Standard",
                opt(&d.standard).map(|s| {
                    if s.chars().count() <= 3 {
                        format!("802.11{s}")
                    } else {
                        s
                    }
                }),
            ));
            details.push((
                "Kanalbandbreite",
                opt(&d.channel_width).map(|w| format!("{w} MHz")),
            ));
        }
        if !d.source.is_empty() {
            details.push(("Adressvergabe", Some(d.source.clone())));
        }
        if !d.wan_access.is_empty() {
            details.push((
                "Internetzugang",
                Some(match d.wan_access.as_str() {
                    "granted" => "Erlaubt".into(),
                    "denied" => "Gesperrt".into(),
                    other => other.into(),
                }),
            ));
        }
        if d.guest {
            details.push(("Gastzugang", Some("Ja".into())));
        }
        if d.update {
            details.push(("Firmware-Update", Some("Verfügbar".into())));
        }
        for (title, value) in details {
            if let Some(v) = value.filter(|v| !v.is_empty()) {
                row.add_row(&info(title, &v));
            }
        }
        row
    }
}
