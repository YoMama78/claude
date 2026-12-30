#!/usr/bin/env python3
"""Screenshots mit erfundenen Testbildern. Aufruf mit eigenem HOME und SLOPCHECK_C2PATOOL:
  python3 tools/screenshot.py <ausgabeordner> [design] [ki|unklar|modell|leer|ueber] [andy-css]
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, Gio, GLib, Graphene, Gtk  # noqa: E402

import beispiele  # noqa: E402
from slopcheck import check as core  # noqa: E402
from slopcheck.main import SlopCheckApp  # noqa: E402

outdir = Path(sys.argv[1])
design, scene, andy_css = (sys.argv[2:] + ["gruvbox", "ki", ""][len(sys.argv) - 2:])[:3]
gen, plain = beispiele.make(Path.home())
app = SlopCheckApp()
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


def run():
    Gtk.Settings.get_default().set_property("gtk-font-name", "Adwaita Sans 11")
    if andy_css:
        prov = Gtk.CssProvider()
        prov.load_from_path(andy_css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.activate_action("theme", GLib.Variant("s", design))
    if scene == "modell":   # Modellzeile zeigen, ohne von echten Modellwerten abzuhängen
        row = ("Modell schätzt: eher KI", "Zwei Erkennungsmodelle melden mindestens 90 %. Das ist eine Schätzung "
               "aus dem Bildinhalt, kein Beleg: Sie kann auch echte Fotos treffen.")
        core._estimate = lambda _path: [row]
    if scene in ("ki", "unklar", "modell"):
        app.window.open_file(Gio.File.new_for_path(str(gen if scene == "ki" else plain)))
    elif scene == "ueber":
        app.window.activate_action("win.about", None)
    when_idle(lambda: GLib.timeout_add(900, shot))


app.connect("activate", lambda *_: GLib.timeout_add(600, run))
app.run([])
