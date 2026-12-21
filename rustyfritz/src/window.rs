//! Hauptfenster mit Reitern.

use crate::backend::Backend;
use crate::config::{self, Config};
use crate::demo::DemoBox;
use crate::dialogs;
use crate::fritzbox::FritzBox;
use crate::model::{FritzError, Result};
use crate::pages::{
    connection::ConnectionPage, devices::DevicesPage, docsis::DocsisPage, events::EventsPage,
    system::SystemPage, tools::ToolsPage, usage::UsagePage,
};
use crate::theme;
use crate::util::{run_async, Quality};
use crate::widgets::{escape, pill_button, vbox};
use adw::prelude::*;
use gtk::{gio, glib};
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::Rc;
use std::sync::Arc;

const RATE_INTERVAL: u32 = 2; // Sekunden
pub const APP_NAME: &str = "RustyFritz";

pub struct MainWindow {
    pub window: adw::ApplicationWindow,
    cfg: RefCell<Config>,
    backend: RefCell<Option<Arc<dyn Backend>>>,
    generation: Cell<u64>,
    rates_busy: Cell<bool>,
    ext_busy: Cell<bool>,
    pending: Cell<usize>,
    refresh_timer: RefCell<Option<glib::SourceId>>,
    pub view: adw::ViewStack,
    stack_pages: HashMap<&'static str, adw::ViewStackPage>,
    pub p_conn: Rc<ConnectionPage>,
    pub p_docsis: Rc<DocsisPage>,
    pub p_lan: Rc<DevicesPage>,
    pub p_wlan: Rc<DevicesPage>,
    pub p_events: Rc<EventsPage>,
    pub p_usage: Rc<UsagePage>,
    pub p_system: Rc<SystemPage>,
    pub p_tools: Rc<ToolsPage>,
    switcher_row: gtk::Box,
    title: adw::WindowTitle,
    switcher_bar: adw::ViewSwitcherBar,
    refresh_btn: gtk::Button,
    busy: gtk::Spinner,
    main_stack: gtk::Stack,
    toasts: adw::ToastOverlay,
}

impl MainWindow {
    #[allow(deprecated)]
    pub fn new(app: &adw::Application, demo: bool) -> Rc<Self> {
        let window = adw::ApplicationWindow::builder()
            .application(app)
            .title(APP_NAME)
            .default_width(1060)
            .default_height(800)
            .build();
        window.set_size_request(640, 400);
        let cfg = config::load();

        // ---------- Reiter
        let view = adw::ViewStack::new();
        view.set_vexpand(true);
        let (p_conn, p_docsis, p_lan, p_wlan, p_events, p_usage, p_system) = (
            ConnectionPage::new(),
            DocsisPage::new(),
            DevicesPage::new("lan"),
            DevicesPage::new("wlan"),
            EventsPage::new(),
            UsagePage::new(),
            SystemPage::new(),
        );
        let p_tools = ToolsPage::new();
        let mut stack_pages = HashMap::new();
        for (name, title, icon, root) in [
            (
                "internet",
                "Internet",
                "fritz-internet-symbolic",
                &p_conn.page.root,
            ),
            (
                "docsis",
                "DOCSIS",
                "fritz-docsis-symbolic",
                &p_docsis.page.root,
            ),
            ("lan", "LAN", "fritz-lan-symbolic", &p_lan.page.root),
            (
                "wlan",
                "WLAN",
                "network-wireless-symbolic",
                &p_wlan.page.root,
            ),
            (
                "events",
                "Ereignisse",
                "fritz-events-symbolic",
                &p_events.page.root,
            ),
            (
                "usage",
                "Verbrauch",
                "fritz-usage-symbolic",
                &p_usage.page.root,
            ),
            (
                "system",
                "System",
                "fritz-system-symbolic",
                &p_system.page.root,
            ),
            ("tools", "Tools", "fritz-tools-symbolic", &p_tools.root),
        ] {
            stack_pages.insert(
                name,
                view.add_titled_with_icon(root, Some(name), title, icon),
            );
        }

        // ---------- Kopfleiste
        let header = adw::HeaderBar::new();
        let title = adw::WindowTitle::new(APP_NAME, "");
        header.set_title_widget(Some(&title));
        // Acht Reiter passen nicht mehr ungekürzt neben Titel und Knöpfe – eigene Zeile darunter
        let switcher = adw::ViewSwitcher::new();
        switcher.set_stack(Some(&view));
        switcher.set_policy(adw::ViewSwitcherPolicy::Wide);
        switcher.set_hexpand(true);
        let switcher_row = gtk::Box::new(gtk::Orientation::Horizontal, 0);
        for m in ["s", "e", "b"] {
            match m {
                "s" => switcher_row.set_margin_start(6),
                "e" => switcher_row.set_margin_end(6),
                _ => switcher_row.set_margin_bottom(6),
            }
        }
        switcher_row.append(&switcher);
        switcher_row.set_visible(false);
        let refresh_btn = gtk::Button::from_icon_name("view-refresh-symbolic");
        refresh_btn.set_tooltip_text(Some("Aktualisieren (F5)"));
        refresh_btn.set_action_name(Some("win.refresh"));
        header.pack_start(&refresh_btn);
        let busy = gtk::Spinner::new();
        busy.set_visible(false);
        header.pack_start(&busy);

        let menu = gio::Menu::new();
        let sec1 = gio::Menu::new();
        sec1.append(Some("Verbindung einrichten …"), Some("win.setup"));
        sec1.append(Some("Demo-Modus"), Some("win.demo"));
        menu.append_section(None, &sec1);
        let design = gio::Menu::new();
        for (key, title) in theme::THEMES {
            design.append(Some(title), Some(&format!("app.theme::{key}")));
        }
        let look = gio::Menu::new();
        look.append_submenu(Some("Design"), &design);
        look.append(
            Some("Adressen aus Sicht des Internets"),
            Some("win.external"),
        );
        menu.append_section(None, &look);
        let sec2 = gio::Menu::new();
        sec2.append(Some("Rohdaten anzeigen (Diagnose)"), Some("win.raw"));
        menu.append_section(None, &sec2);
        let sec3 = gio::Menu::new();
        sec3.append(Some("Über RustyFritz"), Some("app.about"));
        menu.append_section(None, &sec3);
        let menu_btn = gtk::MenuButton::new();
        menu_btn.set_icon_name("open-menu-symbolic");
        menu_btn.set_menu_model(Some(&menu));
        menu_btn.set_primary(true);
        menu_btn.set_tooltip_text(Some("Hauptmenü"));
        header.pack_end(&menu_btn);

        let switcher_bar = adw::ViewSwitcherBar::new();
        switcher_bar.set_stack(Some(&view));

        // ---------- Begrüßung (noch nicht verbunden)
        let welcome = adw::StatusPage::new();
        welcome.set_icon_name(Some(crate::app::APP_ID));
        welcome.set_title(APP_NAME);
        welcome.set_description(Some("Verbindungsdaten, DOCSIS-Werte, Heimnetzgeräte, Ereignisse und Onlinezähler deiner FRITZ!Box auf einen Blick."));
        let btns = vbox(12);
        btns.set_halign(gtk::Align::Center);
        let b1 = pill_button("Mit FRITZ!Box verbinden", true);
        b1.set_action_name(Some("win.setup"));
        let b2 = pill_button("Demo ansehen", false);
        b2.set_action_name(Some("win.demo"));
        btns.append(&b1);
        btns.append(&b2);
        welcome.set_child(Some(&btns));

        let main_stack = gtk::Stack::new();
        main_stack.set_transition_type(gtk::StackTransitionType::Crossfade);
        main_stack.add_named(&welcome, Some("welcome"));
        main_stack.add_named(&view, Some("main"));
        let toasts = adw::ToastOverlay::new();
        toasts.set_child(Some(&main_stack));

        let tv = adw::ToolbarView::new();
        tv.add_top_bar(&header);
        tv.add_top_bar(&switcher_row);
        tv.set_content(Some(&toasts));
        tv.add_bottom_bar(&switcher_bar);
        window.set_content(Some(&tv));

        // Bei schmalem Fenster wandern die Reiter in eine Leiste am unteren Rand
        let bp = adw::Breakpoint::new(adw::BreakpointCondition::parse("max-width: 900sp").unwrap());
        bp.add_setter(&switcher_bar, "reveal", Some(&true.to_value()));
        bp.add_setter(&switcher, "visible", Some(&false.to_value()));
        window.add_breakpoint(bp);

        let me = Rc::new(MainWindow {
            window,
            cfg: RefCell::new(cfg),
            backend: RefCell::new(None),
            generation: Cell::new(0),
            rates_busy: Cell::new(false),
            ext_busy: Cell::new(false),
            pending: Cell::new(0),
            refresh_timer: RefCell::new(None),
            view,
            stack_pages,
            p_conn,
            p_docsis,
            p_lan,
            p_wlan,
            p_events,
            p_usage,
            p_system,
            p_tools,
            switcher_row,
            title,
            switcher_bar,
            refresh_btn,
            busy,
            main_stack,
            toasts,
        });
        me.connect_pages();
        me.add_actions();
        me.set_connected_ui(false);

        let w = Rc::downgrade(&me);
        glib::timeout_add_seconds_local(RATE_INTERVAL, move || match w.upgrade() {
            Some(m) => {
                m.tick_rates();
                glib::ControlFlow::Continue
            }
            None => glib::ControlFlow::Break,
        });

        let w = Rc::downgrade(&me);
        glib::idle_add_local_once(move || {
            if let Some(m) = w.upgrade() {
                if demo {
                    m.start_demo()
                } else {
                    m.auto_connect()
                }
            }
        });
        me
    }

    fn connect_pages(self: &Rc<Self>) {
        let retry: Rc<dyn Fn()> = {
            let w = Rc::downgrade(self);
            Rc::new(move || {
                if let Some(m) = w.upgrade() {
                    m.refresh()
                }
            })
        };
        for p in [
            &self.p_conn.page,
            &self.p_docsis.page,
            &self.p_lan.page,
            &self.p_wlan.page,
            &self.p_events.page,
            &self.p_usage.page,
            &self.p_system.page,
        ] {
            *p.on_retry.borrow_mut() = Some(retry.clone());
        }
        let w = Rc::downgrade(self);
        *self.p_docsis.on_quality.borrow_mut() = Some(Rc::new(move |q| {
            if let Some(m) = w.upgrade() {
                if let Some(p) = m.stack_pages.get("docsis") {
                    p.set_needs_attention(q == Some(Quality::Bad));
                }
            }
        }));
        let w = Rc::downgrade(self);
        *self.p_conn.on_external_toggle.borrow_mut() = Some(Rc::new(move |on| {
            if let Some(m) = w.upgrade() {
                m.set_external_enabled(on);
            }
        }));
        let w = Rc::downgrade(self);
        *self.p_conn.on_external_refresh.borrow_mut() = Some(Rc::new(move || {
            if let Some(m) = w.upgrade() {
                m.refresh_external();
            }
        }));
        *self.p_conn.external_enabled.borrow_mut() = self.cfg.borrow().external_ip;
        let w = Rc::downgrade(self);
        *self.p_tools.presets.borrow_mut() = Some(Rc::new(move || {
            w.upgrade().map(|m| m.tool_presets()).unwrap_or_default()
        }));
        let t = self.p_tools.clone();
        self.window.connect_close_request(move |_| {
            t.shutdown();
            glib::Propagation::Proceed
        });
    }

    /// Vorschläge für das Ziel im Reiter Tools
    fn tool_presets(&self) -> Vec<(String, String)> {
        let mut out: Vec<(String, String)> = Vec::new();
        if self.backend.borrow().is_some() {
            let host = if self.p_tools.demo.get() {
                "fritz.box".to_string()
            } else {
                self.cfg.borrow().host.clone()
            };
            out.push(("FRITZ!Box".into(), host));
        }
        if let Some(conn) = self.p_conn.connection() {
            let mut servers = conn.dns.servers.clone();
            servers.sort_by_key(|s| !s.best);
            for s in servers.iter().take(2) {
                let name = s.operator.clone().unwrap_or_else(|| "DNS-Server".into());
                out.push((format!("DNS-Server ({name})"), s.addr.clone()));
            }
            if !conn.ipv4.is_empty() {
                out.push(("Öffentliche IPv4 der Box".into(), conn.ipv4.clone()));
            }
        }
        for (t, a) in [
            ("Cloudflare DNS", "1.1.1.1"),
            ("Quad9 DNS", "9.9.9.9"),
            ("Beispiel-Domain", "example.org"),
        ] {
            out.push((t.into(), a.into()));
        }
        let mut seen = std::collections::HashSet::new();
        out.retain(|(_, t)| seen.insert(t.to_lowercase()));
        out
    }

    fn add_actions(self: &Rc<Self>) {
        let simple = |name: &str, f: fn(&Rc<MainWindow>)| {
            let act = gio::SimpleAction::new(name, None);
            let w = Rc::downgrade(self);
            act.connect_activate(move |_, _| {
                if let Some(m) = w.upgrade() {
                    f(&m);
                }
            });
            self.window.add_action(&act);
        };
        simple("refresh", |m| m.refresh());
        simple("setup", |m| m.show_setup(None));
        simple("demo", |m| m.start_demo());
        simple("raw", |m| m.show_raw());
        let ext = gio::SimpleAction::new_stateful(
            "external",
            None,
            &self.cfg.borrow().external_ip.to_variant(),
        );
        let w = Rc::downgrade(self);
        ext.connect_change_state(move |_, v| {
            if let (Some(m), Some(on)) = (w.upgrade(), v.and_then(|v| v.get::<bool>())) {
                m.set_external_enabled(on);
            }
        });
        self.window.add_action(&ext);
    }

    fn action(&self, name: &str) -> Option<gio::SimpleAction> {
        self.window
            .lookup_action(name)
            .and_then(|a| a.downcast::<gio::SimpleAction>().ok())
    }

    // ---------------------------------------------------------- Verbinden
    #[allow(deprecated)]
    fn auto_connect(self: &Rc<Self>) {
        let cfg = self.cfg.borrow().clone();
        // RUSTYFRITZ_PASSWORD: nur für Tests ohne Schlüsselbund (z. B. mit tools/mockbox.py)
        let pw = std::env::var("RUSTYFRITZ_PASSWORD").ok().or_else(|| {
            if cfg.save_password {
                config::get_password(&cfg.host, &cfg.user)
            } else {
                None
            }
        });
        let Some(pw) = pw else {
            if config::exists() || config::imported_from_fritzinfo() {
                self.show_setup(None);
            }
            return;
        };
        let bx: Arc<dyn Backend> = Arc::new(FritzBox::new(&cfg.host, &cfg.user, &pw));
        self.busy.set_visible(true);
        self.busy.start();
        let b2 = bx.clone();
        let w = Rc::downgrade(self);
        run_async(
            move || b2.connect(),
            move |res| {
                let Some(m) = w.upgrade() else { return };
                match res {
                    Ok(model) => {
                        // aus FritzInfo übernommene Daten gleich als eigene Konfiguration speichern
                        if !config::exists() {
                            config::save(&m.cfg.borrow());
                            if cfg.save_password {
                                config::store_password(&cfg.host, &cfg.user, &pw);
                            }
                        }
                        m.use_backend(bx, model);
                    }
                    Err(e) => {
                        m.stop_busy();
                        m.show_setup(Some(&e));
                    }
                }
            },
        );
    }

    pub fn show_setup(self: &Rc<Self>, error: Option<&FritzError>) {
        let w = Rc::downgrade(self);
        let on_connected: dialogs::OnConnected = Rc::new(move |b, model, cfg| {
            if let Some(m) = w.upgrade() {
                *m.cfg.borrow_mut() = cfg;
                m.use_backend(b, model);
            }
        });
        dialogs::setup_dialog(&self.cfg.borrow(), on_connected, error).present(Some(&self.window));
    }

    pub fn start_demo(self: &Rc<Self>) {
        let b = Arc::new(DemoBox::new());
        let model = b.connect().unwrap_or_default();
        self.use_backend(b, model);
    }

    fn use_backend(self: &Rc<Self>, backend: Arc<dyn Backend>, model: String) {
        self.stop_busy();
        self.p_tools.demo.set(backend.is_demo());
        *self.backend.borrow_mut() = Some(backend);
        self.generation.set(self.generation.get() + 1);
        self.pending.set(0);
        self.p_conn.reset();
        for p in [
            &self.p_docsis.page,
            &self.p_lan.page,
            &self.p_wlan.page,
            &self.p_events.page,
            &self.p_usage.page,
            &self.p_system.page,
        ] {
            p.reset();
        }
        *self.p_conn.external.borrow_mut() = None;
        self.p_conn.graph.clear();
        self.set_connected_ui(true);
        self.main_stack.set_visible_child_name("main");
        self.window
            .set_title(Some(&format!("{APP_NAME} – {model}")));
        self.title.set_subtitle(&model);
        self.show_toast(&format!("Verbunden mit {model}"), 5);
        self.refresh();
        self.schedule_refresh();
    }

    /// Meldung, die nach `seconds` sicher verschwindet. libadwaita hält den eigenen Countdown an,
    /// solange das Fenster nicht aktiv ist – daher selbst ausblenden.
    pub fn show_toast(&self, text: &str, seconds: u32) {
        let toast = adw::Toast::new(&escape(text));
        toast.set_timeout(0);
        self.toasts.add_toast(toast.clone());
        glib::timeout_add_seconds_local_once(seconds, move || toast.dismiss());
    }

    fn set_connected_ui(&self, on: bool) {
        self.switcher_row.set_visible(on);
        self.switcher_bar.set_visible(on);
        if !on {
            self.title.set_subtitle("");
        }
        for name in ["refresh", "raw"] {
            if let Some(a) = self.action(name) {
                a.set_enabled(on);
            }
        }
    }

    // ------------------------------------------------ Aus Sicht des Internets
    pub fn set_external_enabled(self: &Rc<Self>, on: bool) {
        if let Some(act) = self.action("external") {
            if act.state().and_then(|s| s.get::<bool>()) != Some(on) {
                act.set_state(&on.to_variant());
            }
        }
        if self.cfg.borrow().external_ip != on {
            self.cfg.borrow_mut().external_ip = on;
            config::save_setting(|c| c.external_ip = on);
        }
        if *self.p_conn.external_enabled.borrow() != on {
            self.p_conn.set_external_enabled(on);
        }
        if on {
            self.refresh_external();
        }
    }

    pub fn refresh_external(self: &Rc<Self>) {
        let backend = self.backend.borrow().clone();
        let Some(b) = backend else { return };
        if !self.cfg.borrow().external_ip || self.ext_busy.get() {
            return;
        }
        self.ext_busy.set(true);
        let gen = self.generation.get();
        let w = Rc::downgrade(self);
        run_async(
            move || b.get_external(),
            move |res| {
                let Some(m) = w.upgrade() else { return };
                m.ext_busy.set(false);
                if gen != m.generation.get() || !m.cfg.borrow().external_ip {
                    return;
                }
                let ext = res.unwrap_or_else(|e| crate::model::External {
                    time: chrono::Local::now(),
                    ipv4: None,
                    ipv6: None,
                    errors: [
                        ("ipv4".to_string(), e.to_string()),
                        ("ipv6".to_string(), e.to_string()),
                    ]
                    .into(),
                });
                m.p_conn.set_external(Some(ext));
            },
        );
    }

    fn schedule_refresh(self: &Rc<Self>) {
        if let Some(id) = self.refresh_timer.borrow_mut().take() {
            id.remove();
        }
        let interval = self.cfg.borrow().interval;
        let demo = self
            .backend
            .borrow()
            .as_ref()
            .map(|b| b.is_demo())
            .unwrap_or(false);
        if interval > 0 && !demo {
            let w = Rc::downgrade(self);
            let id = glib::timeout_add_seconds_local(interval as u32, move || {
                let Some(m) = w.upgrade() else {
                    return glib::ControlFlow::Break;
                };
                if m.backend.borrow().is_some() && m.pending.get() == 0 {
                    m.refresh();
                }
                glib::ControlFlow::Continue
            });
            *self.refresh_timer.borrow_mut() = Some(id);
        }
    }

    // ------------------------------------------------------- Aktualisieren
    /// Eine Abfrage im Hintergrund; Ergebnis nur verwenden, wenn die Box noch dieselbe ist.
    fn job<T: Send + 'static>(
        self: &Rc<Self>,
        f: impl FnOnce(&dyn Backend) -> Result<T> + Send + 'static,
        ok: impl FnOnce(&Rc<Self>, T) + 'static,
        fail: impl FnOnce(&Rc<Self>, &FritzError) + 'static,
    ) {
        let Some(b) = self.backend.borrow().clone() else {
            return;
        };
        let gen = self.generation.get();
        let w = Rc::downgrade(self);
        run_async(
            move || f(&*b),
            move |res| {
                let Some(m) = w.upgrade() else { return };
                if gen == m.generation.get() {
                    match res {
                        Ok(v) => ok(&m, v),
                        Err(e) => fail(&m, &e),
                    }
                    m.job_done();
                }
            },
        );
    }

    #[allow(deprecated)]
    pub fn refresh(self: &Rc<Self>) {
        if self.backend.borrow().is_none() || self.pending.get() > 0 {
            return;
        }
        self.pending.set(6);
        self.refresh_external();
        self.busy.set_visible(true);
        self.busy.start();
        self.refresh_btn.set_sensitive(false);
        self.p_conn.page.set_loading();
        self.p_docsis.page.set_loading();
        self.p_lan.page.set_loading();
        self.p_wlan.page.set_loading();
        self.p_events.page.set_loading();
        self.p_usage.page.set_loading();
        self.p_system.page.set_loading();

        self.job(
            |b| b.get_connection(),
            |m, c| m.p_conn.update(c),
            |m, e| {
                m.p_conn.page.show_error(e);
                if e.is_auth() {
                    m.show_setup(Some(e));
                }
            },
        );
        self.job(
            |b| b.get_docsis(),
            |m, d| {
                m.p_conn.set_docsis(d.clone());
                m.p_docsis.update(d);
            },
            |m, e| m.p_docsis.page.show_error(e),
        );
        self.job(
            |b| b.get_hosts(),
            |m, h| {
                m.p_lan.update(h.clone());
                m.p_wlan.update(h);
            },
            |m, e| {
                m.p_lan.page.show_error(e);
                m.p_wlan.page.show_error(e);
            },
        );
        self.job(
            |b| b.get_events(),
            |m, ev| m.p_events.update(ev),
            |m, e| m.p_events.page.show_error(e),
        );
        self.job(
            |b| b.get_usage(),
            |m, u| m.p_usage.update(u),
            |m, e| m.p_usage.show_error(e),
        );
        self.job(
            |b| b.get_system(),
            |m, s| m.p_system.update(s),
            |m, e| m.p_system.page.show_error(e),
        );
    }

    fn job_done(&self) {
        self.pending.set(self.pending.get().saturating_sub(1));
        if self.pending.get() == 0 {
            self.stop_busy();
            self.refresh_btn.set_sensitive(true);
        }
    }

    #[allow(deprecated)]
    fn stop_busy(&self) {
        self.busy.stop();
        self.busy.set_visible(false);
    }

    fn tick_rates(self: &Rc<Self>) {
        let backend = self.backend.borrow().clone();
        let Some(b) = backend else { return };
        if self.rates_busy.get() || !self.window.is_visible() {
            return;
        }
        self.rates_busy.set(true);
        let gen = self.generation.get();
        let w = Rc::downgrade(self);
        run_async(
            move || b.get_rates(),
            move |res| {
                let Some(m) = w.upgrade() else { return };
                m.rates_busy.set(false);
                if let (Ok(r), true) = (res, gen == m.generation.get()) {
                    m.p_conn.push_rates(&r);
                    m.p_usage.push_rates(&r);
                }
            },
        );
    }

    pub fn show_raw(&self) {
        if let Some(b) = self.backend.borrow().as_ref() {
            dialogs::raw_dialog(&b.raw()).present(Some(&self.window));
        }
    }

    /// Alle Diagramme mit den neuen Farben neu zeichnen
    pub fn redraw(&self) {
        fn walk(w: &gtk::Widget) {
            if w.is::<gtk::DrawingArea>() {
                w.queue_draw();
            }
            let mut c = w.first_child();
            while let Some(child) = c {
                walk(&child);
                c = child.next_sibling();
            }
        }
        walk(self.window.upcast_ref());
    }
}
