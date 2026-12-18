//! Formatierung, Bewertung von Pegelwerten und Thread-Helfer.

use crate::model::{FritzError, Result};
use gtk::{gio, glib};

pub fn debug() -> bool {
    std::env::var_os("RUSTYFRITZ_DEBUG").is_some()
}

/// `f` in einem Hintergrund-Thread ausführen, Ergebnis im GTK-Hauptthread an `done` geben.
pub fn run_async<T: Send + 'static>(
    f: impl FnOnce() -> Result<T> + Send + 'static,
    done: impl FnOnce(Result<T>) + 'static,
) {
    glib::spawn_future_local(async move {
        let res = gio::spawn_blocking(f).await.unwrap_or_else(|_| {
            Err(FritzError::General(
                "Interner Fehler: Hintergrundaufgabe abgebrochen.".into(),
            ))
        });
        if debug() {
            if let Err(e) = &res {
                eprintln!("RustyFritz: {e:?}");
            }
        }
        done(res);
    });
}

// ----------------------------------------------------------------- Zahlen
/// Zahl im deutschen Format: 1.234,5
pub fn de_num(x: f64, digits: usize) -> String {
    let s = format!("{:.*}", digits, x.abs());
    let (int, frac) = match s.split_once('.') {
        Some((i, f)) => (i.to_string(), Some(f.to_string())),
        None => (s.clone(), None),
    };
    let mut grouped = String::new();
    for (i, ch) in int.chars().enumerate() {
        if i > 0 && (int.len() - i) % 3 == 0 {
            grouped.push('.');
        }
        grouped.push(ch);
    }
    let neg = x < 0.0 && s.chars().any(|c| c.is_ascii_digit() && c != '0');
    let mut out = if neg { format!("-{grouped}") } else { grouped };
    if let Some(f) = frac {
        out.push(',');
        out.push_str(&f);
    }
    out
}

pub fn de_int(n: i64) -> String {
    de_num(n as f64, 0)
}

pub fn fmt_bytes(n: Option<f64>) -> String {
    let Some(mut n) = n else { return "–".into() };
    for unit in ["B", "KB", "MB", "GB", "TB"] {
        if n.abs() < 1000.0 || unit == "TB" {
            let digits = if unit == "B" {
                0
            } else if n < 100.0 {
                1
            } else {
                0
            };
            return format!("{} {unit}", de_num(n, digits));
        }
        n /= 1000.0;
    }
    "–".into()
}

pub fn fmt_bytes_u(n: u64) -> String {
    fmt_bytes(Some(n as f64))
}

/// Bit/s lesbar (Mbit/s, Gbit/s)
pub fn fmt_bits(bits_per_s: f64) -> String {
    let b = bits_per_s;
    if b == 0.0 || !b.is_finite() {
        return "–".into();
    }
    if b >= 1e9 {
        let digits = if b % 1e9 != 0.0 { 2 } else { 0 };
        format!("{} Gbit/s", de_num(b / 1e9, digits))
    } else if b >= 1e6 {
        format!("{} Mbit/s", de_num(b / 1e6, if b < 1e8 { 1 } else { 0 }))
    } else if b >= 1e3 {
        format!("{} kbit/s", de_num(b / 1e3, 0))
    } else {
        format!("{} bit/s", de_num(b, 0))
    }
}

pub fn fmt_rate(bytes_per_s: f64) -> String {
    if bytes_per_s == 0.0 {
        "0 Mbit/s".into()
    } else {
        fmt_bits(bytes_per_s * 8.0)
    }
}

pub fn fmt_mbit(mbit: Option<i64>) -> String {
    match mbit {
        None => "–".into(),
        Some(m) => fmt_bits(m as f64 * 1e6),
    }
}

pub fn fmt_duration(seconds: i64) -> String {
    if seconds <= 0 {
        return "–".into();
    }
    let d = seconds / 86400;
    let h = seconds % 86400 / 3600;
    let m = seconds % 3600 / 60;
    let mut parts = Vec::new();
    if d > 0 {
        parts.push(format!("{d} Tag{}", if d != 1 { "e" } else { "" }));
    }
    if h > 0 {
        parts.push(format!("{h} Std."));
    }
    if m > 0 || parts.is_empty() {
        parts.push(format!("{m} Min."));
    }
    parts.join(", ")
}

/// Onlinezeit des Onlinezählers (Minuten oder schon „hh:mm“)
pub fn fmt_online(value: Option<&str>) -> String {
    let Some(v) = value.filter(|v| !v.is_empty()) else {
        return "–".into();
    };
    if v.contains(':') {
        return format!("{v} h");
    }
    match v.trim().parse::<f64>() {
        Ok(f) => {
            let minutes = f.trunc() as i64;
            format!("{:02}:{:02} h", minutes / 60, minutes % 60)
        }
        Err(_) => v.to_string(),
    }
}

// ------------------------------------------------------- Pegelbewertung
/// Richtwerte, wie sie Kabelnetzbetreiber (z. B. Vodafone) für FRITZ!Box-Kabel nennen.
/// Sie dienen nur zur Orientierung, nicht als Messgerät-Ersatz.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
pub enum Quality {
    Good,
    Warn,
    Bad,
}

impl Quality {
    pub fn css(self) -> &'static str {
        match self {
            Quality::Good => "success",
            Quality::Warn => "warning",
            Quality::Bad => "error",
        }
    }
    pub fn text(self) -> &'static str {
        match self {
            Quality::Good => "Gut",
            Quality::Warn => "Grenzwertig",
            Quality::Bad => "Außerhalb der Richtwerte",
        }
    }
    /// Farbschlüssel der Palette
    pub fn color(q: Option<Quality>) -> &'static str {
        match q {
            Some(Quality::Good) => "green",
            Some(Quality::Warn) => "warn",
            Some(Quality::Bad) => "red",
            None => "neutral",
        }
    }
}

pub fn css_of(q: Option<Quality>) -> Option<&'static str> {
    q.map(Quality::css)
}

pub fn quality_text(q: Option<Quality>) -> &'static str {
    q.map(Quality::text).unwrap_or("–")
}

pub fn q_ds_power(p: f64) -> Quality {
    if (-7.0..=15.0).contains(&p) {
        Quality::Good
    } else if (-10.0..=18.0).contains(&p) {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

pub fn q_us_power(p: f64) -> Quality {
    if (35.0..=51.0).contains(&p) {
        Quality::Good
    } else if (32.0..=54.0).contains(&p) {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

pub fn q_mse(v: f64) -> Quality {
    let v = -v.abs();
    if v <= -33.0 {
        Quality::Good
    } else if v <= -30.0 {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

pub fn q_mer(v: f64) -> Quality {
    if v >= 35.0 {
        Quality::Good
    } else if v >= 30.0 {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

pub fn q_errors(n: i64) -> Quality {
    if n == 0 {
        Quality::Good
    } else if n < 10000 {
        Quality::Warn
    } else {
        Quality::Bad
    }
}

pub fn worst(qs: impl IntoIterator<Item = Option<Quality>>) -> Option<Quality> {
    qs.into_iter().flatten().max()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn zahlen() {
        assert_eq!(de_num(1234567.891, 1), "1.234.567,9");
        assert_eq!(de_num(-7.25, 1), "-7,2");
        assert_eq!(de_num(-0.04, 1), "0,0");
        assert_eq!(fmt_bytes(Some(31.2e9)), "31,2 GB");
        assert_eq!(fmt_bytes(Some(1487.0e9)), "1,5 TB");
        assert_eq!(fmt_bytes(Some(512.0)), "512 B");
        assert_eq!(fmt_bits(1e9), "1 Gbit/s");
        assert_eq!(fmt_bits(50e6), "50,0 Mbit/s");
        assert_eq!(fmt_bits(250e6), "250 Mbit/s");
        assert_eq!(
            fmt_duration(3 * 86400 + 4 * 3600 + 17 * 60),
            "3 Tage, 4 Std., 17 Min."
        );
        assert_eq!(fmt_online(Some("870")), "14:30 h");
        assert_eq!(fmt_online(Some("12:05")), "12:05 h");
        assert_eq!(
            worst([Some(Quality::Good), None, Some(Quality::Warn)]),
            Some(Quality::Warn)
        );
    }
}
