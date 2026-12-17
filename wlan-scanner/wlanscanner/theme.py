"""Designs Hell, Dunkel und Gruvbox – dieselben Paletten wie in FritzInfo, der LED-Steuerung, Keep-Notizen, Konverter und Abfahrten.

Die App setzt die libadwaita-Farbvariablen und erzwingt passend hell oder dunkel.
"""

THEMES = {"light": "Hell", "dark": "Dunkel", "gruvbox": "Gruvbox"}   # Reihenfolge im Menü
DEFAULT = "gruvbox"

PALETTES = {
    "gruvbox": {
        "dark": True,
        "bg": "#282828", "surface": "#32302f", "surface_2": "#3c3836",
        "text": "#ebdbb2", "text_strong": "#fbf1c7", "text_muted": "#a89984",
        "green": "#b8bb26", "green_bg": "#98971a", "on_green": "#282828",
        "star": "#fabd2f", "red": "#fb4934", "red_bg": "#cc241d",
        # Diagramme
        "warn": "#fe8019",   # Orange statt Gelb: neben dem Gruvbox-Grün klar unterscheidbar
        "down": "#b8bb26", "up": "#83a598", "orange": "#fabd2f", "purple": "#d3869b",
        "neutral": "#928374",
    },
    "dark": {
        "dark": True,
        "bg": "#222226", "surface": "#2e2e32", "surface_2": "#3a3a3e",
        "text": "#f2f2f2", "text_strong": "#ffffff", "text_muted": "#9b9ba0",
        "green": "#57e389", "green_bg": "#26a269", "on_green": "#ffffff",
        "star": "#f8e45c", "red": "#ff7b63", "red_bg": "#c01c28",
        "warn": "#f8e45c",
        "down": "#57e389", "up": "#62a0ea", "orange": "#ffa348", "purple": "#c061cb",
        "neutral": "#86868b",
    },
    "light": {
        "dark": False,
        "bg": "#f6f5f4", "surface": "#ffffff", "surface_2": "#deddda",
        "text": "#2e2e30", "text_strong": "#151517", "text_muted": "#6f6f74",
        "green": "#1f8f4e", "green_bg": "#26a269", "on_green": "#ffffff",
        "star": "#e5a50a", "red": "#c01c28", "red_bg": "#e01b24",
        "warn": "#e5a50a",
        "down": "#2ec27e", "up": "#3584e4", "orange": "#e66100", "purple": "#9141ac",
        "neutral": "#8e8e93",
    },
}

# Farben für die Netze in Tabelle und Diagrammen (gut unterscheidbar, je Design abgestimmt)
SERIES = {
    "gruvbox": ["#b8bb26", "#83a598", "#fabd2f", "#d3869b", "#fe8019", "#8ec07c",
                "#fb4934", "#458588", "#d79921", "#b16286", "#689d6a", "#ebdbb2"],
    "dark": ["#57e389", "#62a0ea", "#f8e45c", "#dc8add", "#ffa348", "#5bc8af",
             "#ff7b63", "#99c1f1", "#cdab8f", "#c061cb", "#8ff0a4", "#deddda"],
    "light": ["#26a269", "#1c71d8", "#c88800", "#9141ac", "#e66100", "#0f8b8d",
              "#c01c28", "#3d6fb4", "#865e3c", "#a347ba", "#2e7d32", "#5e5c64"],
}

current = DEFAULT


def palette():
    return PALETTES[current]


def series(i):
    s = SERIES[current]
    return s[i % len(s)]


def set_theme(name: str) -> str:
    global current
    current = name if name in PALETTES else DEFAULT
    return current


def is_dark() -> bool:
    return PALETTES[current]["dark"]


def _vars(p: dict) -> dict:
    shade = "rgba(0,0,0,0.25)" if p["dark"] else "rgba(0,0,0,0.07)"
    return {
        "window-bg-color": p["bg"], "window-fg-color": p["text"],
        "view-bg-color": p["bg"], "view-fg-color": p["text"],
        "headerbar-bg-color": p["bg"], "headerbar-fg-color": p["text"],
        "headerbar-backdrop-color": p["bg"], "headerbar-border-color": p["surface_2"],
        "headerbar-shade-color": shade,
        "card-bg-color": p["surface"], "card-fg-color": p["text"], "card-shade-color": shade,
        "popover-bg-color": p["surface"], "popover-fg-color": p["text"],
        "dialog-bg-color": p["surface"], "dialog-fg-color": p["text"],
        "sidebar-bg-color": p["bg"], "sidebar-fg-color": p["text"],
        "accent-bg-color": p["green_bg"], "accent-fg-color": p["on_green"],
        "accent-color": p["green"],
        "destructive-bg-color": p["red_bg"], "destructive-fg-color": "#ffffff",
        "destructive-color": p["red"],
        "success-color": p["green"], "star-color": p["star"], "warning-color": p["warn"], "error-color": p["red"],
    }


def _gtk_has_root() -> bool:
    try:
        from gi.repository import Gtk
        return (Gtk.get_major_version(), Gtk.get_minor_version()) >= (4, 16)
    except Exception:  # noqa: BLE001
        return True


def css() -> str:
    p = PALETTES[current]
    v = _vars(p)
    root = ""
    if _gtk_has_root():  # CSS-Variablen ab GTK 4.16 / libadwaita 1.6
        root = ":root {\n" + "".join(f"  --{k}: {val};\n" for k, val in v.items()) + "}\n"
    # ältere libadwaita-Versionen (< 1.6) verwenden noch benannte Farben
    named = "".join(f"@define-color {k.replace('-', '_')} {val};\n" for k, val in v.items())
    return named + root
