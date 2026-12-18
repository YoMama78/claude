//! Dialoge: Verbindung einrichten, Rohdaten anzeigen.

use crate::backend::Backend;
use crate::config::{self, Config};
use crate::fritzbox::FritzBox;
use crate::model::FritzError;
use crate::util::run_async;
use crate::widgets::*;
use adw::prelude::*;
use std::rc::Rc;
use std::sync::Arc;

pub type OnConnected = Rc<dyn Fn(Arc<dyn Backend>, String, Config)>;

/// Zugangsdaten eingeben und Verbindung testen.
pub fn setup_dialog(
    cfg: &Config,
    on_connected: OnConnected,
    error: Option<&FritzError>,
) -> adw::Dialog {
    let dialog = adw::Dialog::new();
    dialog.set_title("Mit FRITZ!Box verbinden");
    dialog.set_content_width(480);
    let tv = adw::ToolbarView::new();
    tv.add_top_bar(&adw::HeaderBar::new());

    let page = adw::PreferencesPage::new();
    let intro = group(None, Some(
        "RustyFritz nutzt die TR-064-Schnittstelle und die Weboberfläche deiner FRITZ!Box. Der Benutzer braucht \
         die Berechtigung „FRITZ!Box Einstellungen“; unter Heimnetz › Netzwerk › Netzwerkeinstellungen muss \
         „Zugriff für Anwendungen zulassen“ aktiv sein."));
    page.add(&intro);

    let g = group(Some("Zugang"), None);
    let host = adw::EntryRow::new();
    host.set_title("Adresse");
    host.set_text(if cfg.host.is_empty() {
        "fritz.box"
    } else {
        &cfg.host
    });
    let user = adw::EntryRow::new();
    user.set_title("Benutzername (leer = zuletzt angemeldeter)");
    user.set_text(&cfg.user);
    let password = adw::PasswordEntryRow::new();
    password.set_title("Passwort");
    if let Some(pw) = config::get_password(&cfg.host, &cfg.user) {
        password.set_text(&pw);
    }
    g.add(&host);
    g.add(&user);
    g.add(&password);
    let remember = adw::SwitchRow::new();
    remember.set_title("Passwort im Schlüsselbund speichern");
    remember.set_active(cfg.save_password);
    g.add(&remember);
    page.add(&g);

    let g2 = group(Some("Aktualisierung"), None);
    let adj = gtk::Adjustment::new(cfg.interval as f64, 0.0, 3600.0, 10.0, 60.0, 0.0);
    let interval = adw::SpinRow::new(Some(&adj), 10.0, 0);
    interval.set_title("Alle Daten neu laden alle … Sekunden");
    interval.set_subtitle("0 = nur manuell (F5). Der Live-Durchsatz läuft immer.");
    g2.add(&interval);
    page.add(&g2);

    let g3 = group(None, None);
    let status = wrap_label("", &["error"]);
    status.set_visible(false);
    g3.add(&status);
    let btn_box = hbox(12);
    btn_box.set_halign(gtk::Align::Center);
    btn_box.set_margin_top(6);
    #[allow(deprecated)]
    let spinner = gtk::Spinner::new();
    spinner.set_visible(false);
    btn_box.append(&spinner);
    let button = pill_button("Verbinden", true);
    btn_box.append(&button);
    g3.add(&btn_box);
    page.add(&g3);

    tv.set_content(Some(&page));
    dialog.set_child(Some(&tv));
    if let Some(e) = error {
        status.set_label(&e.to_string());
        status.set_visible(true);
    }

    let old = cfg.clone();
    let connect = {
        let (dialog, host, user, password, remember, interval, status, spinner, button) = (
            dialog.clone(),
            host.clone(),
            user.clone(),
            password.clone(),
            remember.clone(),
            interval.clone(),
            status.clone(),
            spinner.clone(),
            button.clone(),
        );
        Rc::new(move || {
            let h = host.text().trim().to_string();
            let h = if h.is_empty() {
                "fritz.box".to_string()
            } else {
                h
            };
            let u = user.text().trim().to_string();
            let pw = password.text().to_string();
            if pw.is_empty() {
                status.set_label("Bitte das Passwort eingeben.");
                status.set_visible(true);
                return;
            }
            status.set_visible(false);
            button.set_sensitive(false);
            spinner.set_visible(true);
            #[allow(deprecated)]
            spinner.start();
            let bx = Arc::new(FritzBox::new(&h, &u, &pw));
            let b2 = bx.clone();
            let (dialog, remember, interval, status, spinner, button, on_connected, old) = (
                dialog.clone(),
                remember.clone(),
                interval.clone(),
                status.clone(),
                spinner.clone(),
                button.clone(),
                on_connected.clone(),
                old.clone(),
            );
            run_async(
                move || b2.connect(),
                move |res| {
                    #[allow(deprecated)]
                    spinner.stop();
                    spinner.set_visible(false);
                    button.set_sensitive(true);
                    match res {
                        Ok(model) => {
                            let mut cfg = config::load();
                            cfg.host = h.clone();
                            cfg.user = u.clone();
                            cfg.interval = interval.value() as i64;
                            cfg.save_password = remember.is_active();
                            cfg.external_ip = old.external_ip;
                            config::save(&cfg);
                            if remember.is_active() {
                                if (old.host.as_str(), old.user.as_str())
                                    != (h.as_str(), u.as_str())
                                {
                                    config::clear_password(&old.host, &old.user);
                                }
                                config::store_password(&h, &u, &pw);
                            } else {
                                config::clear_password(&h, &u);
                            }
                            dialog.close();
                            on_connected(bx, model, cfg);
                        }
                        Err(e) => {
                            status.set_label(&e.to_string());
                            status.set_visible(true);
                        }
                    }
                },
            );
        })
    };
    let c = connect.clone();
    password.connect_entry_activated(move |_| c());
    button.connect_clicked(move |_| connect());
    dialog
}

/// Zeigt die zuletzt empfangenen Rohdaten – hilfreich bei abweichendem FRITZ!OS.
pub fn raw_dialog(raw: &serde_json::Value) -> adw::Dialog {
    let dialog = adw::Dialog::new();
    dialog.set_title("Rohdaten (Diagnose)");
    dialog.set_content_width(820);
    dialog.set_content_height(640);
    let empty = raw.as_object().map(|m| m.is_empty()).unwrap_or(true);
    let text = if empty {
        "Noch keine Daten empfangen.".to_string()
    } else {
        serde_json::to_string_pretty(raw).unwrap_or_default()
    };
    let tv = adw::ToolbarView::new();
    let header = adw::HeaderBar::new();
    let copy = gtk::Button::from_icon_name("edit-copy-symbolic");
    copy.set_tooltip_text(Some("In die Zwischenablage kopieren"));
    let t = text.clone();
    copy.connect_clicked(move |b| {
        b.clipboard().set_text(&t);
        b.set_icon_name("object-select-symbolic");
    });
    header.pack_start(&copy);
    tv.add_top_bar(&header);
    let view = gtk::TextView::new();
    view.set_editable(false);
    view.set_monospace(true);
    view.set_wrap_mode(gtk::WrapMode::WordChar);
    for f in [
        gtk::TextView::set_left_margin,
        gtk::TextView::set_right_margin,
        gtk::TextView::set_top_margin,
        gtk::TextView::set_bottom_margin,
    ] {
        f(&view, 12);
    }
    view.buffer().set_text(&text);
    let sw = gtk::ScrolledWindow::new();
    sw.set_child(Some(&view));
    sw.set_vexpand(true);
    tv.set_content(Some(&sw));
    dialog.set_child(Some(&tv));
    dialog
}
