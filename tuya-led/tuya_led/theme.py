"""Design „Licht als Material“ als libadwaita-Theme plus Bausteine – in drei Varianten.

Farbe erscheint nur dort, wo ein Gerät wirklich leuchtet – die Oberfläche selbst
bleibt in ruhigen Tönen. Grün steht ausschließlich für „an“.

Themes: „gruvbox“ (warme Gruvbox-Töne, Standard), „dark“ (neutrales Dunkel wie GNOME)
und „light“ (hell wie GNOME). Gezeichnete Bausteine (widgets.py) holen ihre Farben über
color()/rgb() aus dem aktiven Theme.
"""

THEMES = {"light": "Hell", "dark": "Dunkel", "gruvbox": "Gruvbox"}   # Reihenfolge im Menü
DEFAULT = "gruvbox"

PALETTES = {
    "gruvbox": {
        "dark": True,
        "bg": "#282828", "surface": "#32302f", "surface_2": "#3c3836", "hover": "#3a3735",
        "text": "#ebdbb2", "text_strong": "#fbf1c7", "text_soft": "#d5c4a1",
        "text_muted": "#a89984", "icon_off": "#928374",
        "green": "#b8bb26", "green_bg": "#98971a", "on_green": "#282828",
        "star": "#fabd2f", "red": "#fb4934", "red_bg": "#cc241d",
        "track": "#504945", "track_dim": "#665c54",
        "knob": "#fbf1c7", "knob_border": "#282828",
        "tile": "#2f2d2c", "tile_lit": "#33302e", "ink": "#ebdbb2",
        "recess": "#262423", "hole": "#1d2021",
    },
    "dark": {
        "dark": True,
        "bg": "#222226", "surface": "#2e2e32", "surface_2": "#3a3a3e", "hover": "#38383c",
        "text": "#f2f2f2", "text_strong": "#ffffff", "text_soft": "#d0d0d2",
        "text_muted": "#9b9ba0", "icon_off": "#86868b",
        "green": "#57e389", "green_bg": "#26a269", "on_green": "#ffffff",
        "star": "#f8e45c", "red": "#ff7b63", "red_bg": "#c01c28",
        "track": "#48484d", "track_dim": "#5e5e63",
        "knob": "#ffffff", "knob_border": "#222226",
        "tile": "#2a2a2e", "tile_lit": "#2e2e33", "ink": "#ffffff",
        "recess": "#1c1c1f", "hole": "#121214",
    },
    "light": {
        "dark": False,
        "bg": "#f6f5f4", "surface": "#ffffff", "surface_2": "#deddda", "hover": "#efeeec",
        "text": "#2e2e30", "text_strong": "#151517", "text_soft": "#4a4a4e",
        "text_muted": "#6f6f74", "icon_off": "#8e8e93",
        "green": "#1f8f4e", "green_bg": "#26a269", "on_green": "#ffffff",
        "star": "#e5a50a", "red": "#c01c28", "red_bg": "#e01b24",
        "track": "#d5d4d1", "track_dim": "#b9b8b5",
        "knob": "#ffffff", "knob_border": "#9a9996",
        "tile": "#ffffff", "tile_lit": "#ffffff", "ink": "#3d3846",
        "recess": "#e6e5e3", "hole": "#b0afac",
    },
}

current = DEFAULT


def set_theme(name: str) -> str:
    global current
    current = name if name in PALETTES else DEFAULT
    return current


def is_dark() -> bool:
    return PALETTES[current]["dark"]


def color(key: str) -> str:
    return PALETTES[current][key]


def rgb(key: str) -> tuple[float, float, float]:
    h = color(key).lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def display_rgb(c: tuple) -> tuple:
    """Lichtfarbe für die Anzeige: Im hellen Theme werden sehr helle Farben (Weißlicht)
    abgedunkelt, damit Ring, Regler und Leuchten auf hellem Grund sichtbar bleiben."""
    if is_dark():
        return tuple(c)
    lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    k = min(1.0, 0.62 / lum) if lum > 0 else 1.0
    return tuple(x * k for x in c)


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
        "success-color": p["green"], "warning-color": p["star"], "error-color": p["red"],
    }


def _palette_css(p: dict) -> str:
    v = _vars(p)
    root = ":root {\n" + "".join(f"  --{k}: {val};\n" for k, val in v.items()) + "}\n"
    # ältere libadwaita-Versionen verwenden noch benannte Farben
    named = "".join(f"@define-color {k.replace('-', '_')} {val};\n" for k, val in v.items())
    return named + root


def _components(p: dict) -> str:
    BG, SURFACE, SURFACE_2 = p["bg"], p["surface"], p["surface_2"]
    TEXT, TEXT_STRONG, TEXT_MUTED = p["text"], p["text_strong"], p["text_muted"]
    GREEN, STAR = p["green"], p["star"]
    return f"""
.muted {{ color: {TEXT_MUTED}; }}
.caption-heading {{ font-weight: 600; font-size: 0.93em; color: {TEXT_MUTED}; }}
.section-icon {{ color: {TEXT_MUTED}; }}

/* Favoriten-Kacheln */
flowboxchild.fav-child {{ padding: 0; border-radius: 20px; background: none; }}
flowboxchild.fav-child:hover {{ background: none; }}
flowboxchild.fav-child:focus-visible {{ outline: 2px solid {GREEN}; outline-offset: 2px; }}
.tile-name {{ font-weight: 600; color: {TEXT_STRONG}; }}
.tile-detail {{ font-size: 0.93em; color: {p['text_soft']}; font-feature-settings: "tnum"; }}
.tile-detail.off {{ color: {TEXT_MUTED}; }}
.tile-icon.light-on {{ color: {TEXT_STRONG}; }}
.tile-icon.plug-on {{ color: {GREEN}; }}
.tile-icon.off {{ color: {p['icon_off']}; }}
.hint-tile {{ border: 1.5px dashed {p['track']}; border-radius: 20px; color: {TEXT_MUTED}; padding: 16px; }}

/* Gruppen-Schnellschalter */
.group-chip {{ border-radius: 999px; min-height: 38px; padding: 0 14px 0 12px;
               background: {SURFACE}; border: 1px solid {SURFACE_2}; box-shadow: none; }}
.group-chip:hover {{ background: {p['hover']}; }}
.group-chip.on {{ background: alpha({GREEN}, 0.12); border-color: alpha({GREEN}, 0.45); }}
.chip-dot {{ min-width: 8px; min-height: 8px; border-radius: 999px; background: {p['track_dim']}; }}
.group-chip.on .chip-dot {{ background: {GREEN}; }}

/* Lampenseite */
.disc-value {{ font-size: 54px; font-weight: 300; letter-spacing: -1px;
               font-feature-settings: "tnum"; color: {TEXT_STRONG}; }}
.disc-label {{ color: {p['text_soft']}; }}
scale.big-scale > trough {{ min-height: 12px; border-radius: 999px; background-color: {p['track']}; }}
scale.big-scale > trough > highlight {{ border-radius: 999px; }}
scale.hue-scale > trough {{ background-image: linear-gradient(to right,#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00); }}
scale.temp-scale > trough {{ background-image: linear-gradient(to right,#ffaa5a,#fff0e0,#c8deff); }}
/* Farbregler: links vom Knopf bleibt der Verlauf sichtbar (keine Akzent-Füllung) */
scale.hue-scale > trough > highlight, scale.temp-scale > trough > highlight,
scale.sat-scale > trough > highlight {{ background-color: transparent; background-image: none;
                                         box-shadow: none; border-color: transparent; }}
scale.big-scale > trough > slider {{ min-width: 24px; min-height: 24px; margin: -6px;
                                     background: {p['knob']}; border: 3px solid {p['knob_border']};
                                     box-shadow: 0 1px 4px rgba(0,0,0,0.5); }}
.hex-entry {{ font-family: monospace; font-feature-settings: "tnum"; }}
.segmented {{ background: {BG}; border-radius: 10px; padding: 3px; }}
.segmented button {{ border-radius: 8px; min-height: 32px; padding: 0 14px; background: transparent;
                     box-shadow: none; color: {p['text_soft']}; }}
.segmented button:checked {{ background: {p['track']}; color: {TEXT_STRONG}; }}
.preset {{ padding: 0; background: none; box-shadow: none; border-radius: 12px; }}
.preset-label {{ font-size: 0.85em; color: {TEXT_MUTED}; }}
.preset-label.selected {{ color: {TEXT_STRONG}; }}
.mood {{ border-radius: 14px; background: {SURFACE}; min-height: 60px; padding: 0 14px;
         border: 1px solid transparent; box-shadow: none; }}
.mood:hover {{ background: {p['hover']}; }}
.mood.selected {{ border-color: alpha({TEXT}, 0.55); }}
.quick {{ border-radius: 10px; min-height: 40px; background: {SURFACE_2}; border: 1px solid transparent; }}
.quick.selected {{ border-color: alpha({TEXT}, 0.5); }}
.panel {{ background: {SURFACE}; border-radius: 14px; padding: 16px 14px; }}
.remember {{ border: 1.5px dashed {p['track_dim']}; border-radius: 999px; background: transparent;
             box-shadow: none; min-height: 34px; padding: 0 12px 0 10px; }}
.saved-colour {{ padding: 0; min-width: 34px; min-height: 34px; border-radius: 999px; background: none; }}
.fav-star.starred {{ color: {STAR}; }}

/* Steckdosen */
.strip-body {{ background: {SURFACE}; border: 1px solid {SURFACE_2}; border-radius: 26px;
               padding: 18px 14px 14px; }}
.socket-btn {{ background: none; box-shadow: none; padding: 0 0 4px 0; border-radius: 16px; }}
.socket-name {{ font-weight: 600; color: {TEXT_STRONG}; }}
.socket-state {{ font-size: 0.85em; color: {TEXT_MUTED}; }}
.socket-state.on {{ color: {GREEN}; }}
.stat {{ background: {SURFACE}; border-radius: 14px; padding: 14px 16px; }}
.camera-video {{ background: #000; }}
.stat-value {{ font-size: 26px; font-weight: 300; font-feature-settings: "tnum"; color: {TEXT_STRONG}; }}
"""


def css() -> str:
    p = PALETTES[current]
    return _palette_css(p) + _components(p)
