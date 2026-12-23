#!/usr/bin/env python3
"""Screenshots mit dem Beispielfoto (tools/beispiel.png, CC0, Rachel Michetti, aus scikit-image).

Aufruf mit eigenem HOME; für „freigestellt“ und „unscharf“ muss dort install.sh gelaufen sein:
  env -u WAYLAND_DISPLAY HOME=/tmp/demo-home GDK_BACKEND=x11 GTK_A11Y=none GSETTINGS_BACKEND=memory \
    GSK_RENDERER=cairo xvfb-run -a -s "-screen 0 1920x1200x24" \
    python3 tools/screenshot.py <ausgabeordner> [design] [zuschneiden|freigestellt|unscharf|leer|ueber] [andy-css]
"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Gio, GLib, Graphene, Gtk  # noqa: E402

from bildwerkstatt.main import BildwerkstattApp  # noqa: E402

outdir = Path(sys.argv[1])
design, scene, andy_css = (sys.argv[2:] + ["gruvbox", "zuschneiden", ""][len(sys.argv) - 2:])[:3]
photo = Path.home() / "Kaffeetasse.png"
shutil.copy(Path(__file__).with_name("beispiel.png"), photo)
app = BildwerkstattApp()
app.set_flags(app.get_flags() | Gio.ApplicationFlags.NON_UNIQUE)   # sonst übernimmt eine schon laufende App


def shot():
    win = app.window
    w, h = win.get_width(), win.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable(widget=win).snapshot(snap, w, h)
    tex = win.get_native().get_renderer().render_texture(snap.to_node(), Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(str(outdir / f"{scene}-{design}.png"))
    app.quit()


def when_idle(then):
    GLib.timeout_add(200, lambda: True if app.window.busy else (then(), False)[1])


def edit():
    win = app.window
    if scene == "zuschneiden":
        win.lookup_action("ratio").change_state(GLib.Variant("s", "4:3"))
        win.canvas.set_selection((110, 20, 440, 330))
    elif scene == "freigestellt":
        win.activate_action("win.cutout", None)
    elif scene == "unscharf":
        win.blur_scale.set_value(6)
        win.activate_action("win.blur", None)
    elif scene == "ueber":
        win.activate_action("win.about", None)
    when_idle(lambda: GLib.timeout_add(900, shot))


def run():
    Gtk.Settings.get_default().set_property("gtk-font-name", "Adwaita Sans 11")
    if andy_css:
        prov = Gtk.CssProvider()
        prov.load_from_path(andy_css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.activate_action("theme", GLib.Variant("s", design))
    if scene != "leer":
        app.window.open_file(Gio.File.new_for_path(str(photo)))
    when_idle(edit)


app.connect("activate", lambda *_: GLib.timeout_add(600, run))
app.run([])
