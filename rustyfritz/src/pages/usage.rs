//! Reiter „Verbrauch“: Onlinezähler und Datenvolumen der laufenden Verbindung.

use crate::charts::{legend, BarChart, Fmt, Series, DOWN_COLOR, UP_COLOR};
use crate::model::{FritzError, Rates, Usage};
use crate::util::*;
use crate::widgets::*;
use adw::prelude::*;
use std::cell::Cell;
use std::rc::Rc;

pub struct UsagePage {
    pub page: Page,
    body: gtk::Box,
    r_rx: gtk::Label,
    r_tx: gtk::Label,
    r_sum: gtk::Label,
    r_rate: gtk::Label,
    error_shown: Cell<bool>,
}

impl UsagePage {
    pub fn new() -> Rc<Self> {
        let page = Page::new("fritz-usage-symbolic", 1100);
        let body = vbox(24);
        page.content.append(&body);
        let (rx, r_rx) = info_row("Empfangen", "–", None, None, Some("go-down-symbolic"));
        let (tx, r_tx) = info_row("Gesendet", "–", None, None, Some("go-up-symbolic"));
        let (sum, r_sum) = info_row("Gesamt", "–", None, None, None);
        let (rate, r_rate) = info_row("Aktueller Durchsatz", "–", None, None, None);
        page.content.append(&group_rows(
            "Aktuelle Internetverbindung",
            Some("Datenvolumen seit dem letzten Verbindungsaufbau, live aktualisiert"),
            &[rx, tx, sum, rate],
        ));
        page.content.append(&wrap_label(
            "Die Werte stammen aus dem Onlinezähler der FRITZ!Box und können von den Abrechnungsdaten deines \
             Anbieters abweichen.", &["caption", "dim-label"]));
        Rc::new(UsagePage {
            page,
            body,
            r_rx,
            r_tx,
            r_sum,
            r_rate,
            error_shown: Cell::new(false),
        })
    }

    pub fn update(&self, usage: Usage) {
        self.error_shown.set(false);
        clear_box(&self.body);
        let periods = &usage.periods;
        if periods.is_empty() {
            self.body.append(&wrap_label(
                "Der Onlinezähler lieferte keine Daten. Ist er unter Internet › Online-Monitor › Onlinezähler aktiviert?",
                &["dim-label"]));
            self.page.show_content();
            return;
        }
        let tiles: Vec<gtk::Box> = [
            ("Today", "Heute"),
            ("ThisMonth", "Aktueller Monat"),
            ("LastMonth", "Vormonat"),
        ]
        .iter()
        .filter_map(|(k, cap)| {
            periods.iter().find(|p| p.key == *k).map(|p| {
                tile(
                    cap,
                    &fmt_bytes_u(p.rx + p.tx),
                    None,
                    Some("fritz-usage-symbolic"),
                )
            })
        })
        .collect();
        if !tiles.is_empty() {
            self.body.append(&tile_row(&tiles, 1, 3));
        }

        let vfmt: Fmt = Rc::new(|v| fmt_bytes(Some(v)));
        let afmt: Fmt = Rc::new(|v| {
            if v == 0.0 {
                "0".into()
            } else {
                fmt_bytes(Some(v))
            }
        });
        let chart = BarChart::new(220, vfmt, afmt, true);
        chart.set_data(
            periods.iter().map(|p| p.label.clone()).collect(),
            vec![
                Series {
                    values: periods.iter().map(|p| Some(p.rx as f64)).collect(),
                    color: DOWN_COLOR,
                },
                Series {
                    values: periods.iter().map(|p| Some(p.tx as f64)).collect(),
                    color: UP_COLOR,
                },
            ],
            None,
            vec![],
            None,
        );
        let g = group(Some("Onlinezähler"), None);
        g.set_header_suffix(Some(&legend(&[
            ("Empfangen", DOWN_COLOR),
            ("Gesendet", UP_COLOR),
        ])));
        g.add(&chart_card(&chart.area));
        g.add(&spacer(12));

        let has_online = periods
            .iter()
            .any(|p| p.online.as_deref().map(|o| !o.is_empty()).unwrap_or(false));
        let has_conn = periods.iter().any(|p| p.connections.is_some());
        let mut cols = vec![
            ("Zeitraum", 0.0),
            ("Empfangen", 1.0),
            ("Gesendet", 1.0),
            ("Gesamt", 1.0),
        ];
        if has_online {
            cols.push(("Onlinezeit", 1.0));
        }
        if has_conn {
            cols.push(("Verbindungen", 1.0));
        }
        let rows = periods
            .iter()
            .map(|p| {
                let mut r: Vec<Cell2> = vec![
                    p.label.as_str().into(),
                    fmt_bytes_u(p.rx).into(),
                    fmt_bytes_u(p.tx).into(),
                    Cell2(fmt_bytes_u(p.rx + p.tx), Some("heading")),
                ];
                if has_online {
                    r.push(fmt_online(p.online.as_deref()).into());
                }
                if has_conn {
                    r.push(
                        p.connections
                            .map(|c| c.to_string())
                            .unwrap_or_else(|| "–".into())
                            .into(),
                    );
                }
                r
            })
            .collect();
        g.add(&table(&cols, rows));
        self.body.append(&g);
        self.page.show_content();
    }

    /// Fehler des Onlinezählers nur im oberen Bereich zeigen – das Live-Datenvolumen der laufenden
    /// Verbindung kommt über TR-064 und bleibt sichtbar.
    pub fn show_error(&self, err: &FritzError) {
        if self.page.loaded.get() && self.body.first_child().is_some() && !self.error_shown.get() {
            self.page.show_error(err);
            return;
        }
        clear_box(&self.body);
        self.error_shown.set(true);
        self.body.append(&compact_status(
            "fritz-usage-symbolic",
            "Onlinezähler nicht verfügbar",
            &err.to_string(),
            Some(self.page.on_retry.clone()),
        ));
        self.page.show_content();
    }

    pub fn push_rates(&self, r: &Rates) {
        self.r_rx.set_label(&fmt_bytes_u(r.rx_total));
        self.r_tx.set_label(&fmt_bytes_u(r.tx_total));
        self.r_sum.set_label(&fmt_bytes_u(r.rx_total + r.tx_total));
        self.r_rate.set_label(&format!(
            "↓ {}   ↑ {}",
            fmt_rate(r.rx_rate),
            fmt_rate(r.tx_rate)
        ));
    }
}
