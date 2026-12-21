"""Startet die App im Demo-Modus und speichert Screenshots aller Reiter (Test).

Zusätzlich gibt es die Aufnahme „dns“: Reiter Internet, gescrollt zu „Adressen“ und
„DNS-Server“, mit eingeschalteter Abfrage aus Sicht des Internets (Beispieldaten).
Immer mit eigenem HOME starten, weil die App diese Einstellung speichert.
"""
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

def find_label(widget, text):
    if isinstance(widget, Gtk.Label) and widget.get_label() == text:
        return widget
    child = widget.get_first_child()
    while child:
        hit = find_label(child, text)
        if hit:
            return hit
        child = child.get_next_sibling()
    return None

def scroll_to(page, title):
    """Scrollt die Seite, bis die Gruppe mit dieser Überschrift oben steht."""
    label = find_label(page, title)
    if label is None:
        raise SystemExit(f"Gruppe „{title}“ nicht gefunden")
    ok, pt = label.compute_point(page.scroller, Graphene.Point().init(0, 0))
    adj = page.scroller.get_vadjustment()
    adj.set_value(adj.get_value() + pt.y)
    return False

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
        win.view.set_visible_child_name("internet" if t == "dns" else t)
        delay = 900
        if t == "dns":
            win.set_external_enabled(True)
            GLib.timeout_add(900, scroll_to, win.p_conn, "Adressen")
            delay = 3000   # warten, bis die Bildlaufleiste ruht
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
