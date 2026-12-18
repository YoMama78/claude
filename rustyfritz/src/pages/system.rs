//! Reiter „System“: Temperatur, Prozessor, Arbeitsspeicher und Speicher der FRITZ!Box.

use crate::charts::{legend, series, Fmt, LineChart, UP_COLOR};
use crate::model::System;
use crate::util::*;
use crate::widgets::*;
use adw::prelude::*;
use std::rc::Rc;

const TEMP_COLOR: &str = "orange";
const CPU_COLOR: &str = "purple";
const CACHE_COLOR: &str = "neutral";

fn q_temp(t: f64) -> Quality {
    if t < 75.0 {
        Quality::Good
    } else if t < 90.0 {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

fn q_load(p: f64) -> Quality {
    if p < 70.0 {
        Quality::Good
    } else if p < 90.0 {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

fn pct(v: Option<f64>) -> String {
    v.map(|v| format!("{} %", de_num(v, 0)))
        .unwrap_or_else(|| "–".into())
}

/// Die Box liefert den neuesten Wert zuerst – für Diagramme umdrehen.
fn chrono(values: &[f64]) -> Vec<f64> {
    values.iter().rev().cloned().collect()
}

fn span(n: usize, interval: Option<i64>) -> Option<String> {
    let i = interval.filter(|i| *i > 0)?;
    if n == 0 {
        return None;
    }
    let secs = n as f64 * i as f64;
    Some(if secs >= 3600.0 {
        let h = (secs / 3600.0).round() as i64;
        format!("etwa {h} Stunde{}", if h == 1 { "" } else { "n" })
    } else {
        let m = (secs / 60.0).round() as i64;
        format!("etwa {m} Minute{}", if m == 1 { "" } else { "n" })
    })
}

pub struct SystemPage {
    pub page: Page,
}

impl SystemPage {
    pub fn new() -> Rc<Self> {
        Rc::new(SystemPage {
            page: Page::new("fritz-system-symbolic", 1100),
        })
    }

    pub fn update(&self, d: System) {
        let content = &self.page.content;
        clear_box(content);
        let (temp, cpu, freq) = (&d.temp, &d.cpu, &d.freq);
        let (used, cache, free) = (&d.ram_used, &d.ram_cache, &d.ram_free);
        let hint = match span(temp.len().max(cpu.len()), d.interval) {
            Some(s) => format!("Verlauf, neuester Wert rechts ({s})"),
            None => "Verlauf, neuester Wert rechts".into(),
        };
        let t_now = temp.first().cloned();
        let c_now = cpu.first().cloned();
        let t_max = temp.iter().cloned().reduce(f64::max);
        let ram_now = used.first().and_then(|u| {
            let total = u + cache.first().unwrap_or(&0.0) + free.first().unwrap_or(&0.0);
            (total != 0.0).then(|| u / total * 100.0)
        });
        let deg = |v: Option<f64>| {
            v.map(|v| format!("{} °C", de_num(v, 0)))
                .unwrap_or_else(|| "–".into())
        };
        let tiles = [
            tile(
                "CPU-Temperatur",
                &deg(t_now),
                t_now.map(|t| q_temp(t).css()),
                Some("fritz-system-symbolic"),
            ),
            tile(
                "Höchste Temperatur",
                &deg(t_max),
                t_max.map(|t| q_temp(t).css()),
                None,
            ),
            tile(
                "CPU-Auslastung",
                &pct(c_now),
                c_now.map(|c| q_load(c).css()),
                None,
            ),
            tile("Arbeitsspeicher belegt", &pct(ram_now), None, None),
        ];
        let ov = group(Some("Übersicht"), None);
        ov.add(&tile_row(&tiles, 2, 4));
        content.append(&ov);

        let deg_axis: Fmt = Rc::new(|v| format!("{} °C", de_num(v, 0)));
        let pct_axis: Fmt = Rc::new(|v| format!("{} %", de_num(v, 0)));
        if !temp.is_empty() {
            let ch = LineChart::new(deg_axis, true);
            ch.set_data(vec![series(&chrono(temp), TEMP_COLOR)], Some((30.0, 80.0)));
            let g = group(Some("CPU-Temperatur"), Some(&hint));
            g.add(&chart_card(&ch.area));
            content.append(&g);
        }
        if !cpu.is_empty() {
            let ch = LineChart::new(pct_axis.clone(), true);
            ch.set_data(vec![series(&chrono(cpu), CPU_COLOR)], Some((0.0, 100.0)));
            let desc = match freq.first().filter(|f| **f != 0.0) {
                Some(f) => format!("{hint} · Takt aktuell {} MHz", de_num(*f, 0)),
                None => hint.clone(),
            };
            let g = group(Some("CPU-Auslastung"), Some(&desc));
            g.add(&chart_card(&ch.area));
            content.append(&g);
        }
        if !used.is_empty() || !free.is_empty() {
            let g = group(
                Some("Arbeitsspeicher"),
                Some("Anteile am gesamten Arbeitsspeicher"),
            );
            g.set_header_suffix(Some(&legend(&[
                ("Belegt", UP_COLOR),
                ("Cache", CACHE_COLOR),
            ])));
            let (u, c, f) = (
                *used.first().unwrap_or(&0.0),
                *cache.first().unwrap_or(&0.0),
                *free.first().unwrap_or(&0.0),
            );
            let total = if u + c + f == 0.0 { 100.0 } else { u + c + f };
            for (title, val, sub) in [
                ("Fest belegt", u, Some("von Programmen genutzt")),
                ("Cache", c, Some("kann bei Bedarf freigegeben werden")),
                ("Frei", f, None),
            ] {
                g.add(&level_row(
                    title,
                    val / total,
                    &pct(Some(val / total * 100.0)),
                    sub,
                    None,
                ));
            }
            if used.len() > 1 {
                let ch = LineChart::new(pct_axis, false);
                ch.set_data(
                    vec![
                        series(&chrono(used), UP_COLOR),
                        series(&chrono(cache), CACHE_COLOR),
                    ],
                    Some((0.0, 100.0)),
                );
                g.add(&spacer(12));
                g.add(&chart_card(&ch.area));
            }
            content.append(&g);
        }

        let g = group(
            Some("Speicher (NAS)"),
            Some("Interner Speicher und angeschlossene USB-Speicher"),
        );
        if d.storage.is_empty() {
            g.add(&wrap_label(
                "Kein Speicher gefunden. Ist „Speicher (NAS)“ aktiv und hat der Benutzer das Recht „Zugang zu \
                 NAS-Inhalten“? Unter Menü › Rohdaten anzeigen steht, was die Box geantwortet hat.", &["dim-label", "caption"]));
        }
        for s in &d.storage {
            let frac = match s.used {
                Some(u) if s.total != 0 => u as f64 / s.total as f64,
                _ => 0.0,
            };
            let css = if frac > 0.95 {
                Some("error")
            } else if frac > 0.85 {
                Some("warning")
            } else {
                None
            };
            g.add(&level_row(
                &s.name,
                frac,
                &format!(
                    "{} frei von {}",
                    fmt_bytes(s.free.map(|f| f as f64)),
                    fmt_bytes(Some(s.total as f64))
                ),
                (!s.kind.is_empty()).then_some(s.kind.as_str()),
                css,
            ));
        }
        content.append(&g);
        content.append(&wrap_label(
            "Die Werte stammen aus der Energie- und Systemübersicht der FRITZ!Box (query.lua, nicht offiziell \
             dokumentiert). Temperaturen bis etwa 75 °C sind für FRITZ!Boxen normal.", &["caption", "dim-label"]));
        self.page.show_content();
    }
}
