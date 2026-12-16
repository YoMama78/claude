"""Design und App-Stile.

Alles läuft mit USER-Priorität (+1/+2), damit ein eigenes ~/.config/gtk-4.0/gtk.css
die Farben der App nicht überdeckt. Linienfarben angelehnt an den BVG- bzw. S-Bahn-Liniennetzplan.
"""

import re

from gi.repository import Adw, Gdk, Gtk

from . import theme

# (Hintergrund, Schrift)
LINE_COLORS = {
    "u1": ("#7dad4c", "#ffffff"), "u12": ("#7dad4c", "#ffffff"), "u2": ("#da421e", "#ffffff"),
    "u3": ("#16683d", "#ffffff"), "u4": ("#f0d722", "#1d1d1d"), "u5": ("#7e5330", "#ffffff"),
    "u6": ("#8c6dab", "#ffffff"), "u7": ("#528dba", "#ffffff"), "u8": ("#224f86", "#ffffff"),
    "u9": ("#f3791d", "#ffffff"),
    "s1": ("#dc6ba6", "#ffffff"), "s2": ("#107d3f", "#ffffff"), "s25": ("#107d3f", "#ffffff"),
    "s26": ("#107d3f", "#ffffff"), "s3": ("#0066ad", "#ffffff"), "s41": ("#a23b1e", "#ffffff"),
    "s42": ("#c26a36", "#ffffff"), "s45": ("#c38737", "#ffffff"), "s46": ("#c38737", "#ffffff"),
    "s47": ("#c38737", "#ffffff"), "s5": ("#eb7405", "#ffffff"), "s7": ("#816da6", "#ffffff"),
    "s75": ("#816da6", "#ffffff"), "s8": ("#66aa22", "#ffffff"), "s85": ("#66aa22", "#ffffff"),
    "s9": ("#992746", "#ffffff"),
}
PRODUCT_COLORS = {
    "suburban": ("#008d4f", "#ffffff"), "subway": ("#115d91", "#ffffff"), "tram": ("#be1414", "#ffffff"),
    "bus": ("#a5027d", "#ffffff"), "ferry": ("#0080ba", "#ffffff"), "regional": ("#e30613", "#ffffff"),
    "express": ("#646973", "#ffffff"),
}
NIGHT = ("#1f2d3d", "#ffd54a")
SHAPES = {"suburban": "999px", "subway": "3px", "tram": "4px", "bus": "4px", "ferry": "999px",
          "regional": "4px", "express": "4px"}

BASE_CSS = """
.page-content { margin: 12px 12px 24px 12px; }
.fav-card { padding: 0; }
.fav-card .fav-head { padding: 10px 6px 6px 14px; }
.fav-card .fav-title { font-weight: 800; font-size: 1.08em; }
.fav-card .fav-sub { font-size: 0.85em; }
.fav-card .dep-list { padding: 0 4px 8px 4px; }
.fav-card .fav-status { padding: 10px 14px 14px 14px; }
.dep-row { padding: 7px 10px; border-radius: 8px; }
.dep-row.dep-cancelled .dep-dir { text-decoration: line-through; opacity: 0.7; }
.dep-dir { font-weight: 600; }
.dep-meta { font-size: 0.85em; }
.dep-mins { font-weight: 800; font-size: 1.15em; font-feature-settings: "tnum"; }
.dep-mins.now { color: @accent_color; }
.dep-clock { font-size: 0.85em; font-feature-settings: "tnum"; }
.dep-late { color: @error_color; font-weight: 700; }
.dep-ontime { color: @success_color; font-weight: 700; }
.dep-cancel-label { color: @error_color; font-weight: 800; }
.dep-warn { color: @warning_color; }
.line-badge { font-weight: 800; font-size: 0.92em; min-width: 40px; min-height: 22px; padding: 1px 6px;
              background-image: none; }
.stop-products .line-badge { min-width: 22px; font-size: 0.78em; min-height: 18px; padding: 0 5px; }
.result-row .stop-name { font-weight: 600; }
.filter-bar { margin: 4px 0 6px 0; }
.filter-bar > flowboxchild { padding: 0; background-image: none; background-color: transparent; }
button.toggle.filter-chip { border-radius: 999px; padding: 3px 12px 3px 5px; font-weight: 700;
                            background-image: none; background-color: alpha(currentColor, 0.08); opacity: 0.6; }
button.toggle.filter-chip:checked { background-color: alpha(@accent_bg_color, 0.35); color: @window_fg_color;
                                    opacity: 1; box-shadow: inset 0 0 0 2px @accent_bg_color; }
/* In den runden Filterknöpfen sind auch die Linienkästchen rund, sonst ragen die Ecken über den Rand */
button.toggle.filter-chip label.line-badge { border-radius: 999px; }
button.toggle.fav-star { background-image: none; background-color: transparent; }
button.toggle.fav-star:hover { background-color: alpha(currentColor, 0.08); }
button.toggle.fav-star:checked { color: @star_color; background-color: transparent; }
button.toggle.fav-star:checked:hover { background-color: alpha(currentColor, 0.08); }
flowbox.fav-grid > flowboxchild { padding: 0; background-image: none; background-color: transparent; }
.updated { font-size: 0.85em; }
banner.stoer-banner > revealer > widget { background-image: none; background-color: alpha(@warning_color, 0.22);
                                         color: @window_fg_color; }
banner.stoer-banner > revealer > widget > label { font-weight: 700; }
banner.stoer-banner button { background-image: none; background-color: alpha(currentColor, 0.12);
                             color: @window_fg_color; }
banner.stoer-banner button:hover { background-color: alpha(currentColor, 0.2); }
.stoer-card { padding: 14px 16px; }
.stoer-title { font-weight: 800; }
.stoer-lines > flowboxchild { padding: 0; background-image: none; background-color: transparent; }
.stoer-lines .line-badge { min-width: 36px; }
.big-search { min-height: 40px; font-size: 1.05em; }
"""


def _key(name):
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def badge_classes(line, product):
    """CSS-Klassen für ein Linien-Kästchen."""
    k = _key(line)
    cls = ["line-badge", f"p-{product or 'other'}"]
    if k in LINE_COLORS:
        cls.append(f"l-{k}")
    elif k.startswith("n") and product in ("bus", "subway", "tram"):
        cls.append("night")
    return cls


def _line_css():
    out = []
    for prod, (bg, fg) in PRODUCT_COLORS.items():
        radius = SHAPES.get(prod, "4px")
        out.append(f"label.line-badge.p-{prod} {{ background-color: {bg}; color: {fg}; border-radius: {radius}; }}")
    out.append("label.line-badge.p-other { background-color: #7c7c7c; color: #ffffff; border-radius: 4px; }")
    for k, (bg, fg) in LINE_COLORS.items():
        out.append(f"label.line-badge.l-{k} {{ background-color: {bg}; color: {fg}; }}")
    out.append(f"label.line-badge.night {{ background-color: {NIGHT[0]}; color: {NIGHT[1]}; }}")
    return "\n".join(out)


class StyleLoader:
    def __init__(self, theme_name):
        display = Gdk.Display.get_default()
        self.theme_css = Gtk.CssProvider()
        self.base = Gtk.CssProvider()
        _load(self.base, BASE_CSS + "\n" + _line_css())
        for i, prov in enumerate((self.theme_css, self.base)):
            Gtk.StyleContext.add_provider_for_display(display, prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1 + i)
        self.apply(theme_name)

    def apply(self, theme_name):
        name = theme.set_theme(theme_name)
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if theme.is_dark() else Adw.ColorScheme.FORCE_LIGHT
        )
        _load(self.theme_css, theme.css())
        return name


def _load(provider, css):
    try:
        provider.load_from_string(css)  # GTK ≥ 4.12
    except AttributeError:
        provider.load_from_data(css.encode())
