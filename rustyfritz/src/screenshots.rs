//! Screenshots aller Reiter im Demo-Modus (für README und Webseite):
//!   rustyfritz --screenshots ORDNER [BREITE] [DESIGN] [REITER,…]

use crate::backend::Backend;
use crate::demo::DemoBox;
use crate::window::MainWindow;
use adw::prelude::*;
use gtk::{glib, graphene};
use std::path::{Path, PathBuf};
use std::rc::Rc;
use std::time::Duration;

fn shot(win: &adw::ApplicationWindow, path: &Path) {
    let (w, h) = (win.width(), win.height());
    let paintable = gtk::WidgetPaintable::new(Some(win));
    let snap = gtk::Snapshot::new();
    paintable.snapshot(&snap, w as f64, h as f64);
    let Some(node) = snap.to_node() else { return };
    let Some(renderer) = win.native().and_then(|n| n.renderer()) else {
        return;
    };
    let tex = renderer.render_texture(
        &node,
        Some(&graphene::Rect::new(0.0, 0.0, w as f32, h as f32)),
    );
    if let Err(e) = tex.save_to_png(path) {
        eprintln!("Screenshot {path:?}: {e}");
    } else {
        println!("{}", path.display());
    }
}

pub fn run(
    app: &adw::Application,
    win: &Rc<MainWindow>,
    (dir, width, design, tabs): (PathBuf, i32, String, Vec<String>),
) {
    win.window.set_default_size(width, 900);
    let _ = std::fs::create_dir_all(&dir);
    let (app, win) = (app.clone(), win.clone());
    glib::timeout_add_local_once(Duration::from_millis(9000), move || {
        app.activate_action("theme", Some(&design.to_variant()));
        let mut seq: Vec<String> = if tabs.is_empty() {
            [
                "internet", "docsis", "lan", "wlan", "events", "usage", "system", "tools",
            ]
            .iter()
            .map(|s| s.to_string())
            .collect()
        } else {
            tabs
        };
        seq.reverse();
        fn step(app: adw::Application, win: Rc<MainWindow>, dir: PathBuf, mut seq: Vec<String>) {
            let Some(t) = seq.pop() else {
                app.quit();
                return;
            };
            // „dns“ = Reiter Internet, nach unten gescrollt
            let tab = if t == "dns" { "internet" } else { t.as_str() };
            if win.view.child_by_name(tab).is_some() {
                win.view.set_visible_child_name(tab);
            }
            if t == "lan" {
                win.p_lan.set_show_inactive(true);
            }
            if t == "dns" {
                // „Aus Sicht des Internets“ mit Beispieldaten zeigen, ohne die Einstellung zu speichern
                win.p_conn.set_external_enabled(true);
                win.p_conn.set_external(DemoBox::new().get_external().ok());
                let w2 = win.clone();
                glib::timeout_add_local_once(Duration::from_millis(300), move || {
                    w2.p_conn.scroll_to_addresses()
                });
            }
            if t == "tools" {
                // Demo-Ping auf die Box, damit der Reiter nicht leer ist
                win.p_tools.entry.set_text("fritz.box");
                win.p_tools.start();
            }
            // Dialoge zum Prüfen
            match t.as_str() {
                "about" => app.activate_action("about", None),
                "setup" => win.show_setup(None),
                "raw" => win.show_raw(),
                _ => {}
            }
            let wait = if t == "tools" { 2500 } else { 1200 };
            glib::timeout_add_local_once(Duration::from_millis(wait), move || {
                shot(&win.window, &dir.join(format!("{t}.png")));
                step(app, win, dir, seq);
            });
        }
        step(app, win, dir, seq);
    });
}
