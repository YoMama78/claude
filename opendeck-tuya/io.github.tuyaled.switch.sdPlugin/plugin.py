#!/usr/bin/env python3
"""OpenDeck-/Stream-Deck-Plugin: Tuya- und Tapo-Geräte und Gruppen ein- und ausschalten.

Nutzt die Geräteliste, Local Keys und Anmeldung der LED-Steuerung
(~/.config/tuya-led/) und deren Tuya-Code (~/.local/share/tuya-led/).
"""

import argparse
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP_DIR = Path.home() / ".local/share/tuya-led"
POLL_SECONDS = 15

logging.basicConfig(filename=HERE / "plugin.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("tuya-switch")

sys.path.insert(0, str(APP_DIR))
try:
    import websocket  # python3-websocket-client
    from tuya_led import config
    from tuya_led.backend import GenericDevice, Light, make_account
    from tuya_led.devices import build_device, group_members, kind_of, member_is_on, member_set
except Exception:  # noqa: BLE001
    log.exception("Abhängigkeit fehlt – ist die LED-Steuerung installiert und "
                  "python3-websocket-client vorhanden?")
    raise


class TuyaSwitchPlugin:
    def __init__(self, port: int, uuid: str, register_event: str):
        self.ws = websocket.create_connection(f"ws://127.0.0.1:{port}")
        self._send_lock = threading.Lock()
        self.send({"event": register_event, "uuid": uuid})
        self.accounts: dict = {}
        self.devices: dict = {}
        self.groups: dict = {}
        self.contexts: dict = {}      # context -> settings
        self.actions: dict = {}       # context -> action-UUID
        self.last_shown: dict = {}    # context -> (state, title)
        self.refreshed: set = set()   # Geräte, die schon einmal abgefragt wurden
        self.load_devices()
        threading.Thread(target=self.init_accounts, daemon=True).start()
        threading.Thread(target=self.poll_loop, daemon=True).start()

    # ---------------- Kommunikation mit OpenDeck ----------------
    def send(self, msg: dict):
        with self._send_lock:
            self.ws.send(json.dumps(msg))

    def set_state(self, ctx, on: bool):
        self.send({"event": "setState", "context": ctx, "payload": {"state": 1 if on else 0}})

    def set_title(self, ctx, title: str):
        self.send({"event": "setTitle", "context": ctx, "payload": {"title": title, "target": 0}})

    def alert(self, ctx):
        self.send({"event": "showAlert", "context": ctx})

    # ---------------- Geräte ----------------
    def load_devices(self):
        data = config.load_devices()
        for dev_id in list(self.devices):
            if dev_id not in data:
                self.devices.pop(dev_id)
        for dev_id, info in data.items():
            self.devices[dev_id] = build_device(dev_id, info, self.accounts,
                                                existing=self.devices.get(dev_id),
                                                on_error=self.on_device_error)
        self.groups = {g["id"]: g for g in config.load_groups()}
        log.info("%d Gerät(e), %d Gruppe(n) geladen", len(self.devices), len(self.groups))

    def init_accounts(self):
        for acc in config.load_accounts():
            try:
                self.accounts[acc["id"]] = make_account(acc)
                log.info("Konto verbunden: %s", acc.get("label") or acc["id"])
            except Exception as exc:  # noqa: BLE001
                log.warning("Konto %s nicht verfügbar: %s", acc.get("label") or acc["id"], exc)
        self.load_devices()  # Geräte mit ihren Konten verknüpfen
        for dev_id in {s.get("device") for s in list(self.contexts.values())}:
            dev = self.devices.get(dev_id)
            if dev:
                threading.Thread(target=self.refresh_device, args=(dev,), daemon=True).start()

    def device_list(self) -> list:
        out = [{"id": f"group:{g['id']}", "name": g["name"], "kind": "group", "channels": []}
               for g in sorted(self.groups.values(), key=lambda g: g["name"].lower())]
        for dev in sorted(self.devices.values(), key=lambda d: d.name.lower()):
            channels = []
            if isinstance(dev, GenericDevice) and len(dev.main_switches()) > 1:
                channels = [{"code": c, "name": dev.label(c)} for c in dev.main_switches()]
            suffix = {"tapo": "Tapo", "wiz": "WiZ", "ledvance": "Ledvance", "xiaomi": "Xiaomi",
                      "govee": "Govee", "nanoleaf": "Nanoleaf"}.get(dev.vendor)
            name = f"{dev.name} ({suffix})" if suffix else dev.name
            out.append({"id": dev.id, "name": name, "kind": kind_of(dev), "channels": channels})
        return out

    # ---------------- Ziele einer Taste: Gerät/Kanal oder ganze Gruppe ----------------
    def targets(self, s: dict):
        """Gibt (Liste von (Gerät, Kanal), Anzeigename) zurück – oder (None, None)."""
        sel = s.get("device") or ""
        if sel.startswith("group:"):
            group = self.groups.get(sel[6:])
            if group is None:
                return None, None
            return group_members(group, self.devices), group["name"]
        dev = self.devices.get(sel)
        if dev is None:
            return None, None
        return [(dev, s.get("channel") or None)], dev.name

    def on_device_error(self, dev, msg):
        log.warning("%s", msg)
        for ctx, s in list(self.contexts.items()):
            members, _name = self.targets(s)
            if members and any(d is dev for d, _c in members):
                self.alert(ctx)
        threading.Timer(1.0, self.refresh_device, args=(dev,)).start()

    def refresh_device(self, dev):
        try:
            dev.refresh()
        except Exception:  # noqa: BLE001
            log.exception("Aktualisieren von %s fehlgeschlagen", dev.name)
        self.refreshed.add(dev.id)
        self.update_keys(dev)

    def update_keys(self, dev=None, force=False):
        for ctx, s in list(self.contexts.items()):
            members, name = self.targets(s)
            if not members or (dev is not None and not any(d is dev for d, _c in members)):
                continue
            on = any(member_is_on(d, c) for d, c in members)
            show = s.get("show_title", True)
            title = name if show else ""
            offline = all(d.id in self.refreshed and not d.state.online for d, _c in members)
            if show and offline:
                title = f"{name}\n(offline)"
            if force or self.last_shown.get(ctx) != (on, title):
                self.set_state(ctx, on)
                self.set_title(ctx, title)
                self.last_shown[ctx] = (on, title)

    @staticmethod
    def unique(members) -> list:
        """Geräte einer Mitgliederliste ohne Doppelte (nach ID)."""
        return list({d.id: d for d, _c in members or []}.values())

    def used_devices(self) -> list:
        out = {}
        for s in list(self.contexts.values()):
            members, _name = self.targets(s)
            for d in self.unique(members):
                out[d.id] = d
        return list(out.values())

    def poll_loop(self):
        while True:
            time.sleep(POLL_SECONDS)
            self.groups = {g["id"]: g for g in config.load_groups()}
            for dev in self.used_devices():
                threading.Thread(target=self.refresh_device, args=(dev,), daemon=True).start()

    # ---------------- Ereignisse ----------------
    def handle(self, msg: dict):
        event, ctx = msg.get("event"), msg.get("context")
        payload = msg.get("payload") or {}

        if event in ("willAppear", "didReceiveSettings"):
            self.contexts[ctx] = payload.get("settings") or {}
            self.actions[ctx] = msg.get("action")
            self.last_shown.pop(ctx, None)
            members, _name = self.targets(self.contexts[ctx])
            if not members:
                self.set_state(ctx, False)
                self.set_title(ctx, "Gerät\nwählen")
            else:
                self.update_keys(members[0][0], force=True)
                for d in self.unique(members):
                    threading.Thread(target=self.refresh_device, args=(d,), daemon=True).start()

        elif event == "willDisappear":
            self.contexts.pop(ctx, None)
            self.last_shown.pop(ctx, None)

        elif event == "keyDown":
            s = self.contexts.get(ctx) or payload.get("settings") or {}
            members, name = self.targets(s)
            if not members:
                self.alert(ctx)
                return
            mode = s.get("mode", "toggle")
            any_on = any(member_is_on(d, c) for d, c in members)
            target = {"on": True, "off": False}.get(mode, not any_on)
            log.info("%s → %s", name, "an" if target else "aus")
            for d, c in members:
                member_set(d, c, target)
            self.update_keys(members[0][0])
            for d in self.unique(members):
                threading.Timer(2.0, self.refresh_device, args=(d,)).start()

        elif event in ("propertyInspectorDidAppear", "sendToPlugin"):
            if payload.get("cmd") == "reload":
                self.load_devices()
            self.send({"event": "sendToPropertyInspector", "context": ctx,
                       "action": msg.get("action") or self.actions.get(ctx),
                       "payload": {"devices": self.device_list()}})

    def run(self):
        while True:
            try:
                raw = self.ws.recv()
            except Exception:  # noqa: BLE001 – Verbindung beendet → Plugin beenden
                log.info("Verbindung zu OpenDeck beendet")
                return
            if not raw:
                return
            try:
                self.handle(json.loads(raw))
            except Exception:  # noqa: BLE001
                log.exception("Fehler beim Verarbeiten: %s", raw[:300])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("-port", type=int, required=True)
    parser.add_argument("-pluginUUID", required=True)
    parser.add_argument("-registerEvent", required=True)
    parser.add_argument("-info", default="{}")
    args, _ = parser.parse_known_args()
    log.info("Start (pid %d)", os.getpid())
    TuyaSwitchPlugin(args.port, args.pluginUUID, args.registerEvent).run()


if __name__ == "__main__":
    main()
