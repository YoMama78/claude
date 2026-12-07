"""Zugangsdaten im Schlüsselbund statt in den JSON-Dateien.

Genutzt wird der Secret Service von freedesktop.org über libsecret – unter GNOME ist das
der GNOME-Schlüsselbund (in „Passwörter und Verschlüsselungsschlüssel“/Seahorse sichtbar),
unter KDE KWallet. Der Schlüsselbund wird mit dem Anmeldekennwort verschlüsselt und beim
Anmelden entsperrt.

Abgelegt werden zwei Einträge je Konfigurationsordner:
  „LED-Steuerung – Konten“  Kennwörter, Secrets und Tokens der Konten (account.json)
  „LED-Steuerung – Geräte“  Local Keys, Gerätetokens, Kamerakennwörter (devices.json)

Die JSON-Dateien behalten alles andere; Einträge, deren Geheimnisse im Schlüsselbund
liegen, tragen dort das Feld „_secrets“: „keyring“.

Ist kein Schlüsselbund erreichbar (kein libsecret, keine D-Bus-Sitzung, z. B. per SSH),
bleiben die Geheimnisse wie bisher in den Dateien (nur für den eigenen Benutzer lesbar).
Mit TUYA_LED_NO_KEYRING=1 schreibt die App sie bewusst zurück in die Dateien.
"""

from __future__ import annotations

import json
import logging
import os
import threading

log = logging.getLogger("tuya-led")

MARK = "_secrets"
ACCOUNT_FIELDS = ("password", "access_secret", "token_info", "signing_key")
DEVICE_FIELDS = ("key", "camera_password")
LABELS = {"accounts": "LED-Steuerung – Konten", "devices": "LED-Steuerung – Geräte"}

_lock = threading.Lock()
_secret = None          # gi.repository.Secret oder False, wenn nicht nutzbar
_schema = None
_cache: dict = {}       # kind -> (Dateistempel, {id: {feld: wert}})


def disabled() -> bool:
    return os.environ.get("TUYA_LED_NO_KEYRING", "").strip() not in ("", "0")


def _lib():
    """libsecret laden und prüfen, ob ein Secret Service läuft (einmal je Prozess)."""
    global _secret, _schema
    if _secret is None:
        try:
            import gi
            gi.require_version("Secret", "1")
            from gi.repository import Secret
            Secret.Service.get_sync(Secret.ServiceFlags.NONE, None)   # läuft ein Dienst?
            _schema = Secret.Schema.new(
                "io.github.TuyaLED", Secret.SchemaFlags.NONE,
                {"kind": Secret.SchemaAttributeType.STRING,
                 "config": Secret.SchemaAttributeType.STRING})
            _secret = Secret
        except Exception as exc:  # noqa: BLE001
            log.info("Kein Schlüsselbund verfügbar, Zugangsdaten bleiben in den Dateien: %s", exc)
            _secret = False
    return _secret or None


def available() -> bool:
    return _lib() is not None


def writing_enabled() -> bool:
    return not disabled() and available()


def _attrs(kind: str, config_dir) -> dict:
    return {"kind": kind, "config": str(config_dir)}


def load(kind: str, config_dir, stamp=None) -> dict | None:
    """{id: {feld: wert}} aus dem Schlüsselbund; {} wenn kein Eintrag, None bei Fehler."""
    with _lock:
        hit = _cache.get(kind)
        if stamp is not None and hit and hit[0] == stamp:
            return hit[1]
        lib = _lib()
        if lib is None:
            return None
        try:
            raw = lib.password_lookup_sync(_schema, _attrs(kind, config_dir), None)
        except Exception as exc:  # noqa: BLE001   z. B. gesperrt und Entsperren abgebrochen
            log.warning("Schlüsselbund nicht lesbar (%s): %s", LABELS[kind], exc)
            return None
        try:
            data = json.loads(raw) if raw else {}
        except ValueError:
            log.warning("Schlüsselbund-Eintrag „%s“ ist beschädigt", LABELS[kind])
            return None
        if not isinstance(data, dict):
            return None
        _cache[kind] = (stamp, data)
        return data


def store(kind: str, config_dir, data: dict) -> bool:
    """Alle Geheimnisse einer Art speichern (leeres dict löscht den Eintrag)."""
    with _lock:
        lib = _lib()
        if lib is None:
            return False
        try:
            if data:
                ok = lib.password_store_sync(_schema, _attrs(kind, config_dir),
                                             lib.COLLECTION_DEFAULT, LABELS[kind],
                                             json.dumps(data, ensure_ascii=False), None)
            else:
                lib.password_clear_sync(_schema, _attrs(kind, config_dir), None)
                ok = True
        except Exception as exc:  # noqa: BLE001
            log.warning("Schlüsselbund nicht beschreibbar (%s): %s", LABELS[kind], exc)
            return False
        _cache.pop(kind, None)
        return bool(ok)


def split(entry: dict, fields) -> tuple[dict, dict]:
    """(Eintrag ohne Geheimnisse, Geheimnisse) – leere Werte zählen nicht als Geheimnis."""
    secret = {k: entry[k] for k in fields if entry.get(k) not in (None, "", {})}
    public = {k: v for k, v in entry.items() if k not in secret}
    return public, secret
