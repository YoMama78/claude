"""Startpunkt von Keep-Notizen."""

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import credentials, theme  # noqa: E402
from .backend import KeepBackend  # noqa: E402
from .colors import StyleLoader  # noqa: E402
from .config import APP_ID, APP_NAME  # noqa: E402
from .window import MainWindow  # noqa: E402

ICON_DIR = Path(__file__).parent / "icons"


class KeepApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.window = None
        self.backend = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        Gtk.Window.set_default_icon_name(APP_ID)
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        theme.add_search_path(str(ICON_DIR))
        # Design: Gruvbox (Standard), Dunkel oder Hell – wie in FritzInfo und der LED-Steuerung
        name = self.styles_init()
        act = Gio.SimpleAction.new_stateful("theme", GLib.VariantType.new("s"), GLib.Variant("s", name))
        act.connect("change-state", self._on_theme)
        self.add_action(act)
        self.backend = KeepBackend()

    def styles_init(self):
        self.styles = StyleLoader(credentials.get_setting("theme", theme.DEFAULT))
        return theme.current

    def _on_theme(self, action, value):
        name = self.styles.apply(value.get_string())
        action.set_state(GLib.Variant("s", name))
        credentials.set_setting("theme", name)

    def do_activate(self):
        if self.window is None:
            self.window = MainWindow(self, self.backend)
            self.window.connect("destroy", lambda *_: setattr(self, "window", None))
        self.window.present()


def main():
    GLib.set_application_name(APP_NAME)
    return KeepApp().run(sys.argv)
