//! Reiter „Internet“: Verbindungsstatus, Live-Durchsatz, Adressen, DNS, Box-Infos.

use crate::charts::{legend, RateGraph, DOWN_COLOR, UP_COLOR};
use crate::dnsproviders;
use crate::external;
use crate::model::{Connection, Docsis, External, Rates};
use crate::parse::dns_state_text;
use crate::util::*;
use crate::widgets::*;
use adw::prelude::*;
use chrono::{Duration, Local};
use std::cell::RefCell;
use std::rc::Rc;

const ACCESS_TYPES: &[(&str, &str)] = &[
    ("cable", "Kabel (DOCSIS)"),
    ("docsis", "Kabel (DOCSIS)"),
    ("dsl", "DSL"),
    ("fiber", "Glasfaser"),
    ("ethernet", "Ethernet / externes Modem"),
    ("lte", "Mobilfunk (LTE/5G)"),
    ("umts", "Mobilfunk"),
];

fn status_text(s: &str) -> String {
    match s {
        "Connected" => "Verbunden",
        "Connecting" => "Verbindung wird aufgebaut",
        "Disconnected" => "Getrennt",
        "Unconfigured" => "Nicht eingerichtet",
        "PendingDisconnect" => "Wird getrennt",
        "" => "Status unbekannt",
        other => other,
    }
    .to_string()
}

pub fn access_text(raw: &str) -> String {
    let low = raw.to_lowercase();
    ACCESS_TYPES
        .iter()
        .find(|(k, _)| low.contains(k))
        .map(|(_, v)| v.to_string())
        .unwrap_or_else(|| {
            if raw.is_empty() {
                "–".into()
            } else {
                raw.into()
            }
        })
}

fn yes(v: Option<bool>, y: &str, n: &str) -> String {
    match v {
        None => "–".into(),
        Some(true) => y.into(),
        Some(false) => n.into(),
    }
}

/// Gruppen „DNS-Server“ und „DNS over TLS“
fn dns_groups(c: &Connection) -> Vec<adw::PreferencesGroup> {
    let d = &c.dns;
    let mut ordered: Vec<_> = d.servers.iter().collect();
    ordered.sort_by_key(|s| (!s.best, s.version.unwrap_or(9)));
    let mut rows = Vec::new();
    for srv in ordered {
        let mut sub = Vec::new();
        match (&srv.operator, srv.operator_source.as_str()) {
            (Some(op), "liste") => sub.push(match &srv.variant {
                Some(v) => format!("{op} ({v})"),
                None => op.clone(),
            }),
            (Some(op), "reverse-dns-bekannt") => sub.push(format!(
                "{op} (laut Reverse-DNS: {})",
                srv.ptr.clone().unwrap_or_default()
            )),
            (Some(op), _) => sub.push(format!("Reverse-DNS: {op}")),
            (None, _) => sub.push("Betreiber unbekannt".into()),
        }
        if let Some(v) = srv.version {
            sub.push(format!("IPv{v}"));
        }
        sub.push(
            match srv.dot {
                Some(true) => "verschlüsselt (DNS over TLS)",
                Some(false) => "unverschlüsselt",
                None => "Verschlüsselung von der Box nicht gemeldet",
            }
            .into(),
        );
        let state = dns_state_text(&srv.state);
        if !state.is_empty() {
            sub.push(state);
        }
        if !srv.domains.is_empty() {
            sub.push(format!("nur für {}", srv.domains));
        }
        let icon = match srv.dot {
            Some(true) => "channel-secure-symbolic",
            Some(false) => "channel-insecure-symbolic",
            None => "network-server-symbolic",
        };
        let mut value = match srv.dot {
            Some(true) => "DoT".to_string(),
            Some(false) => "Klartext".to_string(),
            None => String::new(),
        };
        if srv.best {
            value = if value.is_empty() {
                "Standard".into()
            } else {
                format!("{value} · Standard")
            };
        }
        let css = if srv.dot == Some(true) {
            "success"
        } else if srv.best {
            "accent"
        } else {
            "dim-label"
        };
        rows.push(
            info_row(
                &srv.addr,
                &value,
                Some(&sub.join(" · ")),
                Some(css),
                Some(icon),
            )
            .0,
        );
    }
    let desc = if rows.is_empty() {
        // Fallback: vom Anbieter per TR-064 gemeldete Server
        if !c.dns4.is_empty() {
            rows.push(info("IPv4", &c.dns4.join("\n")));
        }
        if !c.dns6.is_empty() {
            rows.push(info("IPv6", &c.dns6.join("\n")));
        }
        "Vom Anbieter zugewiesen – die aktuell genutzten Server liefert die Box nicht"
    } else {
        "Von der FRITZ!Box aktuell genutzt"
    };
    let mut out = Vec::new();
    if !rows.is_empty() {
        out.push(group_rows("DNS-Server", Some(desc), &rows));
    }
    if d.dot_enabled.is_some() || !d.dot_names.is_empty() {
        let on = d.dot_enabled;
        let mut dot_rows = vec![
            info_row(
                "Verschlüsselte Namensauflösung",
                &yes(on, "Eingeschaltet", "Ausgeschaltet"),
                None,
                (on == Some(true)).then_some("success"),
                Some(if on == Some(true) {
                    "channel-secure-symbolic"
                } else {
                    "channel-insecure-symbolic"
                }),
            )
            .0,
        ];
        let shown: Vec<String> = d
            .dot_names
            .iter()
            .map(|n| match dnsproviders::by_name(n) {
                Some(op) => format!("{n} ({op})"),
                None => n.clone(),
            })
            .collect();
        dot_rows.push(info("Auflösungsnamen der DoT-Server", &shown.join("\n")));
        if d.dot_strict.is_some() {
            dot_rows.push(info(
                "Zertifikatsprüfung erzwingen",
                &yes(d.dot_strict, "Ja", "Nein"),
            ));
        }
        if d.dot_fallback.is_some() {
            let warn = on == Some(true) && d.dot_fallback == Some(true);
            dot_rows.push(
                info_row(
                    "Rückgriff auf unverschlüsseltes DNS",
                    &yes(d.dot_fallback, "Erlaubt", "Nicht erlaubt"),
                    None,
                    warn.then_some("warning"),
                    None,
                )
                .0,
            );
        }
        if !d.configured.is_empty() {
            dot_rows.push(
                info_row(
                    "Eingestellte DNS-Server",
                    &d.configured.join("\n"),
                    Some("unter Internet › Zugangsdaten › DNS-Server"),
                    None,
                    None,
                )
                .0,
            );
        }
        out.push(group_rows("DNS over TLS (DoT)", None, &dot_rows));
    }
    out
}

pub struct ConnectionPage {
    pub page: Page,
    conn: RefCell<Option<Connection>>,
    docsis: RefCell<Option<Docsis>>,
    status_holder: gtk::Box,
    details: gtk::Box,
    ext_holder: gtk::Box,
    docsis_holder: gtk::Box,
    pub graph: RateGraph,
    tiles: [gtk::Label; 4],
    pub external_enabled: RefCell<bool>,
    pub external: RefCell<Option<External>>,
    pub on_external_toggle: RefCell<Option<Rc<dyn Fn(bool)>>>,
    pub on_external_refresh: Callback,
}

impl ConnectionPage {
    pub fn new() -> Rc<Self> {
        let page = Page::new("network-offline-symbolic", 1100);
        let status_holder = vbox(0);
        page.content.append(&status_holder);

        // Live-Durchsatz (bleibt bestehen, wird alle 2 s gefüttert)
        let (t_down, l_down) = stat_tile("Download jetzt", "–", None, Some("go-down-symbolic"));
        let (t_up, l_up) = stat_tile("Upload jetzt", "–", None, Some("go-up-symbolic"));
        let (t_rx, l_rx) = stat_tile("Empfangen (Sitzung)", "–", None, None);
        let (t_tx, l_tx) = stat_tile("Gesendet (Sitzung)", "–", None, None);
        let graph = RateGraph::new();
        let c = vbox(0);
        c.add_css_class("card");
        let inner = vbox(8);
        inner.set_margin_top(12);
        inner.set_margin_bottom(10);
        inner.set_margin_start(8);
        inner.set_margin_end(12);
        inner.append(&graph.area);
        c.append(&inner);
        let live = group(Some("Live-Durchsatz"), None);
        live.set_header_suffix(Some(&legend(&[
            ("Download", DOWN_COLOR),
            ("Upload", UP_COLOR),
        ])));
        live.add(&tile_row(&[t_down, t_up, t_rx, t_tx], 2, 4));
        live.add(&spacer(12));
        live.add(&c);
        page.content.append(&live);

        let details = vbox(24);
        page.content.append(&details);
        let docsis_holder = vbox(0);
        page.content.append(&docsis_holder);

        Rc::new(ConnectionPage {
            page,
            conn: RefCell::new(None),
            docsis: RefCell::new(None),
            status_holder,
            details,
            ext_holder: vbox(0),
            docsis_holder,
            graph,
            tiles: [l_down, l_up, l_rx, l_tx],
            external_enabled: RefCell::new(false),
            external: RefCell::new(None),
            on_external_toggle: RefCell::new(None),
            on_external_refresh: Rc::new(RefCell::new(None)),
        })
    }

    pub fn update(self: &Rc<Self>, c: Connection) {
        clear_box(&self.status_holder);
        clear_box(&self.details);
        let online = c.status == "Connected";
        let mut sub = Vec::new();
        if c.uptime > 0 {
            let start = Local::now() - Duration::seconds(c.uptime);
            sub.push(format!(
                "Online seit {} (seit {} Uhr)",
                fmt_duration(c.uptime),
                start.format("%d.%m.%Y, %H:%M")
            ));
        }
        if !c.ipv4.is_empty() {
            sub.push(format!("IPv4 {}", c.ipv4));
        } else if !c.ipv6.is_empty() {
            sub.push(format!("IPv6 {}", c.ipv6));
        }
        let sub = sub.join(" · ");
        self.status_holder.append(&status_card(
            if online {
                "fritz-internet-symbolic"
            } else {
                "network-offline-symbolic"
            },
            &format!(
                "{} – {}",
                status_text(&c.status),
                access_text(&c.access_type)
            ),
            (!sub.is_empty()).then_some(sub.as_str()),
            Some(if online { "success" } else { "error" }),
        ));

        let up = c.physical_status == "Up";
        let mut line = vec![
            info_row(
                "Zugangsart",
                &access_text(&c.access_type),
                None,
                None,
                Some("fritz-docsis-symbolic"),
            )
            .0,
            info_row(
                "Leitung",
                if up {
                    "Synchronisiert"
                } else if c.physical_status.is_empty() {
                    "–"
                } else {
                    &c.physical_status
                },
                None,
                Some(if up { "success" } else { "warning" }),
                None,
            )
            .0,
            info_row(
                "Geschwindigkeit Download",
                &fmt_bits(c.max_down as f64),
                Some("bereitgestellte Datenrate"),
                None,
                Some("go-down-symbolic"),
            )
            .0,
            info_row(
                "Geschwindigkeit Upload",
                &fmt_bits(c.max_up as f64),
                Some("bereitgestellte Datenrate"),
                None,
                Some("go-up-symbolic"),
            )
            .0,
            info("Verbindungsdauer", &fmt_duration(c.uptime)),
        ];
        if !c.last_error.is_empty() && c.last_error != "ERROR_NONE" {
            line.push(
                info_row(
                    "Letzter Verbindungsfehler",
                    &c.last_error,
                    None,
                    Some("warning"),
                    None,
                )
                .0,
            );
        }
        self.details
            .append(&group_rows("Internetanschluss", None, &line));

        let mode = if c.ipv4_mode.is_empty() {
            if c.ipv4.is_empty() {
                "none"
            } else {
                "public"
            }
        } else {
            c.ipv4_mode.as_str()
        };
        let mut addr = vec![match mode {
            "public" => info("Öffentliche IPv4-Adresse", &c.ipv4),
            "cgnat" => info_row("IPv4-Adresse", &c.ipv4, Some("nicht öffentlich – Adresse im Netz des Anbieters (Carrier-NAT)"), None, None).0,
            _ => info_row("Öffentliche IPv4-Adresse", "Keine eigene",
                Some("vermutlich DS-Lite: IPv4 läuft über einen Tunnel des Anbieters, erreichbar von außen ist nur IPv6"), None, None).0,
        }];
        if !c.ipv6.is_empty() {
            addr.push(info("IPv6-Adresse", &c.ipv6));
        }
        if !c.ipv6_prefix.is_empty() {
            addr.push(info("IPv6-Präfix", &c.ipv6_prefix));
        }
        self.details.append(&group_rows("Adressen", None, &addr));
        if let Some(p) = self.ext_holder.parent() {
            p.downcast::<gtk::Box>().unwrap().remove(&self.ext_holder);
        }
        self.details.append(&self.ext_holder);
        for g in dns_groups(&c) {
            self.details.append(&g);
        }

        let mut boxrows = vec![
            info("Modell", &c.model),
            info("FRITZ!OS", &c.firmware),
            info("Laufzeit seit Neustart", &fmt_duration(c.box_uptime)),
        ];
        if !c.serial.is_empty() {
            boxrows.push(info("Seriennummer", &c.serial));
        }
        self.details
            .append(&group_rows("FRITZ!Box", None, &boxrows));
        *self.conn.borrow_mut() = Some(c);
        self.render_external();
        self.render_docsis();
        self.page.show_content();
    }

    // ------------------------------------------------ Aus Sicht des Internets
    pub fn set_external_enabled(self: &Rc<Self>, on: bool) {
        *self.external_enabled.borrow_mut() = on;
        if !on {
            *self.external.borrow_mut() = None;
        }
        self.render_external();
    }

    pub fn set_external(self: &Rc<Self>, ext: Option<External>) {
        *self.external.borrow_mut() = ext;
        self.render_external();
    }

    fn render_external(self: &Rc<Self>) {
        clear_box(&self.ext_holder);
        let enabled = *self.external_enabled.borrow();
        let mut desc = format!("Mit diesen Adressen kommt dieser Rechner bei Webseiten an. Dafür fragt die App den Dienst {} – er erfährt dabei deine Adressen.", external::SERVICE);
        let switch = adw::SwitchRow::new();
        switch.set_title(&format!("Abfrage über {}", external::SERVICE));
        switch.set_active(enabled);
        let weak = Rc::downgrade(self);
        switch.connect_active_notify(move |r| {
            if let Some(me) = weak.upgrade() {
                let cb = me.on_external_toggle.borrow().clone();
                if let Some(cb) = cb {
                    let on = r.is_active();
                    // erst nach dem Signal neu aufbauen (die Zeile wird dabei ersetzt)
                    gtk::glib::idle_add_local_once(move || cb(on));
                }
            }
        });
        if !enabled {
            let g = group(Some("Aus Sicht des Internets"), Some(&desc));
            g.add(&switch);
            self.ext_holder.append(&g);
            return;
        }
        let btn = gtk::Button::from_icon_name("view-refresh-symbolic");
        btn.set_tooltip_text(Some("Erneut abfragen"));
        btn.set_valign(gtk::Align::Center);
        btn.add_css_class("flat");
        let r = self.on_external_refresh.clone();
        btn.connect_clicked(move |_| call(&r));
        let mut rows = Vec::new();
        match &*self.external.borrow() {
            None => rows.push(info("Wird abgefragt …", "")),
            Some(ext) => {
                let hints = external::describe(ext, self.conn.borrow().as_ref());
                for (key, val) in [("ipv4", &ext.ipv4), ("ipv6", &ext.ipv6)] {
                    let title = if key == "ipv4" { "IPv4" } else { "IPv6" };
                    match val {
                        Some(v) => rows.push(
                            info_row(title, v, hints.get(key).map(String::as_str), None, None).0,
                        ),
                        None => rows.push(
                            info_row(
                                title,
                                "–",
                                Some(
                                    ext.errors
                                        .get(key)
                                        .map(String::as_str)
                                        .unwrap_or("nicht ermittelt"),
                                ),
                                Some("dim-label"),
                                None,
                            )
                            .0,
                        ),
                    }
                }
                desc.push_str(&format!(
                    " Abgefragt um {} Uhr.",
                    ext.time.format("%H:%M:%S")
                ));
            }
        }
        let g = group(Some("Aus Sicht des Internets"), Some(&desc));
        g.set_header_suffix(Some(&btn));
        for r in &rows {
            g.add(r);
        }
        g.add(&switch);
        self.ext_holder.append(&g);
    }

    pub fn set_docsis(&self, d: Docsis) {
        *self.docsis.borrow_mut() = Some(d);
        self.render_docsis();
    }

    fn render_docsis(&self) {
        clear_box(&self.docsis_holder);
        let guard = self.docsis.borrow();
        let Some(d) = guard.as_ref() else { return };
        if d.ds.is_empty() && d.us.is_empty() {
            return;
        }
        let count = |chs: &[crate::model::Channel]| {
            let parts: Vec<String> = ["3.0", "3.1"]
                .iter()
                .map(|v| (v, chs.iter().filter(|c| c.version == *v).count()))
                .filter(|(_, n)| *n > 0)
                .map(|(v, n)| format!("{n}× {v}"))
                .collect();
            if parts.is_empty() {
                "–".to_string()
            } else {
                parts.join(" + ")
            }
        };
        let dsp: Vec<f64> = d.ds.iter().filter_map(|c| c.power).collect();
        let usp: Vec<f64> = d.us.iter().filter_map(|c| c.power).collect();
        let nonc: i64 = d.ds.iter().map(|c| c.noncorr.unwrap_or(0)).sum();
        let q_ds = worst(dsp.iter().map(|p| Some(q_ds_power(*p))));
        let q_us = worst(usp.iter().map(|p| Some(q_us_power(*p))));
        let q = worst([q_ds, q_us, Some(q_errors(nonc))]);
        let mut rows = vec![
            info_row(
                "Gesamtbewertung",
                quality_text(q),
                Some("nach üblichen Richtwerten für Kabelanschlüsse"),
                css_of(q),
                None,
            )
            .0,
            info("Downstream-Kanäle", &count(&d.ds)),
            info("Upstream-Kanäle", &count(&d.us)),
        ];
        let range = |v: &[f64]| {
            format!(
                "{} … {} dBmV",
                de_num(v.iter().cloned().fold(f64::INFINITY, f64::min), 1),
                de_num(v.iter().cloned().fold(f64::NEG_INFINITY, f64::max), 1)
            )
        };
        if !dsp.is_empty() {
            rows.push(info_row("Downstream-Pegel", &range(&dsp), None, css_of(q_ds), None).0);
        }
        if !usp.is_empty() {
            rows.push(info_row("Upstream-Pegel", &range(&usp), None, css_of(q_us), None).0);
        }
        rows.push(
            info_row(
                "Nicht korrigierbare Fehler",
                &de_int(nonc),
                None,
                Some(q_errors(nonc).css()),
                None,
            )
            .0,
        );
        self.docsis_holder.append(&group_rows(
            "DOCSIS-Kurzübersicht",
            Some("Details im Reiter „DOCSIS“"),
            &rows,
        ));
    }

    pub fn push_rates(&self, r: &Rates) {
        self.graph.push(r.rx_rate * 8.0, r.tx_rate * 8.0);
        self.tiles[0].set_label(&fmt_rate(r.rx_rate));
        self.tiles[1].set_label(&fmt_rate(r.tx_rate));
        self.tiles[2].set_label(&fmt_bytes_u(r.rx_total));
        self.tiles[3].set_label(&fmt_bytes_u(r.tx_total));
    }

    /// Für Screenshots: Gruppe „Adressen“ nach oben scrollen
    pub fn scroll_to_addresses(&self) {
        let target = self.details.first_child().and_then(|c| c.next_sibling());
        if let Some(t) = target {
            if let Some(p) =
                t.compute_point(&self.page.content, &gtk::graphene::Point::new(0.0, 0.0))
            {
                self.page.scroller.vadjustment().set_value(p.y() as f64);
            }
        }
    }

    /// zuletzt geladene Verbindungsdaten (für die Zielvorschläge im Reiter Tools)
    pub fn connection(&self) -> Option<Connection> {
        self.conn.borrow().clone()
    }

    pub fn reset(&self) {
        self.page.reset();
        *self.conn.borrow_mut() = None;
        *self.docsis.borrow_mut() = None;
        clear_box(&self.docsis_holder);
    }
}
