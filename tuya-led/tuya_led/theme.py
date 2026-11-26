"""Design „Licht als Material“: Gruvbox-Palette als libadwaita-Theme plus Bausteine.

Farbe erscheint nur dort, wo ein Gerät wirklich leuchtet – die Oberfläche selbst
bleibt in ruhigen, warmen Grautönen. Grün steht ausschließlich für „an“.
"""

# Palette
BG = "#282828"         # Grund
SURFACE = "#32302f"    # Flächen (Listen, Karten)
SURFACE_2 = "#3c3836"  # Trennlinien, Spuren
TEXT = "#ebdbb2"
TEXT_STRONG = "#fbf1c7"
TEXT_MUTED = "#a89984"
GREEN = "#b8bb26"      # Zustand „an“
GREEN_BG = "#98971a"   # Schalter-Spur „an“
STAR = "#fabd2f"       # Favorit

_VARS = {
    "window-bg-color": BG, "window-fg-color": TEXT,
    "view-bg-color": BG, "view-fg-color": TEXT,
    "headerbar-bg-color": BG, "headerbar-fg-color": TEXT,
    "headerbar-backdrop-color": BG, "headerbar-border-color": SURFACE_2,
    "headerbar-shade-color": "rgba(0,0,0,0.25)",
    "card-bg-color": SURFACE, "card-fg-color": TEXT, "card-shade-color": "rgba(0,0,0,0.2)",
    "popover-bg-color": SURFACE, "popover-fg-color": TEXT,
    "dialog-bg-color": SURFACE, "dialog-fg-color": TEXT,
    "sidebar-bg-color": BG, "sidebar-fg-color": TEXT,
    "accent-bg-color": GREEN_BG, "accent-fg-color": BG, "accent-color": GREEN,
    "destructive-bg-color": "#cc241d", "destructive-fg-color": TEXT_STRONG,
    "destructive-color": "#fb4934",
    "success-color": GREEN, "warning-color": STAR, "error-color": "#fb4934",
}


def _palette_css() -> str:
    root = ":root {\n" + "".join(f"  --{k}: {v};\n" for k, v in _VARS.items()) + "}\n"
    # ältere libadwaita-Versionen verwenden noch benannte Farben
    named = "".join(f"@define-color {k.replace('-', '_')} {v};\n" for k, v in _VARS.items())
    return named + root


COMPONENTS = f"""
.muted {{ color: {TEXT_MUTED}; }}
.caption-heading {{ font-weight: 600; font-size: 0.93em; color: {TEXT_MUTED}; }}
.section-icon {{ color: {TEXT_MUTED}; }}

/* Favoriten-Kacheln */
flowboxchild.fav-child {{ padding: 0; border-radius: 20px; background: none; }}
flowboxchild.fav-child:hover {{ background: none; }}
flowboxchild.fav-child:focus-visible {{ outline: 2px solid {GREEN}; outline-offset: 2px; }}
.tile-name {{ font-weight: 600; color: {TEXT_STRONG}; }}
.tile-detail {{ font-size: 0.93em; color: #d5c4a1; font-feature-settings: "tnum"; }}
.tile-detail.off {{ color: {TEXT_MUTED}; }}
.tile-icon.light-on {{ color: {TEXT_STRONG}; }}
.tile-icon.plug-on {{ color: {GREEN}; }}
.tile-icon.off {{ color: #928374; }}
.hint-tile {{ border: 1.5px dashed #504945; border-radius: 20px; color: {TEXT_MUTED}; padding: 16px; }}

/* Gruppen-Schnellschalter */
.group-chip {{ border-radius: 999px; min-height: 38px; padding: 0 14px 0 12px;
               background: {SURFACE}; border: 1px solid {SURFACE_2}; box-shadow: none; }}
.group-chip:hover {{ background: #3a3735; }}
.group-chip.on {{ background: alpha({GREEN}, 0.12); border-color: alpha({GREEN}, 0.45); }}
.chip-dot {{ min-width: 8px; min-height: 8px; border-radius: 999px; background: #665c54; }}
.group-chip.on .chip-dot {{ background: {GREEN}; }}

/* Lampenseite */
.disc-value {{ font-size: 54px; font-weight: 300; letter-spacing: -1px;
               font-feature-settings: "tnum"; color: {TEXT_STRONG}; }}
.disc-label {{ color: #d5c4a1; }}
scale.big-scale > trough {{ min-height: 12px; border-radius: 999px; background-color: #504945; }}
scale.big-scale > trough > highlight {{ border-radius: 999px; }}
scale.hue-scale > trough {{ background-image: linear-gradient(to right,#f00,#ff0,#0f0,#0ff,#00f,#f0f,#f00); }}
scale.temp-scale > trough {{ background-image: linear-gradient(to right,#ffaa5a,#fff0e0,#c8deff); }}
/* Farbregler: links vom Knopf bleibt der Verlauf sichtbar (keine Akzent-Füllung) */
scale.hue-scale > trough > highlight, scale.temp-scale > trough > highlight,
scale.sat-scale > trough > highlight {{ background-color: transparent; background-image: none;
                                         box-shadow: none; border-color: transparent; }}
scale.big-scale > trough > slider {{ min-width: 24px; min-height: 24px; margin: -6px;
                                     background: {TEXT_STRONG}; border: 3px solid {BG};
                                     box-shadow: 0 1px 4px rgba(0,0,0,0.5); }}
.hex-entry {{ font-family: monospace; font-feature-settings: "tnum"; }}
.segmented {{ background: {BG}; border-radius: 10px; padding: 3px; }}
.segmented button {{ border-radius: 8px; min-height: 32px; padding: 0 14px; background: transparent;
                     box-shadow: none; color: #d5c4a1; }}
.segmented button:checked {{ background: #504945; color: {TEXT_STRONG}; }}
.preset {{ padding: 0; background: none; box-shadow: none; border-radius: 12px; }}
.preset-label {{ font-size: 0.85em; color: {TEXT_MUTED}; }}
.preset-label.selected {{ color: {TEXT_STRONG}; }}
.mood {{ border-radius: 14px; background: {SURFACE}; min-height: 60px; padding: 0 14px;
         border: 1px solid transparent; box-shadow: none; }}
.mood:hover {{ background: #3a3735; }}
.mood.selected {{ border-color: alpha({TEXT}, 0.55); }}
.quick {{ border-radius: 10px; min-height: 40px; background: {SURFACE_2}; border: 1px solid transparent; }}
.quick.selected {{ border-color: alpha({TEXT}, 0.5); }}
.panel {{ background: {SURFACE}; border-radius: 14px; padding: 16px 14px; }}
.remember {{ border: 1.5px dashed #665c54; border-radius: 999px; background: transparent;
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
    return _palette_css() + COMPONENTS
