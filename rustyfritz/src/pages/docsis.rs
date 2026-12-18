//! Reiter „DOCSIS“: Kanäle, Pegel, Signalqualität und Fehlerzähler.

use crate::charts::{legend, BarChart, Fmt, Series};
use crate::model::{Channel, Docsis};
use crate::util::*;
use crate::widgets::*;
use adw::prelude::*;
use std::cell::RefCell;
use std::rc::Rc;

fn freq(c: &Channel) -> String {
    let Some(f) = c.freq.as_deref().filter(|f| !f.is_empty()) else {
        return "–".into();
    };
    if f.contains('-') {
        return f.replace('.', ",").replace(" - ", "–") + " MHz";
    }
    match c.freq_mhz {
        Some(fm) => format!(
            "{} MHz",
            de_num(
                fm,
                if fm < 100.0 || fm.fract() != 0.0 {
                    1
                } else {
                    0
                }
            )
        ),
        None => f.to_string(),
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Col {
    Id,
    Freq,
    Modulation,
    Power,
    Mse,
    Mer,
    Latency,
    Plc,
    Fft,
    Corr,
    NonCorr,
    Multiplex,
}

const DS_COLUMNS: &[(Col, &str, f32)] = &[
    (Col::Id, "Kanal", 0.0),
    (Col::Freq, "Frequenz", 1.0),
    (Col::Modulation, "Modulation", 0.0),
    (Col::Power, "Pegel (dBmV)", 1.0),
    (Col::Mse, "MSE (dB)", 1.0),
    (Col::Mer, "MER (dB)", 1.0),
    (Col::Latency, "Latenz (ms)", 1.0),
    (Col::Plc, "PLC", 1.0),
    (Col::Fft, "FFT", 0.0),
    (Col::Corr, "Korr. Fehler", 1.0),
    (Col::NonCorr, "Nicht korr. Fehler", 1.0),
];
const US_COLUMNS: &[(Col, &str, f32)] = &[
    (Col::Id, "Kanal", 0.0),
    (Col::Freq, "Frequenz", 1.0),
    (Col::Modulation, "Modulation", 0.0),
    (Col::Multiplex, "Multiplex", 0.0),
    (Col::Fft, "FFT", 0.0),
    (Col::Power, "Pegel (dBmV)", 1.0),
];

fn opt_s(v: &Option<String>) -> Option<&str> {
    v.as_deref().filter(|s| !s.is_empty())
}

/// Zelle (Text, Bewertung) – None, wenn der Kanal den Wert nicht hat
fn cell(ch: &Channel, col: Col, upstream: bool) -> Option<Cell2> {
    let q = |x: Quality| Some(x.css());
    Some(match col {
        Col::Id => Cell2(opt_s(&ch.id)?.into(), None),
        Col::Freq => Cell2(freq(ch), None),
        Col::Modulation => Cell2(opt_s(&ch.modulation)?.into(), None),
        Col::Multiplex => Cell2(opt_s(&ch.multiplex)?.into(), None),
        Col::Fft => Cell2(opt_s(&ch.fft)?.into(), None),
        Col::Plc => Cell2(opt_s(&ch.plc)?.into(), None),
        Col::Power => {
            let p = ch.power?;
            Cell2(
                de_num(p, 1),
                q(if upstream {
                    q_us_power(p)
                } else {
                    q_ds_power(p)
                }),
            )
        }
        Col::Mse => Cell2(de_num(ch.mse?, 1), q(q_mse(ch.mse?))),
        Col::Mer => Cell2(de_num(ch.mer?, 1), q(q_mer(ch.mer?))),
        Col::Latency => Cell2(de_num(ch.latency?, 2), None),
        Col::Corr => Cell2(de_int(ch.corr?), None),
        Col::NonCorr => Cell2(de_int(ch.noncorr?), q(q_errors(ch.noncorr?))),
    })
}

fn channel_table(channels: &[&Channel], columns: &[(Col, &str, f32)], upstream: bool) -> gtk::Box {
    let cols: Vec<_> = columns
        .iter()
        .filter(|(c, _, _)| {
            matches!(c, Col::Id | Col::Freq)
                || channels.iter().any(|ch| cell(ch, *c, upstream).is_some())
        })
        .collect();
    let rows = channels
        .iter()
        .map(|ch| {
            cols.iter()
                .map(|(c, _, _)| cell(ch, *c, upstream).unwrap_or_else(|| "–".into()))
                .collect()
        })
        .collect();
    table(
        &cols.iter().map(|(_, t, a)| (*t, *a)).collect::<Vec<_>>(),
        rows,
    )
}

pub struct DocsisPage {
    pub page: Page,
    pub on_quality: RefCell<Option<Rc<dyn Fn(Option<Quality>)>>>,
}

impl DocsisPage {
    pub fn new() -> Rc<Self> {
        Rc::new(DocsisPage {
            page: Page::new("fritz-docsis-symbolic", 1250),
            on_quality: RefCell::new(None),
        })
    }

    fn chart_group(
        title: &str,
        desc: &str,
        chart: &BarChart,
        leg: Option<gtk::Box>,
    ) -> adw::PreferencesGroup {
        let g = group(Some(title), Some(desc));
        if let Some(l) = leg {
            g.set_header_suffix(Some(&l));
        }
        g.add(&chart_card(&chart.area));
        g
    }

    pub fn update(&self, d: Docsis) {
        let content = &self.page.content;
        clear_box(content);
        let (ds, us) = (&d.ds, &d.us);
        if ds.is_empty() && us.is_empty() {
            content.append(&wrap_label(
                "Die FRITZ!Box hat keine DOCSIS-Kanaldaten geliefert. Das ist normal, wenn es kein Kabelmodell ist \
                 oder das Modem gerade synchronisiert.", &["dim-label"]));
            self.page.show_content();
            return;
        }
        let dsp: Vec<f64> = ds.iter().filter_map(|c| c.power).collect();
        let usp: Vec<f64> = us.iter().filter_map(|c| c.power).collect();
        let corr: i64 = ds.iter().map(|c| c.corr.unwrap_or(0)).sum();
        let nonc: i64 = ds.iter().map(|c| c.noncorr.unwrap_or(0)).sum();
        let mut snr: Vec<Option<Quality>> = ds
            .iter()
            .filter_map(|c| c.mse)
            .map(|v| Some(q_mse(v)))
            .collect();
        snr.extend(ds.iter().filter_map(|c| c.mer).map(|v| Some(q_mer(v))));
        let q_dsp = worst(dsp.iter().map(|p| Some(q_ds_power(*p))));
        let q_usp = worst(usp.iter().map(|p| Some(q_us_power(*p))));
        let q_snr = worst(snr.iter().cloned());
        let overall = worst([q_dsp, q_usp, Some(q_errors(nonc)), q_snr]);
        let cb = self.on_quality.borrow().clone();
        if let Some(cb) = cb {
            cb(overall);
        }
        let range = |v: &[f64]| {
            if v.is_empty() {
                "–".to_string()
            } else {
                format!(
                    "{} … {} dBmV",
                    de_num(v.iter().cloned().fold(f64::INFINITY, f64::min), 1),
                    de_num(v.iter().cloned().fold(f64::NEG_INFINITY, f64::max), 1)
                )
            }
        };
        let tiles = [
            tile(
                "Gesamtbewertung",
                quality_text(overall),
                css_of(overall),
                None,
            ),
            tile(
                "Downstream-Kanäle",
                &ds.len().to_string(),
                None,
                Some("go-down-symbolic"),
            ),
            tile(
                "Upstream-Kanäle",
                &us.len().to_string(),
                None,
                Some("go-up-symbolic"),
            ),
            tile("Downstream-Pegel", &range(&dsp), css_of(q_dsp), None),
            tile("Upstream-Pegel", &range(&usp), css_of(q_usp), None),
            tile("Korrigierbare Fehler", &de_int(corr), None, None),
            tile(
                "Nicht korrigierbare Fehler",
                &de_int(nonc),
                Some(q_errors(nonc).css()),
                None,
            ),
            tile(
                "Signal-Rausch-Abstand",
                if snr.is_empty() {
                    "–"
                } else {
                    quality_text(q_snr)
                },
                css_of(q_snr),
                None,
            ),
        ];
        let overview = group(Some("Übersicht"), None);
        overview.add(&tile_row(&tiles, 2, 4));
        content.append(&overview);

        let leg = || {
            legend(&[
                ("Gut", Quality::color(Some(Quality::Good))),
                ("Grenzwertig", Quality::color(Some(Quality::Warn))),
                ("Außerhalb", Quality::color(Some(Quality::Bad))),
            ])
        };
        let vfmt: Fmt = Rc::new(|v| de_num(v, 1));
        let afmt: Fmt = Rc::new(|v| de_num(v, 0));
        let warn = Quality::color(Some(Quality::Warn));
        if !dsp.is_empty() {
            let chs: Vec<&Channel> = ds.iter().filter(|c| c.power.is_some()).collect();
            let chart = BarChart::new(210, vfmt.clone(), afmt.clone(), false);
            chart.set_data(
                chs.iter()
                    .map(|c| c.id.clone().unwrap_or_default())
                    .collect(),
                vec![Series {
                    values: chs.iter().map(|c| c.power).collect(),
                    color: "neutral",
                }],
                Some(
                    chs.iter()
                        .map(|c| Quality::color(Some(q_ds_power(c.power.unwrap()))))
                        .collect(),
                ),
                vec![(-7.0, warn), (15.0, warn)],
                Some((-10.0, 20.0)),
            );
            content.append(&Self::chart_group(
                "Downstream-Pegel je Kanal (dBmV)",
                "Richtwert etwa −7 bis +15 dBmV",
                &chart,
                Some(leg()),
            ));
        }
        if !usp.is_empty() {
            let chs: Vec<&Channel> = us.iter().filter(|c| c.power.is_some()).collect();
            let chart = BarChart::new(170, vfmt, afmt, true);
            chart.set_data(
                chs.iter()
                    .map(|c| c.id.clone().unwrap_or_default())
                    .collect(),
                vec![Series {
                    values: chs.iter().map(|c| c.power).collect(),
                    color: "neutral",
                }],
                Some(
                    chs.iter()
                        .map(|c| Quality::color(Some(q_us_power(c.power.unwrap()))))
                        .collect(),
                ),
                vec![(35.0, warn), (51.0, warn)],
                Some((30.0, 55.0)),
            );
            content.append(&Self::chart_group(
                "Upstream-Pegel je Kanal (dBmV)",
                "Richtwert etwa 35 bis 51 dBmV",
                &chart,
                None,
            ));
        }

        for (chans, cols, title, upstream) in [
            (
                ds.iter().filter(|c| c.version == "3.0").collect::<Vec<_>>(),
                DS_COLUMNS,
                "Downstream DOCSIS 3.0",
                false,
            ),
            (
                ds.iter().filter(|c| c.version == "3.1").collect(),
                DS_COLUMNS,
                "Downstream DOCSIS 3.1 (OFDM)",
                false,
            ),
            (
                us.iter().filter(|c| c.version == "3.0").collect(),
                US_COLUMNS,
                "Upstream DOCSIS 3.0",
                true,
            ),
            (
                us.iter().filter(|c| c.version == "3.1").collect(),
                US_COLUMNS,
                "Upstream DOCSIS 3.1 (OFDMA)",
                true,
            ),
        ] {
            if !chans.is_empty() {
                let g = group(
                    Some(&format!(
                        "{title} – {} {}",
                        chans.len(),
                        if chans.len() == 1 { "Kanal" } else { "Kanäle" }
                    )),
                    None,
                );
                g.add(&channel_table(&chans, cols, upstream));
                content.append(&g);
            }
        }
        content.append(&wrap_label(
            "Farben zeigen übliche Richtwerte für Kabelanschlüsse (Downstream-Pegel −7 … +15 dBmV, Upstream-Pegel \
             35 … 51 dBmV, MSE ≤ −33 dB, MER ≥ 35 dB). Sie dienen der Orientierung; verbindlich sind die Messungen \
             deines Netzbetreibers. Fehlerzähler laufen seit der letzten Synchronisierung auf.", &["caption", "dim-label"]));
        self.page.show_content();
    }
}
