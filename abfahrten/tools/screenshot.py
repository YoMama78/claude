#!/usr/bin/env python3
"""Screenshots mit Beispieldaten (Demo-Modus, keine Netzanfragen) für die README.

Aufruf (mit eigenem HOME, damit keine echten Favoriten angefasst werden):
  HOME=/tmp/demo-home xvfb-run -a python3 tools/screenshot.py <ausgabeordner> [design] [szene] [andy-css]

Szenen: start (Standard), haltestelle, suche, leer, stoerungen
"""

import os
import sys
from pathlib import Path

os.environ["ABFAHRTEN_DEMO"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk  # noqa: E402

from abfahrten import api  # noqa: E402
from abfahrten.main import AbfahrtenApp  # noqa: E402

outdir = Path(sys.argv[1])
outdir.mkdir(parents=True, exist_ok=True)
design = sys.argv[2] if len(sys.argv) > 2 else "gruvbox"
scene = sys.argv[3] if len(sys.argv) > 3 else "start"
andy_css = sys.argv[4] if len(sys.argv) > 4 else ""
width, height = (1060, 820) if scene in ("start", "leer", "stoerungen") else (760, 820)

app = AbfahrtenApp()
s = app.settings
s.data["window"] = [width, height]
s.data["refresh"] = 0
favs = [] if scene == "leer" else ["900100003", "900056102", "900120003", "900183520"]
s.data["favorites"] = [st.to_dict() for fid in favs for st in api._DEMO_STOPS if st.id == fid]
for f in s.data["favorites"]:
    if f["id"] == "900120003":
        f["filter"] = ["regional", "suburban"]


def shot(win, name):
    w, h = win.get_width(), win.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable(widget=win).snapshot(snap, w, h)
    tex = win.get_native().get_renderer().render_texture(snap.to_node(), Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(str(outdir / f"{name}.png"))


def later(ms, fn):
    GLib.timeout_add(ms, lambda: (fn(), False)[1])


def finish(win, name):
    later(900, lambda: (shot(win, name), app.quit()))


def run():
    win = app.get_active_window()
    if andy_css:
        prov = Gtk.CssProvider()
        prov.load_from_path(andy_css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.activate_action("theme", GLib.Variant("s", design))
    name = f"{scene}-{design}" + ("-andy" if andy_css else "")
    if scene == "haltestelle":
        win.open_stop(api.Stop.from_dict(s.favorites()[1]))
    elif scene == "stoerungen":
        later(600, lambda: win.activate_action("win.disruptions", None))
    elif scene == "suche":
        win.search.set_text("platz")
    finish(win, name)
    return False


app.connect("activate", lambda *_: GLib.timeout_add(500, run))
app.run([])
