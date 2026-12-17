"""Grunddaten der App und gespeicherte Einstellungen (~/.config/wlan-scanner/settings.json)."""

import json
import os
from pathlib import Path

APP_ID = "de.andreasrohr.WlanScanner"
APP_NAME = "WLAN-Scanner"
VERSION = "1.1.0"
REPO_URL = "https://github.com/YoMama78/claude/tree/main/wlan-scanner"

_xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
CONFIG_DIR = _xdg_config / "wlan-scanner"
SETTINGS_FILE = CONFIG_DIR / "settings.json"

DEFAULTS = {
    "theme": "gruvbox",
    "interval": 5,              # Sekunden zwischen zwei Scans
    "history": 5,               # Minuten im Signalverlauf
    "iface": "",
    "bands": ["2.4", "5", "6"],
    "window": [1280, 820],
    "maximized": False,
    "paned": 880,
    "columns": {},              # {"widths": {Spalte: Pixel}, "order": [Spalte, …]}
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
        self.data[key] = value
        self.save()

    def save(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            tmp = SETTINGS_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, indent=2, ensure_ascii=False))
            tmp.replace(SETTINGS_FILE)
        except OSError:
            pass
