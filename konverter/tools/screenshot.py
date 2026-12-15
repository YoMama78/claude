#!/usr/bin/env python3
"""Screenshots mit Testdateien (für die README).

Aufruf (am besten mit eigenem HOME, damit nichts Echtes angefasst wird):
  HOME=/tmp/demo-home xvfb-run -a python3 tools/screenshot.py <ausgabeordner> [design] [szene] [andy-css]

Szenen: bilder (Standard), video, audio, dokumente, leer, werkzeuge
"""

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("Graphene", "1.0")
from gi.repository import Gdk, GLib, Graphene, Gtk  # noqa: E402

from konverter.main import KonverterApp  # noqa: E402

outdir = Path(sys.argv[1])
design = sys.argv[2] if len(sys.argv) > 2 else "gruvbox"
scene = sys.argv[3] if len(sys.argv) > 3 else "bilder"
andy_css = sys.argv[4] if len(sys.argv) > 4 else ""
width, height = 1020, 640

home = Path.home()
src = home / "Bilder" / "Urlaub"
src.mkdir(parents=True, exist_ok=True)
(home / "Bilder" / "Konvertiert").mkdir(parents=True, exist_ok=True)


def sample(name, cmd):
    p = src / name
    if not p.exists():
        subprocess.run(cmd + [str(p)], check=True, capture_output=True)
    return p


IM = ["convert"] if not os.path.exists("/usr/bin/magick") else ["magick"]
FF = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
files = {
    "bilder": [
        sample("Müggelsee-Sonnenuntergang.png", IM + ["-size", "2400x1600", "gradient:#fabd2f-#458588"]),
        sample("Hafen-Treptow.jpg", IM + ["-size", "1800x1200", "plasma:#83a598-#282828"]),
        sample("Grillabend.jpg", IM + ["-size", "1600x1200", "gradient:#fe8019-#3c3836"]),
        sample("Logo-Entwurf.gif", IM + ["-size", "512x512", "xc:#b8bb26"]),
        sample("Rechnung-Scan.pdf", IM + ["-size", "1240x1754", "xc:white"]),
    ],
    "video": [
        sample("Ausflug-Spreewald.mp4", FF + ["-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=4",
                                              "-f", "lavfi", "-i", "sine=duration=4", "-c:v", "mpeg4",
                                              "-shortest"]),
        sample("Alte-Aufnahme-1999.mkv", FF + ["-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:duration=3",
                                               "-f", "lavfi", "-i", "sine=duration=3", "-shortest"]),
        sample("Bildschirmaufnahme.webm", FF + ["-f", "lavfi", "-i", "smptebars=size=640x360:rate=25:duration=3",
                                                "-c:v", "libvpx-vp9", "-b:v", "500k"]),
    ],
    "audio": [
        sample("Podcast-Folge-12.wav", FF + ["-f", "lavfi", "-i", "sine=frequency=330:duration=6", "-ac", "2"]),
        sample("Sprachnotiz.ogg", FF + ["-f", "lavfi", "-i", "sine=frequency=500:duration=3"]),
        sample("Konzertmitschnitt.flac", FF + ["-f", "lavfi", "-i", "sine=frequency=220:duration=5", "-ac", "2"]),
    ],
}

docs = home / "Dokumente"
docs.mkdir(parents=True, exist_ok=True)
md = docs / "Quartalsbericht-Q4.md"
md.write_text("# Quartalsbericht Q4\n\n## Überblick\n\nGute Zahlen.\n\n| Produkt | Stück |\n|---|---:|\n| A | 12 |\n")
for name, extra in (("Angebot-Musterkunde.docx", []), ("Projektnotizen.odt", []),
                    ("Anleitung-Installation.html", ["-s", "--metadata", "pagetitle=Anleitung"])):
    if not (docs / name).exists():
        subprocess.run(["pandoc", str(md), "-o", str(docs / name)] + extra, check=True)
(docs / "Einkaufsliste.txt").write_text("Kartoffeln\nGurken\nZwiebeln\n")
if not (docs / "Vertriebspräsentation.pptx").exists():
    subprocess.run(["pandoc", str(md), "-o", str(docs / "Vertriebspräsentation.pptx")], check=True)
csv = docs / "Umsatz-2026.csv"
csv.write_text("Monat;Umsatz\nJanuar;1.200\nFebruar;980\n", encoding="utf-8")
if not (docs / "Umsatz-2026.xlsx").exists():
    subprocess.run(["soffice", "--headless", "--infilter=CSV:59,34,76,1,,1031", "--convert-to", "xlsx",
                    "--outdir", str(docs), str(csv)], check=True, capture_output=True)
csv.unlink()
if not (docs / "Rechnung-2026-117.pdf").exists():
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(docs),
                    str(docs / "Angebot-Musterkunde.docx")], check=True, capture_output=True)
    (docs / "Angebot-Musterkunde.pdf").rename(docs / "Rechnung-2026-117.pdf")
files["dokumente"] = [md, docs / "Angebot-Musterkunde.docx", docs / "Rechnung-2026-117.pdf",
                      docs / "Umsatz-2026.xlsx", docs / "Vertriebspräsentation.pptx"]

app = KonverterApp()
s = app.settings
s.set("out_mode", "folder")
s.set("out_dir", str(home / "Bilder" / "Konvertiert"))
s.set("image_target", "webp")
s.set("video_target", "mp4")
s.set("audio_target", "mp3")
s.set("doc_target", "pdf")
s.set("sheet_target", "ods")
s.set("slide_target", "png")


def shot(win, name):
    w, h = win.get_width(), win.get_height()
    snap = Gtk.Snapshot()
    Gtk.WidgetPaintable(widget=win).snapshot(snap, w, h)
    tex = win.get_native().get_renderer().render_texture(snap.to_node(), Graphene.Rect().init(0, 0, w, h))
    tex.save_to_png(str(outdir / f"{name}.png"))


def shot_dialog(win, name):
    # Adw.Dialog liegt als Kind im Fenster – das ganze Fenster aufnehmen
    shot(win, name)


def run():
    win = app.get_active_window()
    win.set_default_size(width, height)
    if andy_css:
        prov = Gtk.CssProvider()
        prov.load_from_path(andy_css)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), prov, Gtk.STYLE_PROVIDER_PRIORITY_USER)
    app.activate_action("theme", GLib.Variant("s", design))
    kind = {"bilder": "image", "video": "video", "audio": "audio", "dokumente": "document"}.get(scene, "image")
    win.stack.set_visible_child_name(kind)

    if scene == "leer":
        GLib.timeout_add(800, lambda: (shot(win, f"leer-{design}"), app.quit(), False)[2])
        return False
    if scene == "werkzeuge":
        def tools():
            if win.tools is None:
                return True
            win.activate_action("win.tools", None)
            GLib.timeout_add(900, lambda: (shot(win, f"werkzeuge-{design}"), app.quit(), False)[2])
            return False
        GLib.timeout_add(300, tools)
        return False
    win.add_paths([str(p) for p in files[scene]])

    def start():
        if win.converter is None:
            return True
        win.activate_action("win.convert", None)
        GLib.timeout_add(300, wait)
        return False

    def wait():
        if win.running:
            return True
        # Eine Datei als „wartet“ zeigen: neu hinzufügen nach dem Lauf wirkt natürlicher
        GLib.timeout_add(700, lambda: (shot(win, f"{scene}-{design}"), app.quit(), False)[2])
        return False

    GLib.timeout_add(500, start)
    return False


app.connect("activate", lambda *_: GLib.timeout_add(600, run))
app.run([])
