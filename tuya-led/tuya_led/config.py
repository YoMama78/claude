"""Speichern von Zugangsdaten und Geräteliste unter ~/.config/tuya-led/."""

import json
import os
import threading
from pathlib import Path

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
    # Datei nur für den eigenen Benutzer lesbar anlegen (enthält Secrets/Local Keys)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- #
# Konten: {"accounts": [ {id, mode, label, …}, … ]}
#   mode = "smartlife" | "developer" | "tapo"
# --------------------------------------------------------------------------- #
_lock = threading.Lock()


def has_account(acc: dict) -> bool:
    mode = acc.get("mode", "developer")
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
        return [a for a in data["accounts"] if has_account(a)]
    # altes Format (Version ≤ 1.3): genau ein Tuya-Konto direkt in der Datei
    if isinstance(data, dict) and has_account(data):
        acc = dict(data)
        acc.setdefault("mode", "developer")
        acc["id"] = "tuya1"
        acc.setdefault("label", default_label(acc))
        return [acc]
    return []


def save_accounts(accounts: list[dict]) -> None:
    _write(ACCOUNT_FILE, {"accounts": accounts})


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
    return _read(DEVICES_FILE, {})


def save_devices(devices: dict) -> None:
    _write(DEVICES_FILE, devices)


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
