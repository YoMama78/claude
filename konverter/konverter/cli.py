"""Umwandeln ohne Fenster – für das Kontextmenü in Nautilus und das Terminal.

  konverter --ziel bild:webp foto1.jpg foto2.png
  konverter --ziel bild:pdf --zusammen seite1.jpg seite2.jpg
  konverter --ziel video:audio:mp3 film.mkv
  konverter --ziel dokument:pdf brief.docx
  konverter --ziel dokument:sheet:xlsx tabelle.ods
  konverter --ziel dokument:slides:png vortrag.pptx
  konverter --ziel dokument:pdf:docx angebot.pdf
  konverter --ziel dokument:pdf:ocr scan.pdf

Es gelten die in der App gespeicherten Einstellungen (Qualität, Größe, Speicherort …).
Fortschritt und Ergebnis erscheinen als Benachrichtigung mit dem Knopf „Im Ordner zeigen“.
"""

import argparse
import sys
import threading
from pathlib import Path

from gi.repository import Gio, GLib

from . import formats
from .config import APP_ID, APP_NAME, Settings
from .engine import Converter, Job, Tools, out_dir_for
from .formats import AUDIO, DOC, IMAGE, VIDEO

KIND_NAMES = {"bild": IMAGE, "video": VIDEO, "audio": AUDIO, "dokument": DOC}


class Notifier:
    """Benachrichtigungen direkt über org.freedesktop.Notifications (kein libnotify nötig)."""

    def __init__(self):
        self.id = 0
        self.loop = None
        self.on_action = None
        try:
            self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            self.bus.signal_subscribe("org.freedesktop.Notifications", "org.freedesktop.Notifications",
                                      None, "/org/freedesktop/Notifications", None,
                                      Gio.DBusSignalFlags.NONE, self._signal)
        except GLib.Error:
            self.bus = None

    def show(self, summary, body="", actions=(), urgency=1, persistent=False):
        print(f"{summary}{': ' + body if body else ''}")
        if not self.bus:
            return
        hints = {"urgency": GLib.Variant("y", urgency), "desktop-entry": GLib.Variant("s", APP_ID)}
        flat = []
        for key, label in actions:
            flat += [key, label]
        try:
            res = self.bus.call_sync(
                "org.freedesktop.Notifications", "/org/freedesktop/Notifications",
                "org.freedesktop.Notifications", "Notify",
                GLib.Variant("(susssasa{sv}i)", (APP_NAME, self.id, APP_ID, summary, body, flat, hints,
                                                 0 if persistent else -1)),
                GLib.VariantType("(u)"), Gio.DBusCallFlags.NONE, -1, None)
            self.id = res.unpack()[0]
        except GLib.Error:
            pass

    def _signal(self, _bus, _sender, _path, _iface, name, params):
        args = params.unpack()
        if not args or args[0] != self.id:
            return
        if name == "ActionInvoked" and self.on_action:
            self.on_action(args[1])
        if self.loop and name in ("ActionInvoked", "NotificationClosed"):
            self.loop.quit()

    def wait(self, seconds):
        """Kurz warten, ob der Knopf in der Benachrichtigung gedrückt wird."""
        if not self.bus or not self.id:
            return
        self.loop = GLib.MainLoop()
        GLib.timeout_add_seconds(seconds, self.loop.quit)
        self.loop.run()


def show_in_folder(paths):
    uris = [Path(p).as_uri() for p in paths[:20]]
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        bus.call_sync("org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
                      "org.freedesktop.FileManager1", "ShowItems", GLib.Variant("(ass)", (uris, "")),
                      None, Gio.DBusCallFlags.NONE, -1, None)
    except GLib.Error:
        Gio.AppInfo.launch_default_for_uri(Path(paths[0]).parent.as_uri(), None)


def parse_target(spec):
    """„video:audio:mp3“ → (VIDEO, {"video_target": "audio:mp3"})."""
    kind_name, _, key = spec.partition(":")
    kind = KIND_NAMES.get(kind_name)
    if not kind or not key:
        raise ValueError(f"Unbekanntes Ziel „{spec}“ – Beispiel: bild:webp, video:mp4, audio:mp3, dokument:pdf")
    if kind == DOC and key.startswith(formats.SHEET_PREFIX):
        setting, value, valid = "sheet_target", key.split(":", 1)[1], formats.SHEET_TARGETS
    elif kind == DOC and key.startswith(formats.SLIDE_PREFIX):
        setting, value, valid = "slide_target", key.split(":", 1)[1], formats.SLIDE_TARGETS
    elif kind == DOC and key.startswith(formats.PDF_PREFIX):
        setting, value, valid = "pdf_target", key.split(":", 1)[1], formats.PDF_TARGETS
    else:
        setting = {IMAGE: "image_target", VIDEO: "video_target", AUDIO: "audio_target", DOC: "doc_target"}[kind]
        value, valid = key, formats.target_keys(kind)
    if value not in valid:
        raise ValueError(f"Unbekanntes Zielformat „{key}“ für {formats.TITLES[kind]}")
    return kind, {setting: value}


def main(argv):
    ap = argparse.ArgumentParser(prog="konverter", description="Dateien ohne Fenster umwandeln.")
    ap.add_argument("--ziel", required=True, help="z. B. bild:webp, video:mp4, video:audio:mp3, "
                                                 "audio:flac, dokument:pdf, dokument:sheet:xlsx")
    ap.add_argument("--zusammen", action="store_true", help="mehrere Bilder zu einer PDF (mit bild:pdf)")
    ap.add_argument("dateien", nargs="+")
    a = ap.parse_args(argv)

    note = Notifier()
    try:
        kind, override = parse_target(a.ziel)
    except ValueError as e:
        note.show("Umwandeln nicht möglich", str(e), urgency=2)
        return 2

    settings = Settings()
    opts = dict(settings.data)
    opts.update(override)
    if a.zusammen:
        opts["pdf_merge"] = True

    jobs, skipped = [], []
    for p in a.dateien:
        path = Path(p).resolve()
        if not path.is_file() or kind not in formats.kinds_for(path):
            skipped.append(path.name)
            continue
        jobs.append(Job(path, kind))
    if not jobs:
        note.show("Nichts umzuwandeln", "Keine passende Datei ausgewählt", urgency=2)
        return 2
    if a.zusammen and kind == IMAGE and opts.get("image_target") == "pdf" and len(jobs) > 1:
        for j in jobs:
            j.group = 1

    key = next(iter(override.values()))
    prefix = {"sheet_target": formats.SHEET_PREFIX, "slide_target": formats.SLIDE_PREFIX,
              "pdf_target": formats.PDF_PREFIX}.get(
        next(iter(override)), "")
    if key.startswith(formats.VIDEO_AUDIO_PREFIX):
        target_name = formats.AUDIO_TARGETS[key.split(":", 1)[1]][0] + " (nur Ton)"
    else:
        target_name = formats.target_info(kind, prefix + key)[0]
    what = jobs[0].path.name if len(jobs) == 1 else f"{len(jobs)} Dateien"
    note.show(f"Wandle {what} in {target_name} um …", "Läuft im Hintergrund", persistent=True)

    tools = Tools()
    tools.write_cache()
    conv = Converter(tools)
    done = threading.Event()
    conv.run_batch(jobs, lambda _k: opts, lambda job: out_dir_for(opts, job), opts.get("parallel", 2),
                   lambda _j: None, done.set)
    done.wait()

    ok = [j for j in jobs if j.state == Job.DONE]
    failed = [j for j in jobs if j.state != Job.DONE]
    outputs = []
    for j in ok:
        outputs += [p for p in j.outputs if p not in outputs]
    for j in failed:
        print(f"Fehler bei {j.path.name}: {j.message}", file=sys.stderr)

    if ok and not failed:
        body = ", ".join(p.name for p in outputs[:3]) + (f" und {len(outputs) - 3} weitere" if len(outputs) > 3 else "")
        if len(ok) > 1:
            summary = f"{len(ok)} Dateien in {target_name} umgewandelt"
        elif len(outputs) > 1:
            summary = f"Fertig: {len(outputs)} Dateien aus {ok[0].path.name}"
        else:
            summary = f"Fertig: {outputs[0].name}"
            body = f"in {outputs[0].parent}"
        note.on_action = lambda action: show_in_folder(outputs)
        note.show(summary, body + (f" · übersprungen: {', '.join(skipped)}" if skipped else ""),
                  actions=[("default", "Im Ordner zeigen"), ("ordner", "Im Ordner zeigen")])
    elif ok:
        note.on_action = lambda action: show_in_folder(outputs)
        note.show(f"{len(ok)} fertig, {len(failed)} mit Fehler",
                  f"{failed[0].path.name}: {failed[0].message}",
                  actions=[("default", "Im Ordner zeigen"), ("ordner", "Im Ordner zeigen")], urgency=2)
    else:
        note.show(f"Umwandeln in {target_name} fehlgeschlagen",
                  f"{failed[0].path.name}: {failed[0].message}", urgency=2)
    # Auf einen Klick in der Benachrichtigung warten (danach beendet sich der Prozess)
    note.wait(120 if ok else 5)
    return 0 if not failed else 1
