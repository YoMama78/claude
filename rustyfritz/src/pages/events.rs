//! Reiter „Ereignisse“: Ereignisprotokoll der FRITZ!Box.

use crate::model::Event;
use crate::widgets::*;
use adw::prelude::*;
use chrono::{Datelike, Local, NaiveDate};
use std::cell::RefCell;
use std::rc::Rc;

const WEEKDAYS: [&str; 7] = [
    "Montag",
    "Dienstag",
    "Mittwoch",
    "Donnerstag",
    "Freitag",
    "Samstag",
    "Sonntag",
];
const MAX_ROWS: usize = 500;

fn category_icon(cat: &str) -> &'static str {
    match cat {
        "Internet" => "fritz-internet-symbolic",
        "WLAN" => "network-wireless-symbolic",
        "System" => "emblem-system-symbolic",
        "Telefonie" => "call-start-symbolic",
        "USB" => "media-removable-symbolic",
        "Netzwerk" => "fritz-lan-symbolic",
        "DECT" => "phone-symbolic",
        "Smart Home" => "lightbulb-symbolic",
        _ => "dialog-information-symbolic",
    }
}

fn day_title(d: Option<NaiveDate>) -> String {
    let Some(d) = d else {
        return "Ohne Datum".into();
    };
    let today = Local::now().date_naive();
    if d == today {
        "Heute".into()
    } else if Some(d) == today.pred_opt() {
        "Gestern".into()
    } else {
        format!(
            "{}, {}",
            WEEKDAYS[d.weekday().num_days_from_monday() as usize],
            d.format("%d.%m.%Y")
        )
    }
}

pub struct EventsPage {
    pub page: Page,
    events: RefCell<Vec<Event>>,
    categories: RefCell<Vec<String>>,
    search: gtk::SearchEntry,
    model: gtk::StringList,
    filter: gtk::DropDown,
    summary: gtk::Label,
    body: gtk::Box,
}

impl EventsPage {
    pub fn new() -> Rc<Self> {
        let page = Page::new("fritz-events-symbolic", 1000);
        let bar = hbox(12);
        let search = gtk::SearchEntry::new();
        search.set_placeholder_text(Some("Ereignisse durchsuchen"));
        search.set_hexpand(true);
        bar.append(&search);
        let model = gtk::StringList::new(&["Alle"]);
        let filter = gtk::DropDown::new(Some(model.clone()), None::<gtk::Expression>);
        filter.set_tooltip_text(Some("Kategorie"));
        bar.append(&filter);
        page.content.append(&bar);
        let summary = label("", &["dim-label", "caption"], 0.0);
        page.content.append(&summary);
        let body = vbox(24);
        page.content.append(&body);
        let me = Rc::new(EventsPage {
            page,
            events: RefCell::new(vec![]),
            categories: RefCell::new(vec!["Alle".into()]),
            search,
            model,
            filter,
            summary,
            body,
        });
        let w = Rc::downgrade(&me);
        me.search.connect_search_changed(move |_| {
            if let Some(m) = w.upgrade() {
                m.render();
            }
        });
        let w = Rc::downgrade(&me);
        me.filter.connect_selected_notify(move |_| {
            if let Some(m) = w.upgrade() {
                m.render();
            }
        });
        me
    }

    fn selected(&self) -> String {
        let i = self.filter.selected() as usize;
        self.categories
            .borrow()
            .get(i)
            .cloned()
            .unwrap_or_else(|| "Alle".into())
    }

    pub fn update(&self, mut events: Vec<Event>) {
        // neueste zuerst, Einträge ohne Datum ans Ende
        events.sort_by(|a, b| (b.dt.is_some(), b.dt).cmp(&(a.dt.is_some(), a.dt)));
        let mut cats: Vec<String> = events
            .iter()
            .map(|e| e.category.clone())
            .filter(|c| !c.is_empty())
            .collect();
        cats.sort();
        cats.dedup();
        let current = self.selected();
        *self.events.borrow_mut() = events;
        let mut wanted = vec!["Alle".to_string()];
        wanted.extend(cats);
        if wanted != *self.categories.borrow() {
            *self.categories.borrow_mut() = wanted.clone();
            let strs: Vec<&str> = wanted.iter().map(String::as_str).collect();
            self.model.splice(0, self.model.n_items(), &strs);
            let idx = wanted.iter().position(|c| *c == current).unwrap_or(0);
            self.filter.set_selected(idx as u32);
        }
        self.render();
        self.page.show_content();
    }

    fn render(&self) {
        clear_box(&self.body);
        let cat = self.selected();
        let q = self.search.text().trim().to_lowercase();
        let events = self.events.borrow();
        let items: Vec<&Event> = events
            .iter()
            .filter(|e| {
                (cat == "Alle" || e.category == cat)
                    && (q.is_empty() || e.text.to_lowercase().contains(&q))
            })
            .collect();
        let n = items.len();
        self.summary.set_label(&format!(
            "{n} von {} Ereignissen{}",
            events.len(),
            if n > MAX_ROWS {
                format!(" – die neuesten {MAX_ROWS} werden angezeigt")
            } else {
                String::new()
            }
        ));
        if items.is_empty() {
            self.body.append(&compact_status(
                "fritz-events-symbolic",
                "Keine Ereignisse",
                "Für diesen Filter gibt es keine Einträge.",
                None,
            ));
            return;
        }
        let mut current_day: Option<Option<NaiveDate>> = None;
        let mut g: Option<adw::PreferencesGroup> = None;
        for e in items.iter().take(MAX_ROWS) {
            let d = e.dt.map(|dt| dt.date());
            if current_day != Some(d) {
                current_day = Some(d);
                let ng = group(Some(&day_title(d)), None);
                self.body.append(&ng);
                g = Some(ng);
            }
            let row = action_row(&e.text);
            row.set_title_lines(0);
            let tm = match e.dt {
                Some(dt) => dt.format("%H:%M:%S").to_string(),
                None => format!("{} {}", e.date, e.time),
            };
            row.set_subtitle(&format!("{tm} · {}", e.category));
            row.add_prefix(&icon(category_icon(&e.category)));
            if let Some(g) = &g {
                g.add(&row);
            }
        }
    }
}
