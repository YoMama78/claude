"""Grunddaten der App und gespeicherte Einstellungen (~/.config/bildwerkstatt/settings.json)."""

import json
import os
from pathlib import Path

APP_ID = "de.andreasrohr.Bildwerkstatt"
APP_NAME = "Bildwerkstatt"
VERSION = "1.0.1"

SETTINGS_FILE = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "bildwerkstatt" / "settings.json"
# Hier legt install.sh die Python-Umgebung und das Modell zum Freistellen ab
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "bildwerkstatt"


def load_theme():
    try:
        return json.loads(SETTINGS_FILE.read_text())["theme"]
    except (OSError, ValueError, KeyError, TypeError):
        return "gruvbox"


def save_theme(name):
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps({"theme": name}))
    except OSError:
        pass
