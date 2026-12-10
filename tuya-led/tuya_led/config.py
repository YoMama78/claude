"""Speichern von Zugangsdaten und Geräteliste unter ~/.config/tuya-led/."""

import json
import logging
import os
import threading
from pathlib import Path

from . import keyring_store as keyring

log = logging.getLogger("tuya-led")

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "tuya-led"
ACCOUNT_FILE = CONFIG_DIR / "account.json"
DEVICES_FILE = CONFIG_DIR / "devices.json"

REGIONS = [
    ("eu", "Mitteleuropa (eu)"),
    ("eu-w", "Westeuropa (eu-w)"),
    ("us", "USA West (us)"),
    ("us-e", "USA Ost (us-e)"),
    ("cn", "China (cn)"),
    ("in", "Indien (in)"),
]


def _read(path: Path, default):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write(path: Path, data) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(CONFIG_DIR, 0o700)
    tmp = path.with_suffix(".tmp")
    try:
        tmp.unlink()                # nie in eine fremde/verlinkte Datei schreiben
    except FileNotFoundError:
        pass
    # Datei nur für den eigenen Benutzer lesbar anlegen (kann Secrets/Local Keys enthalten)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def harden_permissions() -> None:
    """Ordner 0700 und Dateien 0600 – auch für Dateien älterer Versionen oder aus Backups."""
    if not CONFIG_DIR.is_dir():
        return
    try:
        os.chmod(CONFIG_DIR, 0o700)
        for p in CONFIG_DIR.iterdir():
            if p.is_file() and not p.is_symlink() and p.stat().st_mode & 0o077:
                os.chmod(p, 0o600)
    except OSError as exc:
        log.warning("Rechte im Konfigurationsordner nicht anpassbar: %s", exc)


# --------------------------------------------------------------------------- #
# Geheimnisse (Kennwörter, Tokens, Local Keys) im Schlüsselbund – siehe keyring_store
# --------------------------------------------------------------------------- #
def _stamp(path: Path):
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return None


def _reveal(kind: str, items: dict, path: Path) -> None:
    """Geheimnisse aus dem Schlüsselbund in die Einträge (mit „_secrets“) einsetzen."""
    if not any(isinstance(e, dict) and e.get(keyring.MARK) for e in items.values()):
        return
    blob = keyring.load(kind, CONFIG_DIR, _stamp(path))
    if blob is None:
        return      # Schlüsselbund gesperrt/nicht da: Einträge ohne Geheimnisse, Markierung bleibt
    for item_id, entry in items.items():
        if isinstance(entry, dict) and entry.get(keyring.MARK):
            for k, v in (blob.get(item_id) or {}).items():
                if entry.get(k) in (None, "", {}):
                    entry[k] = v


def _conceal(kind: str, items: dict, fields) -> dict:
    """Einträge für die Datei: Geheimnisse in den Schlüsselbund, sonst wie bisher in die Datei."""
    def in_file():
        out = {}
        for item_id, entry in items.items():
            entry = dict(entry)
            if keyring.split(entry, fields)[1]:
                entry.pop(keyring.MARK, None)       # Geheimnisse stehen jetzt in der Datei
            out[item_id] = entry
        return out

    if not keyring.writing_enabled():
        out = in_file()
        if keyring.disabled() and keyring.available() \
                and not any(e.get(keyring.MARK) for e in out.values()):
            keyring.store(kind, CONFIG_DIR, {})     # alles zurück in der Datei: Eintrag löschen
        return out
    old = keyring.load(kind, CONFIG_DIR)
    if old is None:
        return in_file()
    blob, out = {}, {}
    for item_id, entry in items.items():
        public, secret = keyring.split(entry, fields)
        if secret:
            blob[item_id] = secret
            public[keyring.MARK] = "keyring"
        elif entry.get(keyring.MARK) and item_id in old:
            blob[item_id] = old[item_id]            # (noch) nicht gelesen – unverändert behalten
            public[keyring.MARK] = "keyring"
        else:
            public.pop(keyring.MARK, None)
        out[item_id] = public
    if blob != old and not keyring.store(kind, CONFIG_DIR, blob):
        return in_file()
    return out


def secrets_location() -> str:
    """„keyring“, „file“ oder „mixed“ – für die Anzeige unter „Konten“."""
    marked = plain = 0
    for kind, path, fields in (("accounts", ACCOUNT_FILE, keyring.ACCOUNT_FIELDS),
                               ("devices", DEVICES_FILE, keyring.DEVICE_FIELDS)):
        raw = _read(path, {})
        entries = raw.get("accounts", []) if kind == "accounts" and isinstance(raw, dict) else \
            (list(raw.values()) if isinstance(raw, dict) else [])
        for e in entries:
            if not isinstance(e, dict):
                continue
            if keyring.split(e, fields)[1]:
                plain += 1
            elif e.get(keyring.MARK):
                marked += 1
    if plain and marked:
        return "mixed"
    return "file" if plain else "keyring" if marked else ("keyring" if keyring.writing_enabled()
                                                          else "file")


def migrate_secrets() -> None:
    """Beim Start: Geheimnisse aus den Dateien in den Schlüsselbund verschieben (oder zurück)."""
    harden_permissions()
    want_keyring = keyring.writing_enabled()
    loc = secrets_location()
    if (want_keyring and loc != "keyring") or (keyring.disabled() and loc != "file"):
        with _lock:
            save_accounts(load_accounts())
            save_devices(load_devices())
        log.info("Zugangsdaten liegen jetzt %s", "im Schlüsselbund" if want_keyring
                 else "in den Konfigurationsdateien")


# --------------------------------------------------------------------------- #
# Konten: {"accounts": [ {id, mode, label, …}, … ]}
#   mode = "smartlife" | "developer" | "tapo"
# --------------------------------------------------------------------------- #
_lock = threading.Lock()


def has_account(acc: dict) -> bool:
    mode = acc.get("mode", "developer")
    if acc.get(keyring.MARK):
        return True                 # Geheimnisse im Schlüsselbund (evtl. gerade gesperrt)
    if mode == "smartlife":
        return bool(acc.get("token_info"))
    if mode == "tapo":
        return bool(acc.get("username"))
    if mode in ("wiz", "ledvance", "xiaomi", "govee", "nanoleaf"):   # rein lokal
        return True
    return bool(acc.get("access_id"))


LOCAL_VENDORS = ("tapo", "wiz", "ledvance", "xiaomi", "govee", "nanoleaf")


def vendor_of(acc: dict) -> str:
    mode = acc.get("mode")
    return mode if mode in LOCAL_VENDORS else "tuya"


def default_label(acc: dict) -> str:
    mode = acc.get("mode", "developer")
    if mode == "smartlife":
        return acc.get("username") or "Smart-Life-Konto"
    if mode == "tapo":
        return acc.get("username") or "Tapo-Konto"
    if mode == "wiz":
        return "WiZ"
    if mode == "ledvance":
        return "Ledvance"
    if mode == "xiaomi":
        return "Xiaomi"
    if mode == "govee":
        return "Govee"
    if mode == "nanoleaf":
        return "Nanoleaf"
    return "Tuya-Developer-Projekt"


def load_accounts() -> list[dict]:
    data = _read(ACCOUNT_FILE, {})
    if isinstance(data, dict) and isinstance(data.get("accounts"), list):
        accounts = [a for a in data["accounts"] if isinstance(a, dict) and a.get("id")]
        _reveal("accounts", {a["id"]: a for a in accounts}, ACCOUNT_FILE)
        return [a for a in accounts if has_account(a)]
    # altes Format (Version ≤ 1.3): genau ein Tuya-Konto direkt in der Datei
    if isinstance(data, dict) and has_account(data):
        acc = dict(data)
        acc.setdefault("mode", "developer")
        acc["id"] = "tuya1"
        acc.setdefault("label", default_label(acc))
        return [acc]
    return []


def save_accounts(accounts: list[dict]) -> None:
    items = {a["id"]: a for a in accounts}
    out = _conceal("accounts", items, keyring.ACCOUNT_FIELDS)
    _write(ACCOUNT_FILE, {"accounts": [out[a["id"]] for a in accounts]})


def add_account(acc: dict) -> dict:
    """Speichert ein neues Konto und gibt es (mit id/label) zurück."""
    with _lock:
        accounts = load_accounts()
        used = {a["id"] for a in accounts}
        prefix = vendor_of(acc)
        n = 1
        while f"{prefix}{n}" in used:
            n += 1
        acc = dict(acc, id=f"{prefix}{n}")
        if not acc.get("label"):
            acc["label"] = default_label(acc)
        accounts.append(acc)
        save_accounts(accounts)
    return acc


def remove_account(acc_id: str) -> None:
    with _lock:
        save_accounts([a for a in load_accounts() if a["id"] != acc_id])


def developer_account(access_id: str, access_secret: str, region: str, label: str = "") -> dict:
    return {"mode": "developer", "access_id": access_id.strip(),
            "access_secret": access_secret.strip(), "region": region, "label": label.strip()}


def smartlife_account(user_code: str, info: dict, label: str = "") -> dict:
    return {
        "mode": "smartlife",
        "label": label.strip(),
        "user_code": user_code.strip(),
        "terminal_id": info["terminal_id"],
        "endpoint": info["endpoint"],
        "username": info.get("username", ""),
        "token_info": {k: info[k] for k in
                       ("t", "uid", "expire_time", "access_token", "refresh_token") if k in info},
    }


def tapo_account(username: str, password: str, label: str = "") -> dict:
    return {"mode": "tapo", "username": username.strip(), "password": password, "label": label.strip()}


def wiz_account(signing_key: str = "", label: str = "") -> dict:
    return {"mode": "wiz", "signing_key": signing_key, "label": label.strip()}


def ledvance_account(label: str = "") -> dict:
    return {"mode": "ledvance", "label": label.strip()}


def xiaomi_account(label: str = "") -> dict:
    return {"mode": "xiaomi", "label": label.strip()}


def govee_account(hosts: list | None = None, label: str = "") -> dict:
    return {"mode": "govee", "hosts": list(hosts or []), "label": label.strip()}


def nanoleaf_account(label: str = "") -> dict:
    return {"mode": "nanoleaf", "label": label.strip()}


def update_account(acc_id: str, **fields) -> None:
    """Einzelne Felder eines Kontos ändern (z. B. WiZ-Signierschlüssel)."""
    with _lock:
        accounts = load_accounts()
        for acc in accounts:
            if acc.get("id") == acc_id:
                acc.update(fields)
        save_accounts(accounts)


def update_token(acc_id: str, token_info: dict) -> None:
    """Wird vom Smart-Life-SDK aufgerufen, wenn der Token erneuert wurde."""
    with _lock:
        accounts = load_accounts()
        for acc in accounts:
            if acc.get("id") == acc_id:
                acc["token_info"] = dict(token_info)
        save_accounts(accounts)


def load_devices() -> dict:
    """Gibt {device_id: info} zurück."""
    devices = _read(DEVICES_FILE, {})
    if not isinstance(devices, dict):
        return {}
    _reveal("devices", devices, DEVICES_FILE)
    return devices


def save_devices(devices: dict) -> None:
    _write(DEVICES_FILE, _conceal("devices", devices, keyring.DEVICE_FIELDS))


def update_device(device_id: str, **fields) -> None:
    """Einzelne Felder eines Geräts setzen (z. B. Kamerakonto), Rest bleibt erhalten."""
    with _lock:
        devices = load_devices()
        devices.setdefault(device_id, {}).update(fields)
        save_devices(devices)


# --------------------------------------------------------------------------- #
# Gruppen: {"groups": [ {id, name, members: [{"device": id, "channel": code|null}]} ]}
# --------------------------------------------------------------------------- #
GROUPS_FILE = CONFIG_DIR / "groups.json"


def load_groups() -> list[dict]:
    data = _read(GROUPS_FILE, {})
    groups = data.get("groups", []) if isinstance(data, dict) else []
    return [g for g in groups if g.get("id") and g.get("name")]


def save_groups(groups: list[dict]) -> None:
    _write(GROUPS_FILE, {"groups": groups})


def save_group(group: dict) -> dict:
    """Legt eine Gruppe an (ohne id) oder ersetzt eine bestehende."""
    with _lock:
        groups = load_groups()
        if not group.get("id"):
            used = {g["id"] for g in groups}
            n = 1
            while f"g{n}" in used:
                n += 1
            group = dict(group, id=f"g{n}")
            groups.append(group)
        else:
            groups = [group if g["id"] == group["id"] else g for g in groups]
        save_groups(groups)
    return group


def delete_group(group_id: str) -> None:
    with _lock:
        save_groups([g for g in load_groups() if g["id"] != group_id])


# --------------------------------------------------------------------------- #
# Favoriten: {"favorites": [device_id, …]} – Reihenfolge = Anzeigereihenfolge
# --------------------------------------------------------------------------- #
FAVORITES_FILE = CONFIG_DIR / "favorites.json"


def load_favorites() -> list[str]:
    data = _read(FAVORITES_FILE, {})
    favs = data.get("favorites", []) if isinstance(data, dict) else []
    return [f for f in favs if isinstance(f, str)]


def set_favorite(device_id: str, on: bool) -> list[str]:
    with _lock:
        favs = [f for f in load_favorites() if f != device_id]
        if on:
            favs.append(device_id)
        _write(FAVORITES_FILE, {"favorites": favs})
    return favs


# --------------------------------------------------------------------------- #
# Gemerkte Farben je Lampe: {"colours": {device_id: [[hue, sat], …]}}
# --------------------------------------------------------------------------- #
COLOURS_FILE = CONFIG_DIR / "colours.json"
MAX_SAVED_COLOURS = 8


def load_saved_colours(device_id: str) -> list[list[int]]:
    data = _read(COLOURS_FILE, {})
    cols = (data.get("colours", {}) if isinstance(data, dict) else {}).get(device_id, [])
    return [[int(h), int(s)] for h, s in cols if isinstance(h, (int, float))]


def _save_colours(device_id: str, cols: list) -> None:
    data = _read(COLOURS_FILE, {})
    all_cols = data.get("colours", {}) if isinstance(data, dict) else {}
    all_cols[device_id] = cols
    _write(COLOURS_FILE, {"colours": all_cols})


def add_saved_colour(device_id: str, hue: int, sat: int) -> list[list[int]]:
    with _lock:
        cols = [c for c in load_saved_colours(device_id)
                if abs(c[0] - hue) > 3 or abs(c[1] - sat) > 3]
        cols = (cols + [[int(hue), int(sat)]])[-MAX_SAVED_COLOURS:]
        _save_colours(device_id, cols)
    return cols


def remove_saved_colour(device_id: str, index: int) -> list[list[int]]:
    with _lock:
        cols = load_saved_colours(device_id)
        if 0 <= index < len(cols):
            cols.pop(index)
        _save_colours(device_id, cols)
    return cols


def move_device_refs(old_id: str, new_id: str) -> None:
    """Favorit, Gruppen und gemerkte Farben von einer alten auf eine neue Geräte-ID umziehen."""
    with _lock:
        favs = load_favorites()
        if old_id in favs:
            favs = [new_id if f == old_id else f for f in favs]
            favs = list(dict.fromkeys(favs))   # doppelte entfernen, Reihenfolge behalten
            _write(FAVORITES_FILE, {"favorites": favs})
        groups = load_groups()
        changed = False
        for g in groups:
            for m in g.get("members", []):
                if m.get("device") == old_id:
                    m["device"] = new_id
                    changed = True
        if changed:
            save_groups(groups)
        data = _read(COLOURS_FILE, {})
        cols = data.get("colours", {}) if isinstance(data, dict) else {}
        if old_id in cols:
            cols.setdefault(new_id, cols.pop(old_id))
            _write(COLOURS_FILE, {"colours": cols})


# --------------------------------------------------------------------------- #
# Einstellungen der App (z. B. Design)
# --------------------------------------------------------------------------- #
SETTINGS_FILE = CONFIG_DIR / "settings.json"


def load_settings() -> dict:
    data = _read(SETTINGS_FILE, {})
    return data if isinstance(data, dict) else {}


def save_setting(key: str, value) -> None:
    with _lock:
        data = load_settings()
        data[key] = value
        _write(SETTINGS_FILE, data)
