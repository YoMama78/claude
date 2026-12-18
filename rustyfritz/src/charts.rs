//! Diagramme mit Cairo: Live-Durchsatz, Balken, Linien, Legende.
//! Farben sind Schlüssel der aktiven Palette (theme.rs), damit ein Designwechsel sofort wirkt.

use crate::theme;
use crate::util::fmt_bits;
use crate::widgets::{hbox, label};
use gtk::prelude::*;
use gtk::{cairo, pango};
use std::cell::RefCell;
use std::collections::VecDeque;
use std::f64::consts::PI;
use std::rc::Rc;

pub const DOWN_COLOR: &str = "down";
pub const UP_COLOR: &str = "up";

pub type Fmt = Rc<dyn Fn(f64) -> String>;

pub fn nice_max(v: f64) -> f64 {
    if v <= 0.0 {
        return 1.0;
    }
    let exp = 10f64.powf(v.log10().floor());
    for m in [1.0, 2.0, 2.5, 5.0, 10.0] {
        if v <= m * exp {
            return m * exp;
        }
    }
    10.0 * exp
}

pub fn nice_scale(vmin: f64, mut vmax: f64, ticks: f64) -> (f64, f64, f64) {
    if vmax <= vmin {
        vmax = vmin + 1.0;
    }
    let raw = (vmax - vmin) / ticks;
    let exp = 10f64.powf(raw.log10().floor());
    let mut step = [1.0, 2.0, 2.5, 5.0, 10.0]
        .iter()
        .map(|m| m * exp)
        .find(|s| *s >= raw)
        .unwrap_or(10.0 * exp);
    let mut lo = (vmin / step).floor() * step;
    let mut hi = (vmax / step).ceil() * step;
    while (hi - lo) / step > ticks + 1.0 {
        step = [2.0, 2.5, 5.0, 10.0, 20.0]
            .iter()
            .map(|m| m * exp)
            .find(|s| *s > step)
            .unwrap_or(step * 2.0);
        lo = (vmin / step).floor() * step;
        hi = (vmax / step).ceil() * step;
    }
    (lo, hi, step)
}

fn fg(w: &gtk::DrawingArea) -> (f64, f64, f64) {
    let c = w.color();
    (c.red() as f64, c.green() as f64, c.blue() as f64)
}

#[allow(clippy::too_many_arguments)]
fn text(
    w: &gtk::DrawingArea,
    cr: &cairo::Context,
    t: &str,
    x: f64,
    y: f64,
    align: f64,
    valign: f64,
    alpha: f64,
    size: Option<f64>,
) {
    let layout = w.create_pango_layout(Some(t));
    if let Some(s) = size {
        let mut desc = w.pango_context().font_description().unwrap_or_default();
        desc.set_size((s * pango::SCALE as f64) as i32);
        layout.set_font_description(Some(&desc));
    }
    let (tw, th) = layout.pixel_size();
    let (r, g, b) = fg(w);
    cr.set_source_rgba(r, g, b, alpha);
    cr.move_to(x - tw as f64 * align, y - th as f64 * valign);
    pangocairo::functions::show_layout(cr, &layout);
}

fn set_rgb(cr: &cairo::Context, key: &str, alpha: f64) {
    let (r, g, b) = theme::rgb(key);
    cr.set_source_rgba(r, g, b, alpha);
}

fn hline(cr: &cairo::Context, x0: f64, x1: f64, y: f64) {
    cr.move_to(x0, y + 0.5);
    cr.line_to(x1, y + 0.5);
    let _ = cr.stroke();
}

fn grid_and_refs(
    w: &gtk::DrawingArea,
    cr: &cairo::Context,
    left: f64,
    pw: f64,
    lo: f64,
    hi: f64,
    step: f64,
    ypos: &dyn Fn(f64) -> f64,
    axis: &Fmt,
    refs: &[(f64, &'static str)],
) {
    let (fr, fgc, fb) = fg(w);
    cr.set_line_width(1.0);
    let mut v = lo;
    while v <= hi + step / 2.0 {
        cr.set_source_rgba(fr, fgc, fb, 0.12);
        hline(cr, left, left + pw, ypos(v));
        text(
            w,
            cr,
            &axis(v),
            left - 8.0,
            ypos(v),
            1.0,
            0.5,
            0.55,
            Some(8.0),
        );
        v += step;
    }
    for (r, col) in refs {
        set_rgb(cr, col, 0.8);
        cr.set_dash(&[4.0, 4.0], 0.0);
        hline(cr, left, left + pw, ypos(*r));
        cr.set_dash(&[], 0.0);
    }
}

// ------------------------------------------------------------ Live-Durchsatz
/// Live-Durchsatz (Download als Fläche, Upload als Linie)
#[derive(Clone)]
pub struct RateGraph {
    pub area: gtk::DrawingArea,
    data: Rc<RefCell<(VecDeque<f64>, VecDeque<f64>)>>,
}

const CAPACITY: usize = 150;

impl RateGraph {
    pub fn new() -> Self {
        let area = gtk::DrawingArea::new();
        area.set_content_height(170);
        area.set_hexpand(true);
        let data: Rc<RefCell<(VecDeque<f64>, VecDeque<f64>)>> = Rc::default();
        let d = data.clone();
        area.set_draw_func(move |a, cr, w, h| {
            let (rx, tx) = &*d.borrow();
            let (left, right, top, bottom) = (74.0, 10.0, 10.0, 8.0);
            let pw = (w as f64 - left - right).max(10.0);
            let ph = (h as f64 - top - bottom).max(10.0);
            let peak = rx.iter().chain(tx.iter()).cloned().fold(1e6, f64::max);
            let top_val = nice_max(peak * 1.1);
            let (fr, fgc, fb) = fg(a);
            cr.set_line_width(1.0);
            for i in 0..5 {
                let y = top + ph - ph * i as f64 / 4.0;
                cr.set_source_rgba(fr, fgc, fb, 0.12);
                hline(cr, left, left + pw, y);
                let t = if i == 0 {
                    "0".to_string()
                } else {
                    fmt_bits(top_val * i as f64 / 4.0)
                };
                text(a, cr, &t, left - 8.0, y, 1.0, 0.5, 0.55, Some(8.0));
            }
            let step = pw / (CAPACITY - 1) as f64;
            let path = |values: &VecDeque<f64>| {
                let n = values.len();
                for (i, v) in values.iter().enumerate() {
                    let x = left + pw - (n - 1 - i) as f64 * step;
                    let y = top + ph - ph * (v / top_val).min(1.0);
                    if i == 0 {
                        cr.move_to(x, y)
                    } else {
                        cr.line_to(x, y)
                    }
                }
                n
            };
            if rx.len() > 1 {
                let n = path(rx);
                cr.line_to(left + pw, top + ph);
                cr.line_to(left + pw - (n - 1) as f64 * step, top + ph);
                cr.close_path();
                set_rgb(cr, DOWN_COLOR, 0.22);
                let _ = cr.fill();
                path(rx);
                set_rgb(cr, DOWN_COLOR, 1.0);
                cr.set_line_width(2.0);
                let _ = cr.stroke();
            }
            if tx.len() > 1 {
                path(tx);
                set_rgb(cr, UP_COLOR, 1.0);
                cr.set_line_width(2.0);
                let _ = cr.stroke();
            }
            if rx.len() <= 1 {
                text(
                    a,
                    cr,
                    "Messung läuft …",
                    left + pw / 2.0,
                    top + ph / 2.0,
                    0.5,
                    0.5,
                    0.5,
                    None,
                );
            }
        });
        RateGraph { area, data }
    }

    pub fn push(&self, rx_bits: f64, tx_bits: f64) {
        {
            let mut d = self.data.borrow_mut();
            d.0.push_back(rx_bits);
            d.1.push_back(tx_bits);
            while d.0.len() > CAPACITY {
                d.0.pop_front();
            }
            while d.1.len() > CAPACITY {
                d.1.pop_front();
            }
        }
        self.area.queue_draw();
    }

    pub fn clear(&self) {
        let mut d = self.data.borrow_mut();
        d.0.clear();
        d.1.clear();
    }
}

// ------------------------------------------------------------- Balken
pub struct Series {
    pub values: Vec<Option<f64>>,
    pub color: &'static str,
}

#[derive(Default)]
struct BarData {
    labels: Vec<String>,
    series: Vec<Series>,
    bar_colors: Option<Vec<&'static str>>,
    refs: Vec<(f64, &'static str)>,
    vrange: Option<(f64, f64)>,
}

/// Einfaches Balkendiagramm (gruppiert, auch mit negativen Werten)
pub struct BarChart {
    pub area: gtk::DrawingArea,
    data: Rc<RefCell<BarData>>,
}

fn round_rect(cr: &cairo::Context, x: f64, y: f64, w: f64, h: f64, r: f64) {
    let r = r.min(w / 2.0).min(h / 2.0);
    cr.new_sub_path();
    cr.arc(x + w - r, y + r, r, -PI / 2.0, 0.0);
    cr.arc(x + w - r, y + h - r, r, 0.0, PI / 2.0);
    cr.arc(x + r, y + h - r, r, PI / 2.0, PI);
    cr.arc(x + r, y + r, r, PI, 3.0 * PI / 2.0);
    cr.close_path();
}

impl BarChart {
    pub fn new(height: i32, value_fmt: Fmt, axis_fmt: Fmt, show_values: bool) -> Self {
        let area = gtk::DrawingArea::new();
        area.set_content_height(height);
        area.set_hexpand(true);
        let data: Rc<RefCell<BarData>> = Rc::default();
        let d = data.clone();
        area.set_draw_func(move |a, cr, w, h| {
            let d = d.borrow();
            if d.labels.is_empty() || d.series.is_empty() {
                return;
            }
            let (left, right, top, bottom) =
                (64.0, 8.0, if show_values { 22.0 } else { 10.0 }, 24.0);
            let pw = (w as f64 - left - right).max(10.0);
            let ph = (h as f64 - top - bottom).max(10.0);
            let mut vals: Vec<f64> = d
                .series
                .iter()
                .flat_map(|s| s.values.iter().flatten().cloned())
                .collect();
            vals.extend(d.refs.iter().map(|r| r.0));
            match d.vrange {
                Some((x, y)) => vals.extend([x, y]),
                None => vals.push(0.0),
            }
            let vmin = vals.iter().cloned().fold(f64::INFINITY, f64::min);
            let vmax = vals.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
            let (lo, hi, step) = nice_scale(vmin, vmax, 4.0);
            let span = hi - lo;
            let base = if lo <= 0.0 && 0.0 <= hi {
                0.0
            } else if lo > 0.0 {
                lo
            } else {
                hi
            };
            let ypos = |v: f64| top + ph - (v - lo) / span * ph;
            grid_and_refs(a, cr, left, pw, lo, hi, step, &ypos, &axis_fmt, &d.refs);
            if lo < 0.0 && 0.0 < hi {
                let (fr, fgc, fb) = fg(a);
                cr.set_source_rgba(fr, fgc, fb, 0.45);
                hline(cr, left, left + pw, ypos(0.0));
            }
            let n = d.labels.len();
            let ns = d.series.len();
            let slot = pw / n as f64;
            let gap = slot * if n < 12 { 0.22 } else { 0.18 };
            let bw = ((slot - gap) / ns as f64).min(56.0);
            let gap = slot - bw * ns as f64;
            let every = ((n as f64 / (pw / 28.0).max(1.0)).ceil() as usize).max(1);
            for (i, lab) in d.labels.iter().enumerate() {
                let x0 = left + i as f64 * slot + gap / 2.0;
                for (s, ser) in d.series.iter().enumerate() {
                    let Some(v) = ser.values.get(i).cloned().flatten() else {
                        continue;
                    };
                    let col = match (&d.bar_colors, ns) {
                        (Some(c), 1) => c.get(i).copied().unwrap_or(ser.color),
                        _ => ser.color,
                    };
                    let (y1, y0) = (ypos(v.max(base)), ypos(v.min(base)));
                    let x = x0 + s as f64 * bw;
                    round_rect(
                        cr,
                        x,
                        y1,
                        (bw - 1.0).max(1.0),
                        (y0 - y1).max(1.0),
                        3f64.min(bw / 3.0),
                    );
                    set_rgb(cr, col, 1.0);
                    let _ = cr.fill();
                    if show_values && n <= 8 {
                        text(
                            a,
                            cr,
                            &value_fmt(v),
                            x + bw / 2.0,
                            y1 - 2.0,
                            0.5,
                            1.0,
                            0.75,
                            Some(8.0),
                        );
                    }
                }
                if i % every == 0 {
                    text(
                        a,
                        cr,
                        lab,
                        left + i as f64 * slot + slot / 2.0,
                        top + ph + 6.0,
                        0.5,
                        0.0,
                        0.6,
                        Some(8.0),
                    );
                }
            }
        });
        BarChart { area, data }
    }

    pub fn set_data(
        &self,
        labels: Vec<String>,
        series: Vec<Series>,
        bar_colors: Option<Vec<&'static str>>,
        refs: Vec<(f64, &'static str)>,
        vrange: Option<(f64, f64)>,
    ) {
        *self.data.borrow_mut() = BarData {
            labels,
            series,
            bar_colors,
            refs,
            vrange,
        };
        self.area.queue_draw();
    }
}

// ------------------------------------------------------------- Linien
#[derive(Default)]
struct LineData {
    series: Vec<Series>,
    vrange: Option<(f64, f64)>,
}

/// Liniendiagramm für Verläufe (Werte chronologisch, neuester rechts)
pub struct LineChart {
    pub area: gtk::DrawingArea,
    data: Rc<RefCell<LineData>>,
}

impl LineChart {
    pub fn new(axis_fmt: Fmt, fill: bool) -> Self {
        let area = gtk::DrawingArea::new();
        area.set_content_height(170);
        area.set_hexpand(true);
        let data: Rc<RefCell<LineData>> = Rc::default();
        let d = data.clone();
        area.set_draw_func(move |a, cr, w, h| {
            let d = d.borrow();
            let vals: Vec<f64> = d
                .series
                .iter()
                .flat_map(|s| s.values.iter().flatten().cloned())
                .collect();
            if vals.is_empty() {
                text(
                    a,
                    cr,
                    "Keine Werte",
                    w as f64 / 2.0,
                    h as f64 / 2.0,
                    0.5,
                    0.5,
                    0.5,
                    None,
                );
                return;
            }
            let (left, right, top, bottom) = (64.0, 10.0, 10.0, 8.0);
            let pw = (w as f64 - left - right).max(10.0);
            let ph = (h as f64 - top - bottom).max(10.0);
            let mut all = vals.clone();
            if let Some((x, y)) = d.vrange {
                all.extend([x, y]);
            }
            let vmin = all.iter().cloned().fold(f64::INFINITY, f64::min);
            let vmax = all.iter().cloned().fold(f64::NEG_INFINITY, f64::max);
            let (lo, hi, step) = nice_scale(vmin, vmax, 4.0);
            let span = if hi - lo == 0.0 { 1.0 } else { hi - lo };
            let ypos = |v: f64| top + ph - (v - lo) / span * ph;
            grid_and_refs(a, cr, left, pw, lo, hi, step, &ypos, &axis_fmt, &[]);
            let n = d.series.iter().map(|s| s.values.len()).max().unwrap_or(0);
            let stepx = pw / (n.max(2) - 1) as f64;
            for s in &d.series {
                let pts: Vec<(f64, f64)> = s
                    .values
                    .iter()
                    .enumerate()
                    .filter_map(|(i, v)| v.map(|v| (left + i as f64 * stepx, ypos(v))))
                    .collect();
                if pts.len() < 2 {
                    continue;
                }
                if fill {
                    cr.move_to(pts[0].0, top + ph);
                    for (x, y) in &pts {
                        cr.line_to(*x, *y);
                    }
                    cr.line_to(pts[pts.len() - 1].0, top + ph);
                    cr.close_path();
                    set_rgb(cr, s.color, 0.18);
                    let _ = cr.fill();
                }
                cr.move_to(pts[0].0, pts[0].1);
                for (x, y) in &pts[1..] {
                    cr.line_to(*x, *y);
                }
                set_rgb(cr, s.color, 1.0);
                cr.set_line_width(2.0);
                let _ = cr.stroke();
            }
        });
        LineChart { area, data }
    }

    pub fn set_data(&self, series: Vec<Series>, vrange: Option<(f64, f64)>) {
        *self.data.borrow_mut() = LineData { series, vrange };
        self.area.queue_draw();
    }
}

/// Legende mit farbigen Punkten
pub fn legend(items: &[(&str, &'static str)]) -> gtk::Box {
    let b = hbox(14);
    for (name, col) in items {
        let dot = gtk::DrawingArea::new();
        dot.set_content_width(10);
        dot.set_content_height(10);
        dot.set_valign(gtk::Align::Center);
        let col = *col;
        dot.set_draw_func(move |_, cr, w, h| {
            cr.arc(
                w as f64 / 2.0,
                h as f64 / 2.0,
                w.min(h) as f64 / 2.0,
                0.0,
                2.0 * PI,
            );
            set_rgb(cr, col, 1.0);
            let _ = cr.fill();
        });
        let item = hbox(6);
        item.append(&dot);
        item.append(&label(name, &["caption"], 0.0));
        b.append(&item);
    }
    b
}

/// Werte ohne Lücken als Series
pub fn series(values: &[f64], color: &'static str) -> Series {
    Series {
        values: values.iter().map(|v| Some(*v)).collect(),
        color,
    }
}
