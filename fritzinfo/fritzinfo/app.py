"""Anwendungsstart."""

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import APP_ID, VERSION, config, theme  # noqa: E402

ICON_DIR = Path(__file__).resolve().parent / "icons"


class FritzInfoApp(Adw.Application):
    def __init__(self, demo=False):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.demo = demo
        self.connect("startup", self._on_startup)

    def _on_startup(self, _app):
        display = Gdk.Display.get_default()
        Gtk.IconTheme.get_for_display(display).add_search_path(str(ICON_DIR))
        # Design: Gruvbox (Standard), Dunkel oder Hell – wie in der LED-Steuerung.
        # Über USER-Priorität, damit ein eigenes ~/.config/gtk-4.0/gtk.css nicht dazwischenfunkt.
        name = theme.set_theme(config.load().get("theme", theme.DEFAULT))
        self._apply_scheme()
        self._css = Gtk.CssProvider()
        self._load_css()
        Gtk.StyleContext.add_provider_for_display(display, self._css,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        act = Gio.SimpleAction.new_stateful("theme", GLib.VariantType.new("s"),
                                            GLib.Variant("s", name))
        act.connect("change-state", self._on_theme)
        self.add_action(act)
        for name, accels, cb in (
            ("about", [], self._about),
            ("quit", ["<Ctrl>q"], lambda *_: self.quit()),
        ):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", cb)
            self.add_action(act)
            if accels:
                self.set_accels_for_action(f"app.{name}", accels)
        self.set_accels_for_action("win.refresh", ["F5", "<Ctrl>r"])
        self.set_accels_for_action("window.close", ["<Ctrl>w"])

    def _load_css(self):
        text = theme.css()
        if hasattr(self._css, "load_from_string"):
            self._css.load_from_string(text)
        else:
            self._css.load_from_data(text.encode())

    @staticmethod
    def _apply_scheme():
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if theme.is_dark() else Adw.ColorScheme.FORCE_LIGHT)

    def _on_theme(self, action, value):
        name = theme.set_theme(value.get_string())
        action.set_state(GLib.Variant("s", name))
        config.save_setting("theme", name)
        self._apply_scheme()
        self._load_css()

        def redraw(widget):  # Diagramme mit den neuen Farben neu zeichnen
            if isinstance(widget, Gtk.DrawingArea):
                widget.queue_draw()
            child = widget.get_first_child()
            while child is not None:
                redraw(child)
                child = child.get_next_sibling()
        for win in self.get_windows():
            redraw(win)

    def do_activate(self):
        win = self.get_active_window()
        if not win:
            from .window import MainWindow
            win = MainWindow(self, demo=self.demo)
        win.present()

    def _about(self, *_):
        about = Adw.AboutDialog(
            application_name="FritzInfo", application_icon=APP_ID, version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", "https://github.com/YoMama78/claude/tree/main/fritzinfo")
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self.get_active_window())


ABOUT_DETAILS = (
    "FritzInfo liest alles Wichtige aus der FRITZ!Box und zeigt es übersichtlich in Reitern – "
    "optimiert für Kabelanschlüsse mit DOCSIS.\n\n"
    "Internet: Verbindungsstatus, Geschwindigkeit, IPv4 und IPv6, DNS-Server samt DNS over TLS und "
    "Live-Durchsatz. DOCSIS: alle Down- und Upstream-Kanäle mit Pegeln, MSE/MER und farbiger "
    "Bewertung nach Richtwerten. Dazu alle LAN- und WLAN-Geräte, das Ereignisprotokoll mit Filter und "
    "Suche, der Onlinezähler sowie CPU-Temperatur, Arbeitsspeicher und Speicherbelegung.\n\n"
    "Die Daten kommen über TR-064 und die Weboberfläche der Box. Die App braucht nur Python und "
    "GTK, keine Zusatzpakete.\n\n"
    "FRITZ!Box ist eine Marke der FRITZ! GmbH; FritzInfo ist ein unabhängiges Projekt.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    demo = "--demo" in argv
    argv = [a for a in argv if a != "--demo"]
    return FritzInfoApp(demo=demo).run(argv)
