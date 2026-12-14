"""Speicherung von Konto und Master-Token.

Der Master-Token landet im GNOME-Schlüsselbund (libsecret). Nur falls kein
Schlüsselbund verfügbar ist, wird er in einer Datei mit Rechten 0600 abgelegt.
"""

import json
import os
import secrets as _rnd
from pathlib import Path

from .config import APP_ID, CONFIG_DIR

try:
    import gi

    gi.require_version("Secret", "1")
    from gi.repository import Secret

    _SCHEMA = Secret.Schema.new(
        APP_ID,
        Secret.SchemaFlags.NONE,
        {"email": Secret.SchemaAttributeType.STRING},
    )
except (ImportError, ValueError):  # libsecret nicht installiert
    Secret = None
    _SCHEMA = None

CONFIG_FILE = CONFIG_DIR / "config.json"
FALLBACK_TOKEN_FILE = CONFIG_DIR / "token"


def _load_config() -> dict:
    try:
        return json.loads(CONFIG_FILE.read_text())
    except (OSError, ValueError):
        return {}


def _save_config(cfg: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE.write_text(json.dumps(cfg, indent=2))


def get_setting(key, default=None):
    return _load_config().get(key, default)


def set_setting(key, value) -> None:
    cfg = _load_config()
    cfg[key] = value
    _save_config(cfg)


def android_id() -> str:
    """Stabile, zufällige Geräte-ID (16 Hex-Zeichen) für diese Installation."""
    aid = get_setting("android_id")
    if not aid:
        aid = _rnd.token_hex(8)
        set_setting("android_id", aid)
    return aid


def get_email() -> str | None:
    return get_setting("email")


def store_token(email: str, token: str) -> None:
    set_setting("email", email)
    if Secret is not None:
        try:
            Secret.password_store_sync(
                _SCHEMA,
                {"email": email},
                Secret.COLLECTION_DEFAULT,
                f"Google Keep ({email})",
                token,
                None,
            )
            FALLBACK_TOKEN_FILE.unlink(missing_ok=True)
            return
        except Exception:  # Schlüsselbund nicht erreichbar
            pass
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    fd = os.open(FALLBACK_TOKEN_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(token)


def load_token(email: str) -> str | None:
    if Secret is not None:
        try:
            tok = Secret.password_lookup_sync(_SCHEMA, {"email": email}, None)
            if tok:
                return tok
        except Exception:
            pass
    try:
        return Path(FALLBACK_TOKEN_FILE).read_text().strip() or None
    except OSError:
        return None


def clear(email: str | None) -> None:
    if email and Secret is not None:
        try:
            Secret.password_clear_sync(_SCHEMA, {"email": email}, None)
        except Exception:
            pass
    FALLBACK_TOKEN_FILE.unlink(missing_ok=True)
    cfg = _load_config()
    cfg.pop("email", None)
    _save_config(cfg)
