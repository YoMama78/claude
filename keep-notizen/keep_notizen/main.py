"""Startpunkt von Keep-Notizen."""

import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gtk  # noqa: E402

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
        self.styles = StyleLoader()
        self.backend = KeepBackend()

    def do_activate(self):
        if self.window is None:
            self.window = MainWindow(self, self.backend)
            self.window.connect("destroy", lambda *_: setattr(self, "window", None))
        self.window.present()


def main():
    from gi.repository import GLib

    GLib.set_application_name(APP_NAME)
    return KeepApp().run(sys.argv)
