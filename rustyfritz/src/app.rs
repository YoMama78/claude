//! Anwendungsstart: Designs, Aktionen, Über-Dialog, Icons.

use crate::config;
use crate::theme;
use crate::window::MainWindow;
use adw::prelude::*;
use gtk::{gdk, gio, glib};
use std::cell::RefCell;
use std::path::PathBuf;
use std::rc::Rc;

pub const APP_ID: &str = "io.github.rustyfritz.RustyFritz";
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

const ABOUT_DETAILS: &str = "RustyFritz liest alles Wichtige aus der FRITZ!Box und zeigt es übersichtlich in Reitern – \
optimiert für Kabelanschlüsse mit DOCSIS. Es ist die in Rust neu geschriebene Fassung von FritzInfo: gleiche \
Oberfläche und gleiche Funktionen, aber ein einziges, schnell startendes Programm ohne Python.\n\n\
Internet: Verbindungsstatus, Geschwindigkeit, IPv4 und IPv6, DNS-Server samt Betreiber und DNS over TLS und \
Live-Durchsatz. DOCSIS: alle Down- und Upstream-Kanäle mit Pegeln, MSE/MER und farbiger Bewertung nach \
Richtwerten. Dazu alle LAN- und WLAN-Geräte, das Ereignisprotokoll mit Filter und Suche, der Onlinezähler sowie \
CPU-Temperatur, Arbeitsspeicher und Speicherbelegung. Im Reiter Tools stehen ping, traceroute, dig, nslookup, \
Rückwärtssuche und whois mit Live-Ausgabe bereit.\n\n\
Die Daten kommen über TR-064 und die Weboberfläche der Box. Das Passwort liegt im GNOME-Schlüsselbund. \
Vorhandene Zugangsdaten von FritzInfo werden beim ersten Start übernommen.\n\n\
FRITZ!Box ist eine Marke der FRITZ! GmbH; RustyFritz ist ein unabhängiges Projekt.\n\n\
Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic.";

const ICONS: &[(&str, &[u8])] = &[
    (
        "actions/fritz-docsis-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-docsis-symbolic.svg"),
    ),
    (
        "actions/fritz-events-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-events-symbolic.svg"),
    ),
    (
        "actions/fritz-internet-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-internet-symbolic.svg"),
    ),
    (
        "actions/fritz-lan-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-lan-symbolic.svg"),
    ),
    (
        "actions/fritz-system-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-system-symbolic.svg"),
    ),
    (
        "actions/fritz-tools-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-tools-symbolic.svg"),
    ),
    (
        "actions/fritz-usage-symbolic.svg",
        include_bytes!("../data/icons/hicolor/scalable/actions/fritz-usage-symbolic.svg"),
    ),
    (
        "apps/io.github.rustyfritz.RustyFritz.svg",
        include_bytes!("../data/icons/hicolor/scalable/apps/io.github.rustyfritz.RustyFritz.svg"),
    ),
];

/// Die Icons stecken im Programm und werden beim Start in den Cache-Ordner gelegt –
/// so funktioniert RustyFritz auch direkt aus dem Build-Ordner.
fn install_icons() -> Option<PathBuf> {
    let base = glib::user_cache_dir()
        .join("rustyfritz")
        .join(VERSION)
        .join("icons");
    for (rel, data) in ICONS {
        let path = base.join("hicolor/scalable").join(rel);
        if std::fs::read(&path).ok().as_deref() != Some(*data) {
            std::fs::create_dir_all(path.parent()?).ok()?;
            std::fs::write(&path, data).ok()?;
        }
    }
    Some(base)
}

#[derive(Default, Clone)]
pub struct Options {
    pub demo: bool,
    /// Screenshots aller Reiter: Ordner, Breite, Design, Reiter
    pub screenshots: Option<(PathBuf, i32, String, Vec<String>)>,
}

pub fn run(opts: Options, args: Vec<String>) -> glib::ExitCode {
    let flags = if opts.screenshots.is_some() {
        gio::ApplicationFlags::NON_UNIQUE
    } else {
        gio::ApplicationFlags::empty()
    };
    let app = adw::Application::builder()
        .application_id(APP_ID)
        .flags(flags)
        .build();
    let window: Rc<RefCell<Option<Rc<MainWindow>>>> = Rc::default();

    {
        let window = window.clone();
        app.connect_startup(move |app| {
            let css = gtk::CssProvider::new();
            let display = gdk::Display::default().expect("Keine Anzeige gefunden");
            let theme_icons = gtk::IconTheme::for_display(&display);
            if let Some(dir) = install_icons() {
                theme_icons.add_search_path(dir);
            }
            // Design: Gruvbox (Standard), Dunkel oder Hell. Über USER-Priorität + 1, damit ein
            // eigenes ~/.config/gtk-4.0/gtk.css nicht dazwischenfunkt.
            let name = theme::set_theme(&config::load().theme);
            apply_scheme();
            css.load_from_string(&theme::css());
            gtk::style_context_add_provider_for_display(
                &display,
                &css,
                gtk::STYLE_PROVIDER_PRIORITY_USER + 1,
            );
            // Zum Testen mit einem fremden Theme: RUSTYFRITZ_TEST_CSS=/pfad/gtk.css
            if let Some(path) = std::env::var_os("RUSTYFRITZ_TEST_CSS") {
                let test = gtk::CssProvider::new();
                test.load_from_path(path);
                gtk::style_context_add_provider_for_display(
                    &display,
                    &test,
                    gtk::STYLE_PROVIDER_PRIORITY_USER,
                );
            }

            let act = gio::SimpleAction::new_stateful(
                "theme",
                Some(glib::VariantTy::STRING),
                &name.to_variant(),
            );
            let (css2, window2) = (css.clone(), window.clone());
            act.connect_change_state(move |a, v| {
                let Some(v) = v.and_then(|v| v.get::<String>()) else {
                    return;
                };
                let name = theme::set_theme(&v);
                a.set_state(&name.to_variant());
                config::save_setting(|c| c.theme = name.to_string());
                apply_scheme();
                css2.load_from_string(&theme::css());
                if let Some(w) = window2.borrow().as_ref() {
                    w.redraw();
                }
            });
            app.add_action(&act);

            let about = gio::SimpleAction::new("about", None);
            let a2 = app.clone();
            about.connect_activate(move |_, _| show_about(&a2));
            app.add_action(&about);
            let quit = gio::SimpleAction::new("quit", None);
            let a2 = app.clone();
            quit.connect_activate(move |_, _| a2.quit());
            app.add_action(&quit);
            app.set_accels_for_action("app.quit", &["<Ctrl>q"]);
            app.set_accels_for_action("win.refresh", &["F5", "<Ctrl>r"]);
            app.set_accels_for_action("window.close", &["<Ctrl>w"]);
        });
    }

    {
        let window = window.clone();
        let opts = opts.clone();
        app.connect_activate(move |app| {
            if let Some(w) = window.borrow().as_ref() {
                w.window.present();
                return;
            }
            // Screenshots normalerweise mit Beispieldaten; RUSTYFRITZ_SCREENSHOT_LIVE=1 nimmt die echte Box
            let demo = opts.demo
                || (opts.screenshots.is_some()
                    && std::env::var_os("RUSTYFRITZ_SCREENSHOT_LIVE").is_none());
            let w = MainWindow::new(app, demo);
            w.window.present();
            if let Some(s) = &opts.screenshots {
                crate::screenshots::run(app, &w, s.clone());
            }
            *window.borrow_mut() = Some(w);
        });
    }
    app.run_with_args(&args)
}

fn apply_scheme() {
    adw::StyleManager::default().set_color_scheme(if theme::is_dark() {
        adw::ColorScheme::ForceDark
    } else {
        adw::ColorScheme::ForceLight
    });
}

fn show_about(app: &adw::Application) {
    let about = adw::AboutDialog::builder()
        .application_name("RustyFritz")
        .application_icon(APP_ID)
        .version(VERSION)
        .developer_name("Andreas Rohr")
        .license_type(gtk::License::Gpl30)
        // wird als Markup gelesen („&“!)
        .comments(glib::markup_escape_text(ABOUT_DETAILS).as_str())
        .build();
    about.add_link(
        "Quellcode auf GitHub",
        "https://github.com/YoMama78/claude/tree/main/rustyfritz",
    );
    about.add_credit_section(
        Some("Umgesetzt mit Claude AI"),
        &["Claude, KI-Assistent von Anthropic https://claude.ai"],
    );
    about.present(app.active_window().as_ref());
}
