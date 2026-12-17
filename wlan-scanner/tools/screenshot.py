#!/usr/bin/env python3
"""Screenshots mit erfundenen Netzen (Demo-Modus, kein echter Scan) für die README.

Aufruf (mit eigenem HOME, damit keine echten Einstellungen angefasst werden):
  HOME=/tmp/demo-home xvfb-run -a python3 tools/screenshot.py <ausgabeordner> [design] [szene] [andy-css]

Szenen: netzwerke (Standard), kanaele, verlauf, verfolgen, menue
"""

import os
import sys
import time
from pathlib import Path

os.environ["WLANSCANNER_DEMO"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk  # noqa: E402

from wlanscanner import scanner  # noqa: E402
from wlanscanner.main import WlanScannerApp  # noqa: E402

outdir = Path(sys.argv[1])
outdir.mkdir(parents=True, exist_ok=True)
design = sys.argv[2] if len(sys.argv) > 2 else "gruvbox"
scene = sys.argv[3] if len(sys.argv) > 3 else "netzwerke"
andy_css = sys.argv[4] if len(sys.argv) > 4 else ""

app = WlanScannerApp()
s = app.settings
s.data.update(window=[1400, 860], paned=1000, history=5, interval=60, bands=["2.4", "5", "6"])


def shot(win, name):
    w, h = win.get_width(), win.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable(widget=win).snapshot(snap, w, h)
    tex = win.get_native().get_renderer().render_texture(snap.to_node(), Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(str(outdir / f"{name}.png"))


def later(ms, fn):
    GLib.timeout_add(ms, lambda: (fn(), False)[1])


def run():
    win = app.get_active_window()
    win.pause_btn.set_active(True)
    win.paused = True
    if andy_css:
        prov = Gtk.CssProvider()
        prov.load_from_path(andy_css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.activate_action("theme", GLib.Variant("s", design))
    # vier Minuten Verlauf vortäuschen
    win.store.clear()
    win.items.clear()
    win.list_store.remove_all()
    now = time.time()
    for k in range(48):
        res = scanner.ScanResult(scanner._demo.scan(), "Demo")
        res.time = now - 240 + k * 5
        win._on_result(res)
    win.paused = True
    win._schedule()
    win.select_bssid("02:5a:00:10:20:01")
    name = f"{scene}-{design}" + ("-andy" if andy_css else "")
    if scene == "kanaele":
        win.view_stack.set_visible_child_name("channels")
    elif scene == "verlauf":
        win.view_stack.set_visible_child_name("history")
    elif scene == "verfolgen":
        win.select_bssid("02:5a:00:13:50:01")
        win.activate_action("win.hunt", None)
    elif scene == "menue":
        later(300, lambda: win.get_titlebar() or None)
    later(1200, lambda: (shot(win, name), app.quit()))
    return False


app.connect("activate", lambda *_: GLib.timeout_add(400, run))
app.run([sys.argv[0]])
