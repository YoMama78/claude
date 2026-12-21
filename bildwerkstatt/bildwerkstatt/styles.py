"""Design und App-Stile.

Alles läuft mit USER-Priorität (+1/+2), damit ein eigenes ~/.config/gtk-4.0/gtk.css
die Farben der App nicht überdeckt.
"""

from gi.repository import Adw, Gdk, Gtk

from . import theme

BASE_CSS = """
button.choice:checked { background-color: @accent_bg_color; background-image: none; color: @accent_fg_color; }
.canvas:focus-visible { outline: 2px solid @accent_color; outline-offset: -2px; }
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
