"""Anwendungsstart."""

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, Gtk  # noqa: E402

from . import APP_ID, VERSION  # noqa: E402

ICON_DIR = Path(__file__).resolve().parent / "icons"
CSS = """
image.success { color: @success_color; }
image.warning { color: @warning_color; }
image.error { color: @error_color; }
"""


class FritzInfoApp(Adw.Application):
    def __init__(self, demo=False):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
        self.demo = demo
        self.connect("startup", self._on_startup)

    def _on_startup(self, _app):
        display = Gdk.Display.get_default()
        Gtk.IconTheme.get_for_display(display).add_search_path(str(ICON_DIR))
        css = Gtk.CssProvider()
        if hasattr(css, "load_from_string"):
            css.load_from_string(CSS)
        else:
            css.load_from_data(CSS.encode())
        Gtk.StyleContext.add_provider_for_display(display, css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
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

    def do_activate(self):
        win = self.get_active_window()
        if not win:
            from .window import MainWindow
            win = MainWindow(self, demo=self.demo)
        win.present()

    def _about(self, *_):
        about = Adw.AboutDialog(
            application_name="FritzInfo", application_icon=APP_ID, version=VERSION,
            developer_name="Andy", license_type=Gtk.License.MIT_X11,
            comments="Verbindungsdaten, DOCSIS-Werte, Heimnetzgeräte, Ereignisse und "
                     "Onlinezähler der FRITZ!Box.\n\nFRITZ!Box ist eine Marke der FRITZ! GmbH; "
                     "FritzInfo ist ein unabhängiges Projekt.")
        about.present(self.get_active_window())


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    demo = "--demo" in argv
    argv = [a for a in argv if a != "--demo"]
    return FritzInfoApp(demo=demo).run(argv)
