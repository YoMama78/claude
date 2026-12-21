//! RustyFritz – FRITZ!Box-Informationen für den Linux-Desktop (Rust-Fassung von FritzInfo).

mod app;
mod backend;
mod charts;
mod config;
mod demo;
mod dialogs;
mod dnsproviders;
mod external;
mod fritzbox;
mod http;
mod model;
mod net;
mod nettools;
mod pages;
mod parse;
mod screenshots;
mod theme;
mod util;
mod widgets;
mod window;

use backend::Backend;
use serde_json::{json, Value};
use std::path::PathBuf;

const HELP: &str = "RustyFritz – FRITZ!Box-Monitor

Aufruf:
  rustyfritz                 App starten
  rustyfritz --demo          ohne FRITZ!Box mit Beispieldaten ausprobieren
  rustyfritz --check         alle Daten im Terminal abrufen (Diagnose; nutzt die gespeicherte
                             Verbindung, Passwort aus dem Schlüsselbund oder RUSTYFRITZ_PASSWORD)
  rustyfritz --version       Version anzeigen

Umgebung:
  RUSTYFRITZ_DEBUG=1         Fehler zusätzlich im Terminal ausgeben";

/// Alle Bereiche nacheinander abrufen und als JSON ausgeben.
fn check(demo: bool) -> i32 {
    let b: Box<dyn Backend> = if demo {
        Box::new(demo::DemoBox::new())
    } else {
        let cfg = config::load();
        let pw = std::env::var("RUSTYFRITZ_PASSWORD")
            .ok()
            .or_else(|| config::get_password(&cfg.host, &cfg.user));
        let Some(pw) = pw else {
            eprintln!("Kein Passwort: in der App einrichten oder RUSTYFRITZ_PASSWORD setzen.");
            return 2;
        };
        Box::new(fritzbox::FritzBox::new(&cfg.host, &cfg.user, &pw))
    };
    fn part<T: serde::Serialize>(r: model::Result<T>) -> Value {
        match r {
            Ok(v) => serde_json::to_value(v).unwrap_or(Value::Null),
            Err(e) => json!({"fehler": e.to_string()}),
        }
    }
    let model = match b.connect() {
        Ok(m) => m,
        Err(e) => {
            eprintln!("Verbindung fehlgeschlagen: {e}");
            return 1;
        }
    };
    let out = json!({
        "modell": model,
        "verbindung": part(b.get_connection()),
        "durchsatz": part(b.get_rates()),
        "docsis": part(b.get_docsis()),
        "geraete": part(b.get_hosts()),
        "ereignisse": part(b.get_events().map(|e| e.into_iter().take(20).collect::<Vec<_>>())),
        "verbrauch": part(b.get_usage()),
        "system": part(b.get_system()),
        "rohdaten": b.raw(),
    });
    println!("{}", serde_json::to_string_pretty(&out).unwrap_or_default());
    0
}

fn main() -> gtk::glib::ExitCode {
    // TLS für ipify.org (rustls mit ring, keine C-Abhängigkeiten außer GTK)
    // ring statt aws-lc: baut ohne CMake; post-quantum ist für die ipify-Abfrage unerheblich
    #[allow(deprecated)]
    let _ = rustls::crypto::ring::default_provider().install_default();

    let mut args: Vec<String> = std::env::args().collect();
    let has = |a: &str, args: &[String]| args.iter().any(|x| x == a);
    if has("--help", &args) || has("-h", &args) {
        println!("{HELP}");
        return gtk::glib::ExitCode::SUCCESS;
    }
    if has("--version", &args) {
        println!("RustyFritz {}", app::VERSION);
        return gtk::glib::ExitCode::SUCCESS;
    }
    let demo = has("--demo", &args);
    if has("--check", &args) {
        return gtk::glib::ExitCode::from(check(demo) as u8);
    }
    let mut opts = app::Options {
        demo,
        screenshots: None,
    };
    if let Some(i) = args.iter().position(|a| a == "--screenshots") {
        let rest: Vec<String> = args.drain(i..).skip(1).collect();
        let dir = PathBuf::from(
            rest.first()
                .cloned()
                .unwrap_or_else(|| "screenshots".into()),
        );
        let width = rest.get(1).and_then(|w| w.parse().ok()).unwrap_or(1060);
        let design = rest.get(2).cloned().unwrap_or_else(|| "gruvbox".into());
        let tabs = rest
            .get(3)
            .map(|t| t.split(',').map(String::from).collect())
            .unwrap_or_default();
        opts.screenshots = Some((dir, width, design, tabs));
    }
    args.retain(|a| a != "--demo");
    app::run(opts, args)
}
