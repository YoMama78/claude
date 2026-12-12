"""Einstellungen (~/.config/fritzinfo/config.json) und Passwort im Schlüsselbund."""

import json
import os
from pathlib import Path

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "fritzinfo"
CONFIG_FILE = CONFIG_DIR / "config.json"
DEFAULTS = {"host": "fritz.box", "user": "", "interval": 60, "save_password": True,
            "theme": "gruvbox", "external_ip": False}

try:
    import gi
    gi.require_version("Secret", "1")
    from gi.repository import Secret

    SCHEMA = Secret.Schema.new(
        "io.github.fritzinfo.Password", Secret.SchemaFlags.NONE,
        {"host": Secret.SchemaAttributeType.STRING, "user": Secret.SchemaAttributeType.STRING})
except (ImportError, ValueError):
    Secret = None
    SCHEMA = None


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONFIG_FILE.read_text()))
    except (OSError, ValueError):
        pass
    return cfg


def save(cfg: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    data = {k: cfg.get(k, v) for k, v in DEFAULTS.items()}
    CONFIG_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False))


def save_setting(key: str, value):
    cfg = load()
    cfg[key] = value
    save(cfg)


def keyring_available() -> bool:
    return Secret is not None


def _attrs(host, user):
    return {"host": host or "", "user": user or ""}


def get_password(host, user):
    if not Secret:
        return None
    try:
        return Secret.password_lookup_sync(SCHEMA, _attrs(host, user), None)
    except Exception:  # noqa: BLE001 – kein Schlüsselbund-Dienst aktiv
        return None


def store_password(host, user, password):
    if not Secret:
        return False
    try:
        return Secret.password_store_sync(
            SCHEMA, _attrs(host, user), Secret.COLLECTION_DEFAULT,
            f"FritzInfo – {user or 'FRITZ!Box'}@{host}", password, None)
    except Exception:  # noqa: BLE001
        return False


def clear_password(host, user):
    if Secret:
        try:
            Secret.password_clear_sync(SCHEMA, _attrs(host, user), None)
        except Exception:  # noqa: BLE001
            pass
