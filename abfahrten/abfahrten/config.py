"""Grunddaten der App und gespeicherte Einstellungen (~/.config/abfahrten/settings.json)."""

import json
import os
from pathlib import Path

APP_ID = "de.andreasrohr.Abfahrten"
APP_NAME = "Abfahrten"
VERSION = "1.0.1"
REPO_URL = "https://github.com/YoMama78/claude/tree/main/abfahrten"

_xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
CONFIG_DIR = _xdg_config / "abfahrten"
SETTINGS_FILE = CONFIG_DIR / "settings.json"

DEFAULTS = {
    "theme": "gruvbox",
    "refresh": 30,              # Sekunden, 0 = nur von Hand
    "fav_results": 5,           # Abfahrten je Favorit auf der Startseite
    "stop_results": 20,         # Abfahrten in der Haltestellen-Ansicht
    "favorites": [],            # [{"id", "name", "products", "filter"}]
    "window": [980, 760],
}


class Settings:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.data["favorites"] = []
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

    # Favoriten -----------------------------------------------------------
    def favorites(self):
        return list(self.data.get("favorites") or [])

    def is_favorite(self, stop_id):
        return any(f["id"] == stop_id for f in self.favorites())

    def add_favorite(self, stop):
        if not self.is_favorite(stop.id):
            self.data["favorites"] = self.favorites() + [stop.to_dict()]
            self.save()

    def remove_favorite(self, stop_id):
        self.data["favorites"] = [f for f in self.favorites() if f["id"] != stop_id]
        self.save()

    def move_favorite(self, stop_id, delta):
        favs = self.favorites()
        idx = next((i for i, f in enumerate(favs) if f["id"] == stop_id), None)
        if idx is None or not 0 <= idx + delta < len(favs):
            return
        favs[idx], favs[idx + delta] = favs[idx + delta], favs[idx]
        self.data["favorites"] = favs
        self.save()

    def set_favorite_filter(self, stop_id, products):
        favs = self.favorites()
        for f in favs:
            if f["id"] == stop_id:
                if products is None:
                    f.pop("filter", None)
                else:
                    f["filter"] = sorted(products)
        self.data["favorites"] = favs
        self.save()
