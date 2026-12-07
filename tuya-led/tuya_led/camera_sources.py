"""Woher das Live-Bild einer Kamera kommt – ohne GTK/GStreamer, für App und Videofenster.

* Tuya/Smart Life: kurzlebiger Stream-Link aus der Cloud (über das verbundene Konto).
* TP-Link Tapo:     RTSP direkt im Heimnetz mit dem Kamerakonto aus der Tapo-App
                    (rtsp://benutzer:passwort@IP:554/stream1 = HD, stream2 = SD).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
from urllib.parse import quote

from . import config
from .backend import make_account

EXTERNAL_PLAYERS = ("celluloid", "mpv", "vlc", "totem", "ffplay")   # ffplay zuletzt: s. u.

# Live-Bild ohne Vorpuffer: mpv (und Celluloid, das auf mpv aufbaut) puffert Netzwerkstreams
# sonst mehrere Sekunden. Das Profil „low-latency“ gibt es in mpv seit Version 0.34.
PLAYER_ARGS = {
    "celluloid": ["--mpv-profile=low-latency", "--mpv-cache=no"],
    "mpv": ["--profile=low-latency", "--cache=no"],
    "vlc": ["--network-caching=300"],
    "ffplay": ["-fflags", "nobuffer", "-flags", "low_delay", "-framedrop"],
}
TAPO_QUALITIES = [("stream1", "Hoch (HD)"), ("stream2", "Niedrig (SD)")]


class TapoCameraSource:
    """RTSP-Quelle einer Tapo-Kamera. Ersatzweise („hls“) wird der SD-Stream genutzt."""
    fallback_name = "SD"

    def __init__(self, info: dict):
        self.ip = info.get("ip", "")
        self.user = info.get("camera_user", "")
        self.password = info.get("camera_password", "")
        self.quality = info.get("camera_quality", "stream1")

    def stream_url(self, _dev_id: str, stream_type: str = "rtsp") -> str:
        if not self.ip:
            raise RuntimeError("Die IP-Adresse der Kamera ist unbekannt. In der App auf ↻ klicken "
                               "oder sie auf der Kameraseite unter „Verbindung“ eintragen.")
        if not self.user or not self.password:
            raise RuntimeError("Für das Live-Bild braucht die Tapo-Kamera ein Kamerakonto. In der "
                               "Tapo-App unter Kamera → Einstellungen → Erweiterte Einstellungen → "
                               "Kamerakonto anlegen und auf der Kameraseite der LED-Steuerung "
                               "eintragen.")
        stream = self.quality if stream_type == "rtsp" else "stream2"
        return (f"rtsp://{quote(self.user, safe='')}:{quote(self.password, safe='')}"
                f"@{self.ip}:554/{stream}")


def load_camera(device_id: str):
    """(Name, Quelle mit stream_url()) einer Kamera aus der Konfiguration der App."""
    info = config.load_devices().get(device_id, {})
    name = info.get("name", device_id)
    if info.get("vendor") == "tapo":
        return name, TapoCameraSource(info)
    accounts = config.load_accounts()
    acc = next((a for a in accounts if a["id"] == info.get("account")), None)
    if acc is None:  # alte Einträge ohne Konto: erstes Tuya-Konto
        acc = next((a for a in accounts if a.get("mode") != "tapo"), None)
    if acc is None:
        raise RuntimeError("Für das Live-Bild muss die Kamera zu einem verbundenen Smart-Life- "
                           "oder Tuya-Konto gehören (Menü → Konten).")
    return name, make_account(acc)


class TapoPTZ:
    """Schwenken/Neigen einer Tapo-Kamera über python-kasa (braucht Drittanbieter-Kompatibilität)."""
    STEP = 15

    def __init__(self, account, ip: str):
        self.account, self.ip = account, ip

    def supported(self) -> bool:
        from .tapo import ptz_supported
        try:
            return bool(self.account.run(ptz_supported, self.ip))
        except Exception:  # noqa: BLE001
            return False

    def move(self, dx: int, dy: int) -> None:
        from .tapo import ptz_move
        self.account.run(lambda dev: ptz_move(dev, dx * self.STEP, dy * self.STEP), self.ip)


def load_ptz(device_id: str):
    """TapoPTZ für eine vollwertig erkannte Tapo-Kamera, sonst None."""
    info = config.load_devices().get(device_id, {})
    if info.get("vendor") != "tapo" or info.get("camera_only") or not info.get("ip"):
        return None
    acc = next((a for a in config.load_accounts()
                if a["id"] == info.get("account") or (not info.get("account") and a.get("mode") == "tapo")),
               None)
    if acc is None or acc.get("mode") != "tapo":
        return None
    return TapoPTZ(make_account(acc), info["ip"])


def redact(url: str) -> str:
    """Zugangsdaten und Parameter aus einem Stream-Link fürs Log entfernen."""
    scheme, sep, rest = url.partition("://")
    host = rest.split("@")[-1].split("?")[0]
    return f"{scheme}{sep}{host}"


def find_player() -> str | None:
    return next((p for p in EXTERNAL_PLAYERS if shutil.which(p)), None)


def _private_playlist(url: str) -> str:
    """Stream-Link in eine nur für den Benutzer lesbare Wiedergabeliste schreiben.

    Auf der Befehlszeile stünde das Kamerakennwort bzw. der Cloud-Token in der Prozessliste
    (ps, /proc/…/cmdline), die alle Benutzer des Rechners lesen können.
    """
    base = os.environ.get("XDG_RUNTIME_DIR") or None
    fd, path = tempfile.mkstemp(prefix="tuya-led-", suffix=".m3u", dir=base)   # Rechte 0600
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(f"#EXTM3U\n{url}\n")

    def remove():
        try:
            os.unlink(path)
        except OSError:
            pass
    threading.Timer(60, remove).start()   # der Player hat die Liste bis dahin gelesen
    return path


def open_in_player(url: str) -> str:
    player = find_player()
    if player is None:
        raise RuntimeError("Kein externer Player gefunden – z. B. mpv, Celluloid oder VLC installieren.")
    if not url.lower().startswith(("rtsp://", "rtsps://", "http://", "https://")):
        raise RuntimeError("Unerwarteter Stream-Link – Wiedergabe abgebrochen")
    # ffplay kennt keine Wiedergabelisten; alle anderen Player bekommen den Link verdeckt
    arg = url if player == "ffplay" else _private_playlist(url)
    subprocess.Popen([player, *PLAYER_ARGS.get(player, []), arg], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    return player
