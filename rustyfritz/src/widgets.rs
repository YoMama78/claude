//! Wiederverwendbare Widgets: Seitengerüst, Infozeilen, Kacheln, Tabellen.

use crate::model::FritzError;
use adw::prelude::*;
use gtk::{glib, pango};
use std::cell::{Cell, RefCell};
use std::rc::Rc;

pub type Callback = Rc<RefCell<Option<Rc<dyn Fn()>>>>;

pub fn call(cb: &Callback) {
    let f = cb.borrow().clone();
    if let Some(f) = f {
        f();
    }
}

pub fn label(text: &str, css: &[&str], xalign: f32) -> gtk::Label {
    let l = gtk::Label::new(Some(text));
    l.set_xalign(xalign);
    for c in css.iter().filter(|c| !c.is_empty()) {
        l.add_css_class(c);
    }
    l
}

pub fn wrap_label(text: &str, css: &[&str]) -> gtk::Label {
    let l = label(text, css, 0.0);
    l.set_wrap(true);
    l.set_wrap_mode(pango::WrapMode::WordChar);
    l
}

pub fn selectable(l: &gtk::Label) {
    l.set_selectable(true);
    l.set_can_focus(false);
}

pub fn escape(text: &str) -> String {
    glib::markup_escape_text(text).to_string()
}

/// Zeile ohne Pango-Markup (Gerätenamen können „&“ oder „<“ enthalten).
pub fn action_row(title: &str) -> adw::ActionRow {
    let row = adw::ActionRow::new();
    row.set_use_markup(false);
    row.set_title(title);
    row
}

pub fn expander_row(title: &str) -> adw::ExpanderRow {
    let row = adw::ExpanderRow::new();
    row.set_use_markup(false);
    row.set_title(title);
    row
}

pub fn icon(name: &str) -> gtk::Image {
    gtk::Image::from_icon_name(name)
}

/// Infozeile mit Wert rechts (wählbar, umbrechend)
pub fn info_row(
    title: &str,
    value: &str,
    subtitle: Option<&str>,
    css: Option<&str>,
    icon_name: Option<&str>,
) -> (adw::ActionRow, gtk::Label) {
    let row = action_row(title);
    if let Some(s) = subtitle.filter(|s| !s.is_empty()) {
        row.set_subtitle(s);
    }
    if let Some(i) = icon_name {
        row.add_prefix(&icon(i));
    }
    let val = label(
        if value.is_empty() { "–" } else { value },
        &[css.unwrap_or("")],
        1.0,
    );
    val.set_wrap(true);
    val.set_wrap_mode(pango::WrapMode::WordChar);
    selectable(&val);
    val.set_justify(gtk::Justification::Right);
    val.set_natural_wrap_mode(gtk::NaturalWrapMode::None);
    val.set_max_width_chars(42);
    row.add_suffix(&val);
    (row, val)
}

pub fn info(title: &str, value: &str) -> adw::ActionRow {
    info_row(title, value, None, None, None).0
}

pub fn group(title: Option<&str>, description: Option<&str>) -> adw::PreferencesGroup {
    let g = adw::PreferencesGroup::new();
    if let Some(t) = title {
        g.set_title(t);
    }
    if let Some(d) = description {
        g.set_description(Some(d));
    }
    g
}

pub fn group_rows(
    title: &str,
    description: Option<&str>,
    rows: &[adw::ActionRow],
) -> adw::PreferencesGroup {
    let g = group(Some(title), description);
    for r in rows {
        g.add(r);
    }
    g
}

pub fn clear_box(b: &gtk::Box) {
    while let Some(c) = b.first_child() {
        b.remove(&c);
    }
}

pub fn vbox(spacing: i32) -> gtk::Box {
    gtk::Box::new(gtk::Orientation::Vertical, spacing)
}

pub fn hbox(spacing: i32) -> gtk::Box {
    gtk::Box::new(gtk::Orientation::Horizontal, spacing)
}

pub fn spacer(h: i32) -> gtk::Box {
    let b = vbox(0);
    b.set_height_request(h);
    b
}

pub fn pill_button(text: &str, suggested: bool) -> gtk::Button {
    let b = gtk::Button::with_label(text);
    b.add_css_class("pill");
    if suggested {
        b.add_css_class("suggested-action");
    }
    b
}

/// Seitengerüst mit Lade-, Fehler- und Inhaltszustand.
#[derive(Clone)]
pub struct Page {
    pub root: gtk::Box,
    pub banner: adw::Banner,
    pub stack: gtk::Stack,
    pub error_page: adw::StatusPage,
    pub content: gtk::Box,
    pub scroller: gtk::ScrolledWindow,
    pub loaded: Rc<Cell<bool>>,
    pub on_retry: Callback,
}

impl Page {
    pub fn new(error_icon: &str, max_width: i32) -> Self {
        let root = vbox(0);
        let on_retry: Callback = Rc::new(RefCell::new(None));

        let banner = adw::Banner::new("");
        banner.set_button_label(Some("Erneut versuchen"));
        let r = on_retry.clone();
        banner.connect_button_clicked(move |_| call(&r));
        root.append(&banner);

        let stack = gtk::Stack::new();
        stack.set_transition_type(gtk::StackTransitionType::Crossfade);
        stack.set_vexpand(true);
        root.append(&stack);

        let spinner = gtk::Spinner::new();
        spinner.set_spinning(true);
        spinner.set_size_request(32, 32);
        spinner.set_halign(gtk::Align::Center);
        spinner.set_valign(gtk::Align::Center);
        stack.add_named(&spinner, Some("loading"));

        let error_page = adw::StatusPage::new();
        error_page.set_icon_name(Some(error_icon));
        error_page.set_title("Daten nicht verfügbar");
        let btn = pill_button("Erneut versuchen", true);
        btn.set_halign(gtk::Align::Center);
        let r = on_retry.clone();
        btn.connect_clicked(move |_| call(&r));
        error_page.set_child(Some(&btn));
        stack.add_named(&error_page, Some("error"));

        let content = vbox(24);
        content.set_margin_top(18);
        content.set_margin_bottom(24);
        content.set_margin_start(12);
        content.set_margin_end(12);
        let clamp = adw::Clamp::new();
        clamp.set_maximum_size(max_width);
        clamp.set_tightening_threshold(700);
        clamp.set_child(Some(&content));
        let scroller = gtk::ScrolledWindow::new();
        scroller.set_hscrollbar_policy(gtk::PolicyType::Never);
        scroller.set_child(Some(&clamp));
        stack.add_named(&scroller, Some("content"));

        Page {
            root,
            banner,
            stack,
            error_page,
            content,
            scroller,
            loaded: Rc::new(Cell::new(false)),
            on_retry,
        }
    }

    pub fn set_loading(&self) {
        if !self.loaded.get() {
            self.stack.set_visible_child_name("loading");
        }
    }

    pub fn show_content(&self) {
        self.loaded.set(true);
        self.banner.set_revealed(false);
        self.stack.set_visible_child_name("content");
    }

    pub fn show_error(&self, err: &FritzError) {
        let msg = err.to_string();
        if self.loaded.get() {
            self.banner
                .set_title(&escape(&format!("Aktualisierung fehlgeschlagen: {msg}")));
            self.banner.set_revealed(true);
        } else {
            self.error_page.set_description(Some(&escape(&msg)));
            self.stack.set_visible_child_name("error");
        }
    }

    pub fn reset(&self) {
        self.loaded.set(false);
        self.banner.set_revealed(false);
        self.stack.set_visible_child_name("loading");
    }
}

pub fn card() -> gtk::Box {
    let b = hbox(0);
    b.add_css_class("card");
    b
}

pub fn status_card(
    icon_name: &str,
    title: &str,
    subtitle: Option<&str>,
    css: Option<&str>,
) -> gtk::Box {
    let b = card();
    let inner = hbox(18);
    for (f, v) in [
        (gtk::Box::set_margin_top as fn(&gtk::Box, i32), 18),
        (gtk::Box::set_margin_bottom, 18),
        (gtk::Box::set_margin_start, 18),
        (gtk::Box::set_margin_end, 18),
    ] {
        f(&inner, v);
    }
    b.append(&inner);
    let img = icon(icon_name);
    img.set_pixel_size(48);
    if let Some(c) = css {
        img.add_css_class(c);
    }
    inner.append(&img);
    let texts = vbox(4);
    texts.set_valign(gtk::Align::Center);
    texts.append(&wrap_label(title, &["title-2"]));
    if let Some(s) = subtitle {
        let l = wrap_label(s, &["dim-label"]);
        selectable(&l);
        texts.append(&l);
    }
    inner.append(&texts);
    b
}

fn margins(w: &impl IsA<gtk::Widget>, top: i32, bottom: i32, start: i32, end: i32) {
    w.set_margin_top(top);
    w.set_margin_bottom(bottom);
    w.set_margin_start(start);
    w.set_margin_end(end);
}

/// Kleine Kennzahl-Kachel
pub fn stat_tile(
    caption: &str,
    value: &str,
    css: Option<&str>,
    icon_name: Option<&str>,
) -> (gtk::Box, gtk::Label) {
    let b = vbox(2);
    b.add_css_class("card");
    b.set_hexpand(true);
    let inner = vbox(4);
    margins(&inner, 12, 12, 14, 14);
    b.append(&inner);
    let head = hbox(6);
    if let Some(i) = icon_name {
        let img = icon(i);
        img.add_css_class("dim-label");
        head.append(&img);
    }
    let cap = label(caption, &["caption-heading", "dim-label"], 0.0);
    cap.set_ellipsize(pango::EllipsizeMode::End);
    head.append(&cap);
    inner.append(&head);
    let val = wrap_label(value, &["title-3", "numeric", css.unwrap_or("")]);
    inner.append(&val);
    (b, val)
}

pub fn tile(caption: &str, value: &str, css: Option<&str>, icon_name: Option<&str>) -> gtk::Box {
    stat_tile(caption, value, css, icon_name).0
}

pub fn tile_row(tiles: &[gtk::Box], min: u32, max: u32) -> gtk::FlowBox {
    let flow = gtk::FlowBox::new();
    flow.set_selection_mode(gtk::SelectionMode::None);
    flow.set_homogeneous(true);
    flow.set_min_children_per_line(min);
    flow.set_max_children_per_line(max);
    flow.set_column_spacing(12);
    flow.set_row_spacing(12);
    for t in tiles {
        flow.append(t);
    }
    let mut c = flow.first_child();
    while let Some(w) = c {
        w.set_focusable(false);
        c = w.next_sibling();
    }
    flow
}

/// Tabellenzelle: Text und optionale CSS-Klasse
pub struct Cell2(pub String, pub Option<&'static str>);

impl From<String> for Cell2 {
    fn from(s: String) -> Self {
        Cell2(s, None)
    }
}
impl From<&str> for Cell2 {
    fn from(s: &str) -> Self {
        Cell2(s.to_string(), None)
    }
}

/// columns: [(Titel, xalign)], rows: Zellen -> Karten-Widget
pub fn table(columns: &[(&str, f32)], rows: Vec<Vec<Cell2>>) -> gtk::Box {
    let grid = gtk::Grid::new();
    grid.set_column_spacing(22);
    grid.set_row_spacing(7);
    margins(&grid, 12, 12, 14, 14);
    for (c, (title, xalign)) in columns.iter().enumerate() {
        grid.attach(
            &label(title, &["caption-heading", "dim-label"], *xalign),
            c as i32,
            0,
            1,
            1,
        );
    }
    let sep = gtk::Separator::new(gtk::Orientation::Horizontal);
    sep.set_margin_top(2);
    sep.set_margin_bottom(2);
    grid.attach(&sep, 0, 1, columns.len() as i32, 1);
    for (r, row) in rows.iter().enumerate() {
        for (c, Cell2(text, css)) in row.iter().enumerate() {
            let l = label(
                if text.is_empty() { "–" } else { text },
                &["numeric", css.unwrap_or("")],
                columns[c].1,
            );
            selectable(&l);
            grid.attach(&l, c as i32, r as i32 + 2, 1, 1);
        }
    }
    let sw = gtk::ScrolledWindow::new();
    sw.set_vscrollbar_policy(gtk::PolicyType::Never);
    sw.set_hscrollbar_policy(gtk::PolicyType::Automatic);
    sw.set_propagate_natural_height(true);
    sw.set_child(Some(&grid));
    sw.set_hexpand(true);
    let c = card();
    c.append(&sw);
    c
}

/// Karte um ein Diagramm
pub fn chart_card(chart: &impl IsA<gtk::Widget>) -> gtk::Box {
    let c = card();
    let inner = hbox(0);
    margins(&inner, 10, 8, 6, 12);
    inner.set_hexpand(true);
    inner.append(chart);
    c.append(&inner);
    c
}

/// Zeile mit Füllstandsbalken (0…1)
pub fn level_row(
    title: &str,
    fraction: f64,
    text: &str,
    subtitle: Option<&str>,
    css: Option<&str>,
) -> adw::ActionRow {
    let row = action_row(title);
    if let Some(s) = subtitle.filter(|s| !s.is_empty()) {
        row.set_subtitle(s);
    }
    let b = hbox(12);
    b.set_valign(gtk::Align::Center);
    let bar = gtk::LevelBar::new();
    bar.set_min_value(0.0);
    bar.set_max_value(1.0);
    bar.set_value(fraction.clamp(0.0, 1.0));
    bar.set_width_request(160);
    bar.set_valign(gtk::Align::Center);
    for o in ["low", "high", "full"] {
        bar.remove_offset_value(Some(o));
    }
    if let Some(c) = css.filter(|c| *c == "warning" || *c == "error") {
        bar.add_css_class(c);
    }
    b.append(&bar);
    b.append(&label(text, &["numeric", css.unwrap_or("")], 1.0));
    row.add_suffix(&b);
    row
}

/// Status-Seite (kompakt) mit Knopf „Erneut versuchen“
pub fn compact_status(
    icon_name: &str,
    title: &str,
    description: &str,
    retry: Option<Callback>,
) -> adw::StatusPage {
    let st = adw::StatusPage::new();
    st.set_icon_name(Some(icon_name));
    st.set_title(title);
    st.set_description(Some(&escape(description)));
    st.add_css_class("compact");
    if let Some(r) = retry {
        let btn = pill_button("Erneut versuchen", true);
        btn.set_halign(gtk::Align::Center);
        btn.connect_clicked(move |_| call(&r));
        st.set_child(Some(&btn));
    }
    st
}
