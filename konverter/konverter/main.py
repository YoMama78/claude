"""Startpunkt von Konverter."""

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import theme  # noqa: E402
from .config import APP_ID, APP_NAME, Settings  # noqa: E402
from .styles import StyleLoader  # noqa: E402
from .window import MainWindow  # noqa: E402

ICON_DIR = Path(__file__).parent / "icons"


class KonverterApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)
        self.window = None
        self.settings = Settings()

    def do_startup(self):
        Adw.Application.do_startup(self)
        Gtk.Window.set_default_icon_name(APP_ID)
        Gtk.IconTheme.get_for_display(Gdk.Display.get_default()).add_search_path(str(ICON_DIR))
        # Design: Gruvbox (Standard), Dunkel oder Hell – wie in FritzInfo und der LED-Steuerung
        self.styles = StyleLoader(self.settings.get("theme"))
        act = Gio.SimpleAction.new_stateful("theme", GLib.VariantType.new("s"), GLib.Variant("s", theme.current))
        act.connect("change-state", self._on_theme)
        self.add_action(act)
        quit_act = Gio.SimpleAction.new("quit", None)
        quit_act.connect("activate", lambda *_: self.window.close() if self.window else self.quit())
        self.add_action(quit_act)
        self.set_accels_for_action("app.quit", ["<Control>q"])

    def _on_theme(self, action, value):
        name = self.styles.apply(value.get_string())
        action.set_state(GLib.Variant("s", name))
        self.settings.set("theme", name)

    def _ensure_window(self):
        if self.window is None:
            self.window = MainWindow(self)
            self.window.connect("destroy", lambda *_: setattr(self, "window", None))
        return self.window

    def do_activate(self):
        self._ensure_window().present()

    def do_open(self, files, n_files, hint):
        win = self._ensure_window()
        win.add_paths([f.get_path() for f in files if f.get_path()])
        win.present()


def main():
    GLib.set_application_name(APP_NAME)
    return KonverterApp().run(sys.argv)
