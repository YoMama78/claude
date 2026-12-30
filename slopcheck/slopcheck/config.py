"""Grunddaten der App und gespeicherte Einstellungen (~/.config/slopcheck/settings.json)."""

import json
import os
import shutil
from pathlib import Path

APP_ID = "de.andreasrohr.SlopCheck"
APP_NAME = "SlopCheck"
VERSION = "1.0.0"

SETTINGS_FILE = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "slopcheck" / "settings.json"
# Hier legt install.sh c2patool, dessen Einstellungen und die C2PA-Vertrauensliste ab
DATA_DIR = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "slopcheck"


def c2patool():
    own = DATA_DIR / "c2patool"
    return os.environ.get("SLOPCHECK_C2PATOOL") or (str(own) if own.is_file() else shutil.which("c2patool"))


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
