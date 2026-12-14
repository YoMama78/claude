"""Verbindung zu Google Keep über gkeepapi.

Alle Änderungen am Datenmodell laufen über ``mutate()`` im GTK-Hauptthread.
Der Abgleich mit Google läuft in einem eigenen Thread; solange er läuft,
werden Änderungen zurückgehalten und direkt danach angewendet. So gehen
keine Eingaben verloren, auch wenn während des Syncs getippt wird.
"""

import json
import threading
import traceback

import gkeepapi
import gpsoauth
from gi.repository import GLib, GObject

from . import credentials
from .config import DATA_DIR, STATE_FILE

ColorValue = gkeepapi.node.ColorValue

SYNC_DELAY_MS = 1500  # Wartezeit nach der letzten Änderung
AUTO_SYNC_S = 60  # regelmäßiger Abgleich


def exchange_oauth_token(email: str, oauth_token: str) -> str:
    """Tauscht den einmaligen oauth_token gegen einen dauerhaften Master-Token."""
    resp = gpsoauth.exchange_token(email, oauth_token.strip(), credentials.android_id())
    token = resp.get("Token")
    if not token:
        raise RuntimeError(resp.get("Error") or json.dumps(resp))
    return token


class KeepBackend(GObject.Object):
    __gsignals__ = {
        "sync-started": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "synced": (GObject.SignalFlags.RUN_FIRST, None, ()),
        "sync-failed": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        "login-done": (GObject.SignalFlags.RUN_FIRST, None, (bool, str)),
        "changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self):
        super().__init__()
        self.keep = gkeepapi.Keep()
        self.email = None
        self.logged_in = False
        self.syncing = False
        self.online = False
        self._queue = []
        self._sync_timer = 0
        self._sync_again = False
        self._auto_timer = 0
        self._restore_cache()

    # ---------------------------------------------------------------- Cache
    def _restore_cache(self):
        try:
            state = json.loads(STATE_FILE.read_text())
            self.keep.restore(state)
        except (OSError, ValueError, KeyError):
            pass
        except Exception:
            traceback.print_exc()

    def save_cache(self):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            tmp = STATE_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.keep.dump()))
            tmp.chmod(0o600)
            tmp.replace(STATE_FILE)
        except Exception:
            traceback.print_exc()

    def clear_cache(self):
        STATE_FILE.unlink(missing_ok=True)
        self.keep = gkeepapi.Keep()

    # ---------------------------------------------------------------- Login
    def has_saved_login(self) -> bool:
        email = credentials.get_email()
        return bool(email and credentials.load_token(email))

    def login_saved(self):
        email = credentials.get_email()
        token = credentials.load_token(email) if email else None
        if not token:
            self.emit("login-done", False, "Kein gespeichertes Konto gefunden.")
            return
        self.login(email, token, store=False)

    def login(self, email: str, master_token: str, store: bool = True):
        self.syncing = True
        self.emit("sync-started")

        def work():
            try:
                self.keep.authenticate(
                    email,
                    master_token,
                    state=None,
                    sync=True,
                    device_id=credentials.android_id(),
                )
                err = None
            except Exception as e:  # LoginException, Netzwerkfehler …
                traceback.print_exc()
                err = _describe(e)
            GLib.idle_add(done, err)

        def done(err):
            self.syncing = False
            if err is None:
                if store:
                    credentials.store_token(email, master_token)
                self.email = email
                self.logged_in = True
                self.online = True
                self.save_cache()
                self._start_auto_sync()
                self.emit("login-done", True, "")
                self._after_sync()
            else:
                self.online = False
                self.emit("login-done", False, err)
            return False

        threading.Thread(target=work, daemon=True).start()

    def logout(self):
        credentials.clear(self.email or credentials.get_email())
        if self._auto_timer:
            GLib.source_remove(self._auto_timer)
            self._auto_timer = 0
        self.logged_in = False
        self.email = None
        self.clear_cache()
        self.emit("changed")

    # ---------------------------------------------------------- Änderungen
    def mutate(self, fn, then=None):
        """Führt eine Änderung am Modell aus (ggf. nach laufendem Sync)."""
        if self.syncing:
            self._queue.append((fn, then))
            return
        try:
            fn()
        except Exception:
            traceback.print_exc()
        if then:
            then()
        self.schedule_sync()

    def _drain_queue(self):
        queue, self._queue = self._queue, []
        for fn, then in queue:
            try:
                fn()
            except Exception:
                traceback.print_exc()
            if then:
                then()
        return bool(queue)

    # ------------------------------------------------------------------ Sync
    def schedule_sync(self, delay_ms: int = SYNC_DELAY_MS):
        self.save_cache()
        if not self.logged_in:
            return
        if self._sync_timer:
            GLib.source_remove(self._sync_timer)
        self._sync_timer = GLib.timeout_add(delay_ms, self._sync_timeout)

    def _sync_timeout(self):
        self._sync_timer = 0
        self.sync()
        return False

    def _start_auto_sync(self):
        if not self._auto_timer:
            self._auto_timer = GLib.timeout_add_seconds(AUTO_SYNC_S, self._auto)

    def _auto(self):
        if self.logged_in and not self.syncing:
            self.sync()
        return True

    def has_local_changes(self) -> bool:
        try:
            return bool(list(self.keep._findDirtyNodes()))
        except Exception:
            return True

    def sync(self, on_done=None):
        if not self.logged_in:
            return
        if self.syncing:
            self._sync_again = True
            return
        self.syncing = True
        self.emit("sync-started")

        def work():
            try:
                self.keep.sync()
                err = None
            except Exception as e:
                traceback.print_exc()
                err = _describe(e)
            GLib.idle_add(done, err)

        def done(err):
            self.syncing = False
            if err is None:
                self.online = True
                self.save_cache()
            else:
                self.online = False
                self.emit("sync-failed", err)
            self._after_sync()
            if on_done:
                on_done(err)
            return False

        threading.Thread(target=work, daemon=True).start()

    def _after_sync(self):
        had_queue = self._drain_queue()
        self.emit("synced")
        if had_queue or self._sync_again:
            self._sync_again = False
            self.schedule_sync(300)

    # -------------------------------------------------------------- Abfragen
    def notes(self):
        try:
            return [n for n in self.keep.all() if not n.deleted]
        except Exception:
            return []

    def labels(self):
        try:
            return sorted(self.keep.labels(), key=lambda l: l.name.lower())
        except Exception:
            return []

    def get(self, node_id):
        try:
            return self.keep.get(node_id)
        except Exception:
            return None

    def create_note(self, is_list: bool):
        if is_list:
            node = self.keep.createList("", [])
        else:
            node = self.keep.createNote("", "")
        self.schedule_sync()
        return node

    def create_label(self, name: str):
        return self.keep.createLabel(name)


def _describe(e: Exception) -> str:
    name = type(e).__name__
    msg = str(e) or name
    if "BadAuthentication" in msg or name == "LoginException":
        return (
            "Anmeldung bei Google fehlgeschlagen. Der gespeicherte Token ist "
            f"ungültig oder abgelaufen – bitte neu anmelden. ({msg})"
        )
    if "ConnectionError" in name or "Timeout" in name or "Max retries" in msg:
        return "Keine Verbindung zu Google. Änderungen bleiben lokal gespeichert."
    return msg
