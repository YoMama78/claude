"""Konverter im Kontextmenü von Nautilus.

Rechtsklick auf eine oder mehrere Dateien → „Umwandeln in“ → Zielformat. Die Umwandlung läuft
im Hintergrund (konverter --ziel …) mit den in der App gespeicherten Einstellungen; Fortschritt
und Ergebnis kommen als Benachrichtigung. „Im Konverter öffnen …“ öffnet die App mit der Auswahl.

Wird von install.sh nach ~/.local/share/nautilus-python/extensions/ kopiert
(braucht nautilus-python bzw. python3-nautilus). Nach dem Installieren: nautilus -q
"""

import json
import os
import shutil
import sys
from pathlib import Path

import gi

for _v in ("4.1", "4.0", "3.0"):
    try:
        gi.require_version("Nautilus", _v)
        break
    except ValueError:
        continue
from gi.repository import Gio, GObject, Nautilus  # noqa: E402

LIB = os.path.expanduser("@LIB@")  # von install.sh ersetzt
BIN = os.path.expanduser("@BIN@")
if LIB.startswith("@"):  # direkt aus dem Repository gestartet (Tests)
    LIB = str(Path(__file__).resolve().parent.parent)
    BIN = shutil.which("konverter") or "konverter"
if LIB not in sys.path:
    sys.path.insert(0, LIB)

from konverter import formats  # noqa: E402  (reine Tabellen, lädt kein GTK)

CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "konverter" / "formate.json"

# Gruppen fürs Menü: Reihenfolge entscheidet bei Endungen, die in mehrere passen (GIF → Bild)
GROUPS = ("image", "video", "audio", "text", "sheet", "slides", "pdf")
CLI_KIND = {"image": "bild", "video": "video", "audio": "audio",
            "text": "dokument", "sheet": "dokument", "slides": "dokument", "pdf": "dokument"}
# PDF: zuerst Dokument-Ziele, dann Seiten als Bilder
PDF_AS_IMAGES = (("png", "Seiten als PNG"), ("jpg", "Seiten als JPG"), ("webp", "Seiten als WebP"),
                 ("tiff", "TIFF (mehrseitig)"))
QUICK_AUDIO_FROM_VIDEO = ("mp3", "m4a", "flac", "wav", "opus")


def _load_cache():
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return None


def _group(path):
    kinds = formats.kinds_for(path)
    if not kinds:
        return None
    if formats.ext_of(path) == "pdf":
        return "pdf"
    kind = kinds[0]
    if kind == formats.DOC:
        return formats.doc_category(path)
    return kind


def _targets(group, cache, exts):
    """[(Ziel für --ziel, Beschriftung)] für eine Gruppe, gefiltert nach dem, was installiert ist."""
    avail = None
    if cache:
        kind = formats.DOC if group in ("text", "sheet", "slides", "pdf") else group
        avail = set(cache.get("ziele", {}).get(kind, []))
    out = []

    def add(key, label, ext):
        if avail is not None and key not in avail:
            return
        if exts == {ext}:  # alle Dateien haben schon dieses Format
            return
        out.append((f"{CLI_KIND[group]}:{key}", label))

    if group == "sheet":
        for k, (name, ext, _d, _f) in formats.SHEET_TARGETS.items():
            add(formats.SHEET_PREFIX + k, name, ext)
    elif group == "slides":
        for k, (name, ext, _d, _f) in formats.SLIDE_TARGETS.items():
            add(formats.SLIDE_PREFIX + k, name, ext)
    elif group == "pdf":
        for k, (name, ext, _d) in formats.PDF_TARGETS.items():
            add(formats.PDF_PREFIX + k, name, "-" if k == "ocr" else ext)
        img = set(cache.get("ziele", {}).get("image", [])) if cache else None
        for k, label in PDF_AS_IMAGES:
            if img is None or k in img:
                out.append((f"bild:{k}", label))
    elif group == "text":
        for k, (name, ext, _d, _w) in formats.DOC_TARGETS.items():
            add(k, name, ext)
    else:
        for k, (name, ext, _d) in formats.TARGETS[group].items():
            add(k, name, ext)
        if group == "video":
            for k in QUICK_AUDIO_FROM_VIDEO:
                name, ext, _d = formats.AUDIO_TARGETS[k]
                add(formats.VIDEO_AUDIO_PREFIX + k, f"Nur Ton: {name}", ext)
    return out


def _spawn(argv):
    try:
        Gio.Subprocess.new(argv, Gio.SubprocessFlags.NONE)
    except Exception as e:  # noqa: BLE001 – Nautilus soll nie abstürzen
        print(f"Konverter: {e}", file=sys.stderr)


class KonverterMenu(GObject.GObject, Nautilus.MenuProvider):
    def get_file_items(self, *args):
        files = args[-1]  # Nautilus 4: (files), Nautilus 3: (window, files)
        paths = []
        for f in files:
            if f.get_uri_scheme() != "file" or f.is_directory():
                return []
            loc = f.get_location()
            p = loc.get_path() if loc else None
            if not p:
                return []
            paths.append(p)
        if not paths:
            return []

        groups = {_group(p) for p in paths}
        if None in groups:
            return []  # mindestens eine Datei kennt der Konverter nicht
        cache = _load_cache()
        if cache and groups == {"text"}:
            readable = set(cache.get("lesbare_dokumente", []))
            if any(formats.ext_of(p) not in readable for p in paths):
                return []

        top = Nautilus.MenuItem(name="Konverter::Umwandeln", label="Umwandeln in",
                                icon="de.andreasrohr.Konverter")
        sub = Nautilus.Menu()
        top.set_submenu(sub)

        if len(groups) == 1:
            group = groups.pop()
            exts = {formats.ext_of(p) for p in paths}
            for spec, label in _targets(group, cache, exts):
                item = Nautilus.MenuItem(name=f"Konverter::{spec}", label=label)
                item.connect("activate", self._convert, spec, paths, False)
                sub.append_item(item)
            if group == "image" and len(paths) > 1 and \
                    (not cache or "pdf" in cache.get("ziele", {}).get("image", [])):
                item = Nautilus.MenuItem(name="Konverter::pdf-zusammen", label="Eine PDF aus allen Bildern")
                item.connect("activate", self._convert, "bild:pdf", paths, True)
                sub.append_item(item)

        app = Nautilus.MenuItem(name="Konverter::App", label="Im Konverter öffnen …")
        app.connect("activate", lambda *_: _spawn([BIN] + paths))
        sub.append_item(app)
        return [top]

    def _convert(self, _item, spec, paths, together):
        argv = [BIN, "--ziel", spec] + (["--zusammen"] if together else []) + list(paths)
        _spawn(argv)
