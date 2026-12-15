"""Grunddaten der App und gespeicherte Einstellungen (~/.config/konverter/settings.json)."""

import json
import os
from pathlib import Path

APP_ID = "de.andreasrohr.Konverter"
APP_NAME = "Konverter"
VERSION = "1.4.1"

_xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
CONFIG_DIR = _xdg_config / "konverter"
SETTINGS_FILE = CONFIG_DIR / "settings.json"

DEFAULTS = {
    "theme": "gruvbox",
    "out_mode": "same",          # "same" = neben der Quelldatei, "folder" = eigener Ordner
    "out_dir": str(Path.home() / "Bilder" if (Path.home() / "Bilder").is_dir() else Path.home()),
    "parallel": 2,
    # Bilder
    "image_target": "webp",
    "image_quality": 85,
    "image_max": 0,              # längste Seite in Pixeln, 0 = Originalgröße
    "image_strip": False,        # Metadaten (EXIF, GPS …) entfernen
    "pdf_dpi": 150,
    "pdf_merge": True,           # mehrere Bilder → eine PDF
    # Video
    "video_target": "mp4",
    "video_quality": "medium",   # high / medium / small
    "video_height": 0,           # 0 = Original
    "video_noaudio": False,
    "gif_fps": 12,
    # Audio
    "audio_target": "mp3",
    "audio_bitrate": 192,
    "audio_rate": 0,             # 0 = Original
    "audio_channels": 0,         # 0 = Original, 1 = Mono, 2 = Stereo
    # Dokumente (Pandoc)
    "doc_target": "docx",
    "doc_toc": False,            # Inhaltsverzeichnis
    "doc_number": False,         # Überschriften nummerieren
    "doc_reference": "",         # Formatvorlage für DOCX/ODT/PPTX
    "doc_pdf_engine": "auto",
    "doc_paper": "a4",
    "doc_use_lo": True,          # Office-Dateien mit LibreOffice (Layout bleibt)
    "sheet_target": "xlsx",
    "sheet_all": True,           # CSV: jedes Tabellenblatt als eigene Datei
    "slide_target": "pdf",
    "pdf_target": "docx",
    "pdf_ocr": "auto",           # auto = nur Scans ohne Text, always = jede PDF (gemischte), never
    "pdf_ocr_lang": "deu+eng",
}


class Settings:
    def __init__(self):
        self.data = dict(DEFAULTS)
        try:
            self.data.update(json.loads(SETTINGS_FILE.read_text()))
        except (OSError, ValueError):
            pass

    def get(self, key):
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        if self.data.get(key) == value:
            return
        self.data[key] = value
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            tmp = SETTINGS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))
            tmp.replace(SETTINGS_FILE)
        except OSError:
            pass
