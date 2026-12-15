"""Design und App-Stile.

Alles läuft mit USER-Priorität (+1/+2), damit ein eigenes ~/.config/gtk-4.0/gtk.css
die Farben der App nicht überdeckt.
"""

from gi.repository import Adw, Gdk, Gtk

from . import theme

BASE_CSS = """
.file-list { margin: 18px 12px 24px 12px; }
.file-row progressbar { min-width: 140px; }
.file-row progressbar trough { min-height: 6px; border-radius: 3px; background-image: none;
                               background-color: alpha(currentColor, 0.15); }
.file-row progressbar progress { min-height: 6px; border-radius: 3px; background-image: none;
                                 background-color: @accent_bg_color; }
.file-row .kind-badge { font-size: 0.8em; font-weight: 700; padding: 2px 7px; border-radius: 6px;
                        background-color: alpha(currentColor, 0.10); background-image: none; }
.file-row.state-done .kind-badge { background-color: @accent_bg_color; color: @accent_fg_color; }
.file-row.state-fail .kind-badge { background-color: @destructive_bg_color; color: @destructive_fg_color; }
.file-row.state-done image.state-icon { color: @success_color; }
.file-row.state-fail image.state-icon { color: @error_color; }
.file-row.state-fail .subtitle { color: @error_color; opacity: 1; }
.file-row.state-run .subtitle { color: @accent_color; opacity: 1; }
.target-chip { font-weight: 700; padding: 2px 10px; border-radius: 999px; background-image: none;
               background-color: alpha(@accent_bg_color, 0.25); color: @window_fg_color; }
.summary { opacity: 0.8; }
.missing .subtitle { color: @warning_color; opacity: 1; }
.tool-ok { color: @success_color; }
.tool-missing { color: @error_color; }
.install-hint { font-family: monospace; font-size: 0.9em; padding: 10px 12px; border-radius: 8px;
                background-color: alpha(currentColor, 0.07); background-image: none; }
.drop-hint statuspage > scrolledwindow > viewport > box > image { color: @accent_color; opacity: 0.85; }
"""


class StyleLoader:
    def __init__(self, theme_name):
        display = Gdk.Display.get_default()
        self.theme_css = Gtk.CssProvider()
        self.base = Gtk.CssProvider()
        _load(self.base, BASE_CSS)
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
