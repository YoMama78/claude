//! Designs Hell, Dunkel und Gruvbox – dieselben Paletten wie in FritzInfo und der LED-Steuerung.
//!
//! Die App setzt die libadwaita-Farbvariablen und erzwingt passend hell oder dunkel.
//! Diagramme holen ihre Farben über rgb() aus dem aktiven Design; Farben werden als
//! Schlüssel ("down", "up", "green" …) übergeben, damit ein Designwechsel sofort wirkt.

use std::sync::atomic::{AtomicUsize, Ordering};

/// Reihenfolge im Menü
pub const THEMES: &[(&str, &str)] = &[
    ("light", "Hell"),
    ("dark", "Dunkel"),
    ("gruvbox", "Gruvbox"),
];

pub struct Palette {
    pub dark: bool,
    pub colors: &'static [(&'static str, &'static str)],
}

const GRUVBOX: Palette = Palette {
    dark: true,
    colors: &[
        ("bg", "#282828"),
        ("surface", "#32302f"),
        ("surface_2", "#3c3836"),
        ("text", "#ebdbb2"),
        ("text_strong", "#fbf1c7"),
        ("text_muted", "#a89984"),
        ("green", "#b8bb26"),
        ("green_bg", "#98971a"),
        ("on_green", "#282828"),
        ("star", "#fabd2f"),
        ("red", "#fb4934"),
        ("red_bg", "#cc241d"),
        // Orange statt Gelb: neben dem Gruvbox-Grün klar unterscheidbar
        ("warn", "#fe8019"),
        ("down", "#b8bb26"),
        ("up", "#83a598"),
        ("orange", "#fabd2f"),
        ("purple", "#d3869b"),
        ("neutral", "#928374"),
    ],
};

const DARK: Palette = Palette {
    dark: true,
    colors: &[
        ("bg", "#222226"),
        ("surface", "#2e2e32"),
        ("surface_2", "#3a3a3e"),
        ("text", "#f2f2f2"),
        ("text_strong", "#ffffff"),
        ("text_muted", "#9b9ba0"),
        ("green", "#57e389"),
        ("green_bg", "#26a269"),
        ("on_green", "#ffffff"),
        ("star", "#f8e45c"),
        ("red", "#ff7b63"),
        ("red_bg", "#c01c28"),
        ("warn", "#f8e45c"),
        ("down", "#57e389"),
        ("up", "#62a0ea"),
        ("orange", "#ffa348"),
        ("purple", "#c061cb"),
        ("neutral", "#86868b"),
    ],
};

const LIGHT: Palette = Palette {
    dark: false,
    colors: &[
        ("bg", "#f6f5f4"),
        ("surface", "#ffffff"),
        ("surface_2", "#deddda"),
        ("text", "#2e2e30"),
        ("text_strong", "#151517"),
        ("text_muted", "#6f6f74"),
        ("green", "#1f8f4e"),
        ("green_bg", "#26a269"),
        ("on_green", "#ffffff"),
        ("star", "#e5a50a"),
        ("red", "#c01c28"),
        ("red_bg", "#e01b24"),
        ("warn", "#e5a50a"),
        ("down", "#2ec27e"),
        ("up", "#3584e4"),
        ("orange", "#e66100"),
        ("purple", "#9141ac"),
        ("neutral", "#8e8e93"),
    ],
};

static CURRENT: AtomicUsize = AtomicUsize::new(2);

fn palette_of(i: usize) -> &'static Palette {
    match i {
        0 => &LIGHT,
        1 => &DARK,
        _ => &GRUVBOX,
    }
}

pub fn set_theme(name: &str) -> &'static str {
    let i = THEMES.iter().position(|(k, _)| *k == name).unwrap_or(2);
    CURRENT.store(i, Ordering::Relaxed);
    THEMES[i].0
}

fn palette() -> &'static Palette {
    palette_of(CURRENT.load(Ordering::Relaxed))
}

pub fn is_dark() -> bool {
    palette().dark
}

pub fn color(key: &str) -> &'static str {
    palette()
        .colors
        .iter()
        .find(|(k, _)| *k == key)
        .map(|(_, v)| *v)
        .unwrap_or("#808080")
}

/// Schlüssel der Palette oder „#rrggbb“ -> (r, g, b) im Bereich 0…1
pub fn rgb(key: &str) -> (f64, f64, f64) {
    let h = if key.starts_with('#') {
        key
    } else {
        color(key)
    };
    let h = h.trim_start_matches('#');
    let c = |i: usize| {
        u8::from_str_radix(h.get(i..i + 2).unwrap_or("80"), 16).unwrap_or(128) as f64 / 255.0
    };
    (c(0), c(2), c(4))
}

fn vars() -> Vec<(&'static str, String)> {
    let c = |k: &str| color(k).to_string();
    let shade = if is_dark() {
        "rgba(0,0,0,0.25)"
    } else {
        "rgba(0,0,0,0.07)"
    }
    .to_string();
    vec![
        ("window-bg-color", c("bg")),
        ("window-fg-color", c("text")),
        ("view-bg-color", c("bg")),
        ("view-fg-color", c("text")),
        ("headerbar-bg-color", c("bg")),
        ("headerbar-fg-color", c("text")),
        ("headerbar-backdrop-color", c("bg")),
        ("headerbar-border-color", c("surface_2")),
        ("headerbar-shade-color", shade.clone()),
        ("card-bg-color", c("surface")),
        ("card-fg-color", c("text")),
        ("card-shade-color", shade),
        ("popover-bg-color", c("surface")),
        ("popover-fg-color", c("text")),
        ("dialog-bg-color", c("surface")),
        ("dialog-fg-color", c("text")),
        ("sidebar-bg-color", c("bg")),
        ("sidebar-fg-color", c("text")),
        ("accent-bg-color", c("green_bg")),
        ("accent-fg-color", c("on_green")),
        ("accent-color", c("green")),
        ("destructive-bg-color", c("red_bg")),
        ("destructive-fg-color", "#ffffff".into()),
        ("destructive-color", c("red")),
        ("success-color", c("green")),
        ("warning-color", c("warn")),
        ("error-color", c("red")),
    ]
}

fn gtk_has_root() -> bool {
    (gtk::major_version(), gtk::minor_version()) >= (4, 16)
}

pub fn css() -> String {
    let v = vars();
    // ältere libadwaita-Versionen (< 1.6) verwenden noch benannte Farben
    let mut out: String = v
        .iter()
        .map(|(k, val)| format!("@define-color {} {val};\n", k.replace('-', "_")))
        .collect();
    if gtk_has_root() {
        // CSS-Variablen ab GTK 4.16 / libadwaita 1.6
        out.push_str(":root {\n");
        for (k, val) in &v {
            out.push_str(&format!("  --{k}: {val};\n"));
        }
        out.push_str("}\n");
    }
    out.push_str(&format!(
        "\nimage.success, label.success {{ color: {g}; }}\n\
         image.warning, label.warning {{ color: {w}; }}\n\
         image.error, label.error {{ color: {r}; }}\n\
         levelbar > trough > block.filled {{ background-color: {gb}; background-image: none; }}\n\
         levelbar.warning > trough > block.filled {{ background-color: {w}; background-image: none; }}\n\
         levelbar.error > trough > block.filled {{ background-color: {rb}; background-image: none; }}\n",
        g = color("green"), w = color("warn"), r = color("red"), gb = color("green_bg"), rb = color("red_bg"),
    ));
    out
}
