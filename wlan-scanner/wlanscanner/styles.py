"""Design und App-Stile.

Alles läuft mit USER-Priorität (+1/+2), damit ein eigenes ~/.config/gtk-4.0/gtk.css
die Farben der App nicht überdeckt.
"""

from gi.repository import Adw, Gdk, Gtk

from . import theme

BASE_CSS = """
.net-table { background-color: @view_bg_color; }
columnview.net-table > header > button { background-image: none; background-color: transparent;
                                         font-weight: 700; padding: 4px 8px; }
columnview.net-table > header > button:hover { background-color: alpha(currentColor, 0.06); }
columnview.net-table > listview > row { padding: 0; }
columnview.net-table > listview > row > cell { padding: 3px 8px; }
columnview.net-table > listview > row:selected { background-image: none; background-color: alpha(@accent_bg_color, 0.30);
                                                 color: @window_fg_color; }
columnview.net-table > listview > row:selected:hover { background-color: alpha(@accent_bg_color, 0.38); }
.cell-ssid { font-weight: 700; }
.cell-hidden { font-style: italic; opacity: 0.7; }
.cell-mono { font-family: monospace; font-size: 0.92em; }
.cell-num { font-feature-settings: "tnum"; }
.cell-dim { opacity: 0.45; }
.sec-bad { color: @error_color; font-weight: 700; }
.sec-good { color: @success_color; }
.connected-icon { color: @accent_color; }
.filter-bar { padding: 6px 12px; }
button.toggle.band-chip { border-radius: 999px; padding: 2px 12px; font-weight: 700; background-image: none;
                          background-color: alpha(currentColor, 0.08); opacity: 0.6; }
button.toggle.band-chip:checked { background-color: alpha(@accent_bg_color, 0.35); color: @window_fg_color;
                                  opacity: 1; box-shadow: inset 0 0 0 2px @accent_bg_color; }
.status-bar { padding: 4px 12px; font-size: 0.88em; border-top: 1px solid alpha(currentColor, 0.12); }
.detail-pane { background-color: @window_bg_color; }
.detail-title { font-weight: 800; font-size: 1.35em; }
.detail-signal { font-weight: 800; font-size: 2.1em; font-feature-settings: "tnum"; }
.detail-box { padding: 16px; }
.chart-card { padding: 10px 12px 6px 12px; }
.chart-title { font-weight: 800; }
.tip-card { padding: 12px 16px; }
.tip-title { font-weight: 800; }
.tip-big { font-weight: 800; font-size: 1.5em; color: @accent_color; }
.hunt-value { font-weight: 900; font-size: 3.2em; font-feature-settings: "tnum"; }
.hunt-stats { font-feature-settings: "tnum"; }
.page-content { margin: 12px 12px 24px 12px; }
"""


class StyleLoader:
    def __init__(self, theme_name):
        display = Gdk.Display.get_default()
        self.theme_css = Gtk.CssProvider()
        self.base = Gtk.CssProvider()
        _load(self.base, BASE_CSS)
        for i, prov in enumerate((self.theme_css, self.base)):
            Gtk.StyleContext.add_provider_for_display(display, prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1 + i)
        self.listeners = []
        self.apply(theme_name)

    def apply(self, theme_name):
        name = theme.set_theme(theme_name)
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if theme.is_dark() else Adw.ColorScheme.FORCE_LIGHT
        )
        _load(self.theme_css, theme.css())
        for cb in self.listeners:
            cb()
        return name


def _load(provider, css):
    try:
        provider.load_from_string(css)  # GTK ≥ 4.12
    except AttributeError:
        provider.load_from_data(css.encode())


def hex_rgb(h, alpha=1.0):
    h = h.lstrip("#")
    return int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, alpha
