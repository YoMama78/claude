import os
from pathlib import Path

APP_ID = "de.andreasrohr.KeepNotizen"
APP_NAME = "Keep-Notizen"
VERSION = "1.1.0"

_xdg_config = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
_xdg_data = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))

CONFIG_DIR = _xdg_config / "keep-notizen"
DATA_DIR = _xdg_data / "keep-notizen"
STATE_FILE = DATA_DIR / "state.json"

EMBEDDED_SETUP_URL = "https://accounts.google.com/EmbeddedSetup"
