"""Startet die App im Demo-Modus und speichert Screenshots aller Reiter (Test)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import gi
gi.require_version("Gtk", "4.0"); gi.require_version("Adw", "1")
from gi.repository import GLib, Gtk, Graphene
from fritzinfo.app import FritzInfoApp

outdir = sys.argv[1]
width = int(sys.argv[2]) if len(sys.argv) > 2 else 1060
design = sys.argv[3] if len(sys.argv) > 3 else "gruvbox"   # light | dark | gruvbox
only = sys.argv[4].split(",") if len(sys.argv) > 4 else None
tabs = ["internet", "docsis", "lan", "wlan", "events", "usage", "system", "tools", "internet"]
app = FritzInfoApp(demo=True)

def shot(win, name):
    w, h = win.get_width(), win.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable(widget=win).snapshot(snap, w, h)
    node = snap.to_node()
    tex = win.get_native().get_renderer().render_texture(node, Graphene.Rect().init(0, 0, w, h))
    fn = os.path.join(outdir, f"{name}.png"); fn = fn.replace(".png", "2.png") if os.path.exists(fn) else fn; tex.save_to_png(fn)

def run():
    win = app.get_active_window()
    test_css = os.environ.get("FRITZINFO_TEST_CSS")   # z. B. tests/andy-gtk.css
    if test_css:
        from gi.repository import Gdk
        prov = Gtk.CssProvider()
        prov.load_from_path(test_css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_USER)
    win.set_default_size(width, int(os.environ.get("FRITZINFO_SHOT_HEIGHT", "900")))
    app.activate_action("theme", GLib.Variant("s", design))
    seq = list(only or tabs)

    def step():
        if not seq:
            app.quit()
            return False
        t = seq.pop(0)
        win.view.set_visible_child_name(t)
        delay = 900
        if t == "lan":
            win.p_lan.show_inactive.set_active(True)
        if t == "tools":   # Demo-Ausgabe eines Pings zeigen
            win.p_tools.entry.set_text("fritz.box")
            win.p_tools.start()
            delay = 2600

        def take():
            shot(win, t)
            GLib.timeout_add(300, step)
            return False
        GLib.timeout_add(delay, take)
        return False
    GLib.timeout_add(1200, step)
    return False

app.connect("activate", lambda *_: GLib.timeout_add(7000, run))
app.run([])
