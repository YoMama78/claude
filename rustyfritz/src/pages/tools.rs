//! Reiter „Tools“: ping, traceroute, dig, nslookup, Rückwärtssuche und whois.
//!
//! Die Befehle laufen als eigene Prozesse (gio::Subprocess), die Ausgabe erscheint blockweise.
//! „Stopp“ schickt erst SIGINT (ping zeigt dann noch seine Statistik) und beendet den Prozess
//! nach zwei Sekunden hart. Gleiches Verhalten wie der Reiter Tools in FritzInfo.

use crate::nettools::{self, BuildError, Options};
use crate::widgets::{hbox, label, vbox};
use adw::prelude::*;
use gtk::{gio, glib, pango};
use std::cell::{Cell, RefCell};
use std::collections::HashMap;
use std::rc::Rc;
use std::time::Duration;

const SIGINT: i32 = 2;
pub type Presets = Rc<dyn Fn() -> Vec<(String, String)>>;

pub struct ToolsPage {
    pub root: gtk::Box,
    pub presets: RefCell<Option<Presets>>,
    pub demo: Cell<bool>,
    tool: RefCell<&'static str>,
    buttons: HashMap<&'static str, gtk::ToggleButton>,
    desc: gtk::Label,
    pub entry: gtk::Entry,
    presets_pop: gtk::Popover,
    run_btn: gtk::Button,
    opts: gtk::Stack,
    count: gtk::SpinButton,
    hops: gtk::SpinButton,
    ipver_ping: gtk::DropDown,
    ipver_tr: gtk::DropDown,
    rtype_dig: gtk::DropDown,
    rtype_ns: gtk::DropDown,
    server_dig: gtk::Entry,
    server_ns: gtk::Entry,
    server_rev: gtk::Entry,
    short: gtk::CheckButton,
    cmd_label: gtk::Label,
    spinner: gtk::Spinner,
    status: gtk::Label,
    view: gtk::TextView,
    buffer: gtk::TextBuffer,
    end_mark: gtk::TextMark,
    proc: RefCell<Option<gio::Subprocess>>,
    user_stop: Cell<bool>,
    demo_timer: RefCell<Option<glib::SourceId>>,
}

fn drop_down(items: &[&str]) -> gtk::DropDown {
    gtk::DropDown::from_strings(items)
}

fn server_entry() -> gtk::Entry {
    let e = gtk::Entry::new();
    e.set_placeholder_text(Some("Standard"));
    e.set_width_chars(18);
    e
}

fn spin(lo: f64, hi: f64, val: f64) -> gtk::SpinButton {
    let s = gtk::SpinButton::with_range(lo, hi, 1.0);
    s.set_value(val);
    s
}

fn opt_box(items: &[(Option<&str>, &gtk::Widget)]) -> gtk::Box {
    let b = hbox(18);
    if items.is_empty() {
        b.append(&label("Keine weiteren Einstellungen nötig.", &["dim-label", "caption"], 0.0));
    }
    for (title, w) in items {
        match title {
            Some(t) => {
                let part = hbox(8);
                part.append(&label(t, &["dim-label"], 0.0));
                part.append(*w);
                b.append(&part);
            }
            None => b.append(*w),
        }
    }
    b
}

fn icon_button(icon: &str, tip: &str) -> gtk::Button {
    let b = gtk::Button::from_icon_name(icon);
    b.set_tooltip_text(Some(tip));
    b.add_css_class("flat");
    b
}

/// UTF-8 blockweise dekodieren; ein am Blockende angeschnittenes Zeichen bleibt in `carry`.
fn decode(carry: &mut Vec<u8>, data: &[u8], last: bool) -> String {
    carry.extend_from_slice(data);
    let mut out = String::new();
    loop {
        match std::str::from_utf8(carry) {
            Ok(s) => {
                out.push_str(s);
                carry.clear();
                return out;
            }
            Err(e) => {
                let good = e.valid_up_to();
                out.push_str(std::str::from_utf8(&carry[..good]).unwrap_or(""));
                match e.error_len() {
                    Some(n) => {
                        out.push('\u{FFFD}');
                        carry.drain(..good + n);
                    }
                    None => {
                        // unvollständig: auf den nächsten Block warten
                        carry.drain(..good);
                        if last {
                            out.push('\u{FFFD}');
                            carry.clear();
                        }
                        return out;
                    }
                }
            }
        }
    }
}

impl ToolsPage {
    #[allow(deprecated)]
    pub fn new() -> Rc<Self> {
        let root = vbox(0);
        let outer = vbox(18);
        outer.set_margin_top(18);
        outer.set_margin_bottom(18);
        outer.set_margin_start(12);
        outer.set_margin_end(12);
        let clamp = adw::Clamp::new();
        clamp.set_maximum_size(1100);
        clamp.set_tightening_threshold(700);
        clamp.set_vexpand(true);
        clamp.set_child(Some(&outer));
        root.append(&clamp);

        // ---- Werkzeugwahl
        let flow = gtk::FlowBox::new();
        flow.set_selection_mode(gtk::SelectionMode::None);
        flow.set_max_children_per_line(6);
        flow.set_min_children_per_line(2);
        flow.set_column_spacing(6);
        flow.set_row_spacing(6);
        let mut buttons = HashMap::new();
        let mut first: Option<gtk::ToggleButton> = None;
        for (key, title, desc) in nettools::TOOLS {
            let b = gtk::ToggleButton::with_label(title);
            b.set_tooltip_text(Some(desc));
            b.add_css_class("pill");
            match &first {
                Some(f) => b.set_group(Some(f)),
                None => first = Some(b.clone()),
            }
            flow.append(&b);
            buttons.insert(*key, b);
        }
        let mut c = flow.first_child();
        while let Some(w) = c {
            w.set_focusable(false);
            c = w.next_sibling();
        }
        outer.append(&flow);
        let desc = label("", &["dim-label"], 0.0);
        desc.set_wrap(true);
        outer.append(&desc);

        // ---- Ziel + Start
        let row = hbox(8);
        let entry = gtk::Entry::new();
        entry.set_hexpand(true);
        entry.set_placeholder_text(Some("Hostname oder IP-Adresse, z. B. fritz.box"));
        row.append(&entry);
        let presets_btn = gtk::MenuButton::new();
        presets_btn.set_icon_name("view-list-bullet-symbolic");
        presets_btn.set_tooltip_text(Some("Ziel auswählen"));
        let presets_pop = gtk::Popover::new();
        presets_btn.set_popover(Some(&presets_pop));
        row.append(&presets_btn);
        let run_btn = gtk::Button::with_label("Starten");
        run_btn.add_css_class("suggested-action");
        row.append(&run_btn);
        outer.append(&row);

        // ---- Optionen je Werkzeug
        let opts = gtk::Stack::new();
        opts.set_transition_type(gtk::StackTransitionType::Crossfade);
        opts.set_vhomogeneous(false);
        let (count, hops) = (spin(1.0, 100.0, 4.0), spin(1.0, 64.0, 30.0));
        let (ipver_ping, ipver_tr) = (drop_down(nettools::IP_VERSIONS), drop_down(nettools::IP_VERSIONS));
        let (rtype_dig, rtype_ns) = (drop_down(nettools::RECORD_TYPES), drop_down(nettools::RECORD_TYPES));
        let (server_dig, server_ns, server_rev) = (server_entry(), server_entry(), server_entry());
        let short = gtk::CheckButton::with_label("Nur Ergebnis (+short)");
        fn w(x: &impl IsA<gtk::Widget>) -> gtk::Widget {
            x.clone().upcast()
        }
        let pages: [(&str, gtk::Box); 6] = [
            ("ping", opt_box(&[(Some("Anzahl"), &w(&count)), (Some("IP-Version"), &w(&ipver_ping))])),
            (
                "traceroute",
                opt_box(&[(Some("Max. Sprünge"), &w(&hops)), (Some("IP-Version"), &w(&ipver_tr))]),
            ),
            (
                "dig",
                opt_box(&[
                    (Some("Eintragstyp"), &w(&rtype_dig)),
                    (Some("DNS-Server"), &w(&server_dig)),
                    (None, &w(&short)),
                ]),
            ),
            (
                "nslookup",
                opt_box(&[(Some("Eintragstyp"), &w(&rtype_ns)), (Some("DNS-Server"), &w(&server_ns))]),
            ),
            ("reverse", opt_box(&[(Some("DNS-Server"), &w(&server_rev))])),
            ("whois", opt_box(&[])),
        ];
        for (name, b) in &pages {
            opts.add_named(b, Some(name));
        }
        outer.append(&opts);

        // ---- Ausgabe
        let card = vbox(0);
        card.add_css_class("card");
        card.set_vexpand(true);
        let head = hbox(8);
        head.set_margin_top(8);
        head.set_margin_bottom(6);
        head.set_margin_start(12);
        head.set_margin_end(8);
        let cmd_label = label("Noch kein Befehl ausgeführt", &["monospace", "dim-label"], 0.0);
        cmd_label.set_hexpand(true);
        cmd_label.set_ellipsize(pango::EllipsizeMode::End);
        cmd_label.set_selectable(true);
        head.append(&cmd_label);
        let spinner = gtk::Spinner::new();
        spinner.set_visible(false);
        head.append(&spinner);
        let status = label("", &["caption"], 0.0);
        head.append(&status);
        let copy = icon_button("edit-copy-symbolic", "Ausgabe kopieren");
        head.append(&copy);
        let clear = icon_button("edit-clear-all-symbolic", "Ausgabe leeren");
        head.append(&clear);
        card.append(&head);
        card.append(&gtk::Separator::new(gtk::Orientation::Horizontal));
        let view = gtk::TextView::new();
        view.set_editable(false);
        view.set_monospace(true);
        view.set_cursor_visible(false);
        view.set_wrap_mode(gtk::WrapMode::WordChar);
        for (m, v) in [("left", 12), ("right", 12), ("top", 10), ("bottom", 10)] {
            match m {
                "left" => view.set_left_margin(v),
                "right" => view.set_right_margin(v),
                "top" => view.set_top_margin(v),
                _ => view.set_bottom_margin(v),
            }
        }
        let buffer = view.buffer();
        let end_mark = buffer.create_mark(Some("end"), &buffer.end_iter(), false);
        let table = buffer.tag_table();
        table.add(&gtk::TextTag::builder().name("cmd").weight(700).build());
        table.add(&gtk::TextTag::builder().name("note").style(pango::Style::Italic).build());
        let sw = gtk::ScrolledWindow::new();
        sw.set_child(Some(&view));
        sw.set_vexpand(true);
        sw.set_min_content_height(220);
        card.append(&sw);
        outer.append(&card);

        let me = Rc::new(ToolsPage {
            root,
            presets: RefCell::new(None),
            demo: Cell::new(false),
            tool: RefCell::new("ping"),
            buttons,
            desc,
            entry,
            presets_pop,
            run_btn,
            opts,
            count,
            hops,
            ipver_ping,
            ipver_tr,
            rtype_dig,
            rtype_ns,
            server_dig,
            server_ns,
            server_rev,
            short,
            cmd_label,
            spinner,
            status,
            view,
            buffer,
            end_mark,
            proc: RefCell::new(None),
            user_stop: Cell::new(false),
            demo_timer: RefCell::new(None),
        });

        for (key, b) in &me.buttons {
            let (wk, key) = (Rc::downgrade(&me), *key);
            b.connect_toggled(move |b| {
                if let (Some(m), true) = (wk.upgrade(), b.is_active()) {
                    m.select(key);
                }
            });
        }
        let start = |m: &Rc<ToolsPage>| {
            let wk = Rc::downgrade(m);
            move || {
                if let Some(m) = wk.upgrade() {
                    m.start();
                }
            }
        };
        let s1 = start(&me);
        me.entry.connect_activate(move |_| s1());
        for e in [&me.server_dig, &me.server_ns, &me.server_rev] {
            let s = start(&me);
            e.connect_activate(move |_| s());
        }
        let wk = Rc::downgrade(&me);
        me.run_btn.connect_clicked(move |_| {
            if let Some(m) = wk.upgrade() {
                if m.running() {
                    m.stop();
                } else {
                    m.start();
                }
            }
        });
        let wk = Rc::downgrade(&me);
        me.presets_pop.connect_show(move |_| {
            if let Some(m) = wk.upgrade() {
                m.fill_presets();
            }
        });
        let buf = me.buffer.clone();
        clear.connect_clicked(move |_| buf.set_text(""));
        let buf = me.buffer.clone();
        copy.connect_clicked(move |b| {
            let (s, e) = buf.bounds();
            b.clipboard().set_text(&buf.text(&s, &e, false));
        });

        me.buttons["ping"].set_active(true);
        me.select("ping");
        me
    }

    fn select(&self, key: &'static str) {
        *self.tool.borrow_mut() = key;
        self.opts.set_visible_child_name(key);
        let extra = if key == "reverse" { " – bitte eine IP-Adresse eingeben." } else { "." };
        self.desc.set_label(&format!("{}{extra}", nettools::description(key)));
    }

    fn dropval(d: &gtk::DropDown, items: &[&str]) -> String {
        items.get(d.selected() as usize).unwrap_or(&items[0]).to_string()
    }

    fn options(&self) -> Options {
        let t = *self.tool.borrow();
        let mut o = Options {
            count: self.count.value() as u32,
            hops: self.hops.value() as u32,
            ..Default::default()
        };
        match t {
            "ping" => o.ipver = Self::dropval(&self.ipver_ping, nettools::IP_VERSIONS),
            "traceroute" => o.ipver = Self::dropval(&self.ipver_tr, nettools::IP_VERSIONS),
            "dig" => {
                o.rtype = Self::dropval(&self.rtype_dig, nettools::RECORD_TYPES);
                o.server = self.server_dig.text().to_string();
                o.short = self.short.is_active();
            }
            "nslookup" => {
                o.rtype = Self::dropval(&self.rtype_ns, nettools::RECORD_TYPES);
                o.server = self.server_ns.text().to_string();
            }
            "reverse" => o.server = self.server_rev.text().to_string(),
            _ => {}
        }
        o
    }

    fn fill_presets(self: &Rc<Self>) {
        let b = vbox(2);
        for m in ["top", "bottom", "start", "end"] {
            match m {
                "top" => b.set_margin_top(6),
                "bottom" => b.set_margin_bottom(6),
                "start" => b.set_margin_start(6),
                _ => b.set_margin_end(6),
            }
        }
        let presets = self.presets.borrow().as_ref().map(|f| f()).unwrap_or_default();
        for (title, target) in &presets {
            let btn = gtk::Button::new();
            btn.add_css_class("flat");
            let inner = vbox(1);
            inner.append(&label(title, &[], 0.0));
            inner.append(&label(target, &["caption", "dim-label", "monospace"], 0.0));
            btn.set_child(Some(&inner));
            let (wk, target) = (Rc::downgrade(self), target.clone());
            btn.connect_clicked(move |_| {
                if let Some(m) = wk.upgrade() {
                    m.presets_pop.popdown();
                    m.entry.set_text(&target);
                    m.entry.grab_focus();
                }
            });
            b.append(&btn);
        }
        if presets.is_empty() {
            b.append(&label("Keine Vorschläge", &["dim-label"], 0.0));
        }
        self.presets_pop.set_child(Some(&b));
    }

    // ---------------------------------------------------------------- Ablauf
    fn running(&self) -> bool {
        self.proc.borrow().is_some() || self.demo_timer.borrow().is_some()
    }

    fn append(&self, text: &str, tag: Option<&str>) {
        let mut end = self.buffer.end_iter();
        match tag {
            Some(t) => self.buffer.insert_with_tags_by_name(&mut end, text, &[t]),
            None => self.buffer.insert(&mut end, text),
        }
        self.buffer.move_mark(&self.end_mark, &self.buffer.end_iter());
        self.view.scroll_mark_onscreen(&self.end_mark);
    }

    #[allow(deprecated)]
    fn set_running(&self, on: bool, status: &str) {
        self.run_btn.set_label(if on { "Stopp" } else { "Starten" });
        if on {
            self.run_btn.remove_css_class("suggested-action");
            self.run_btn.add_css_class("destructive-action");
        } else {
            self.run_btn.remove_css_class("destructive-action");
            self.run_btn.add_css_class("suggested-action");
        }
        self.spinner.set_visible(on);
        self.spinner.set_spinning(on);
        for b in self.buttons.values() {
            b.set_sensitive(!on);
        }
        self.status.set_label(status);
        for c in ["success", "error", "dim-label"] {
            self.status.remove_css_class(c);
        }
    }

    fn finish(&self, text: &str, css: &str) {
        self.status.set_label(text);
        self.status.add_css_class(css);
    }

    pub fn start(self: &Rc<Self>) {
        if self.running() {
            return;
        }
        let tool = *self.tool.borrow();
        let target = self.entry.text().to_string();
        let opts = self.options();
        let (argv, note) = match nettools::build(tool, &target, &opts) {
            Ok(x) => x,
            Err(BuildError::Input(msg)) => {
                self.set_running(false, "");
                self.finish(&msg, "error");
                return;
            }
            Err(BuildError::Missing(prog)) => {
                if self.buffer.char_count() > 0 {
                    self.append("\n", None);
                }
                self.append(
                    &format!(
                        "„{prog}“ ist nicht installiert.\nInstallieren mit:  {}\n",
                        nettools::install_hint(prog)
                    ),
                    Some("note"),
                );
                self.set_running(false, "");
                self.finish("Programm fehlt", "error");
                return;
            }
        };
        if self.buffer.char_count() > 0 {
            self.append("\n", None);
        }
        let cmd = nettools::display(&argv);
        self.cmd_label.set_label(&format!("$ {cmd}"));
        self.append(&format!("$ {cmd}\n"), Some("cmd"));
        if let Some(n) = note {
            self.append(&format!("{n}\n"), Some("note"));
        }
        self.set_running(true, "läuft …");

        if self.demo.get() {
            self.run_demo(nettools::demo_output(tool, &target, &opts));
            return;
        }
        let args: Vec<&std::ffi::OsStr> = argv.iter().map(std::ffi::OsStr::new).collect();
        let proc = match gio::Subprocess::newv(
            &args,
            gio::SubprocessFlags::STDOUT_PIPE | gio::SubprocessFlags::STDERR_MERGE,
        ) {
            Ok(p) => p,
            Err(e) => {
                self.append(&format!("Start fehlgeschlagen: {}\n", e.message()), Some("note"));
                self.set_running(false, "");
                self.finish("Fehler", "error");
                return;
            }
        };
        self.user_stop.set(false);
        *self.proc.borrow_mut() = Some(proc.clone());
        let me = self.clone();
        glib::MainContext::default().spawn_local(async move {
            // Ausgabe blockweise lesen; ein leerer Block heißt sicher „Ende der Ausgabe“
            if let Some(stream) = proc.stdout_pipe() {
                let mut carry = Vec::new();
                loop {
                    match stream.read_bytes_future(8192, glib::Priority::DEFAULT).await {
                        Ok(bytes) if !bytes.is_empty() => {
                            let text = decode(&mut carry, &bytes, false);
                            me.append(&text, None);
                        }
                        _ => break,
                    }
                }
                let rest = decode(&mut carry, &[], true);
                if !rest.is_empty() {
                    me.append(&rest, None);
                }
            }
            let _ = proc.wait_future().await;
            me.proc.borrow_mut().take();
            me.set_running(false, "");
            if proc.has_signaled() || me.user_stop.get() {
                me.finish("abgebrochen", "dim-label");
            } else if proc.has_exited() && proc.exit_status() == 0 {
                me.finish("fertig", "success");
            } else {
                me.finish(&format!("beendet mit Code {}", proc.exit_status()), "error");
            }
        });
    }

    pub fn stop(&self) {
        if let Some(id) = self.demo_timer.borrow_mut().take() {
            id.remove();
            self.set_running(false, "");
            self.finish("abgebrochen", "dim-label");
            return;
        }
        let proc = self.proc.borrow().clone();
        if let Some(p) = proc {
            self.user_stop.set(true);
            p.send_signal(SIGINT);
            glib::timeout_add_local_once(Duration::from_secs(2), move || {
                if !p.has_exited() && !p.has_signaled() {
                    p.force_exit();
                }
            });
        }
    }

    /// Beim Schließen des Fensters laufende Befehle beenden
    pub fn shutdown(&self) {
        if let Some(p) = self.proc.borrow().as_ref() {
            p.force_exit();
        }
    }

    fn run_demo(self: &Rc<Self>, lines: Vec<String>) {
        let lines = RefCell::new(lines.into_iter());
        let wk = Rc::downgrade(self);
        let id = glib::timeout_add_local(Duration::from_millis(120), move || {
            let Some(m) = wk.upgrade() else {
                return glib::ControlFlow::Break;
            };
            match lines.borrow_mut().next() {
                Some(l) => {
                    m.append(&format!("{l}\n"), None);
                    glib::ControlFlow::Continue
                }
                None => {
                    m.demo_timer.borrow_mut().take();
                    m.set_running(false, "");
                    m.finish("fertig", "success");
                    glib::ControlFlow::Break
                }
            }
        });
        *self.demo_timer.borrow_mut() = Some(id);
    }
}

#[cfg(test)]
mod tests {
    use super::decode;

    #[test]
    fn utf8_ueber_blockgrenzen() {
        let s = "Grüße – ü";
        let b = s.as_bytes();
        let mut carry = Vec::new();
        let mut out = String::new();
        for chunk in b.chunks(3) {
            out.push_str(&decode(&mut carry, chunk, false));
        }
        out.push_str(&decode(&mut carry, &[], true));
        assert_eq!(out, s);
        // Latin-1 (z. B. von whois) wird ersetzt statt abzubrechen
        let mut carry = Vec::new();
        assert_eq!(decode(&mut carry, b"Stra\xdfe\n", true), "Stra\u{FFFD}e\n");
    }
}
