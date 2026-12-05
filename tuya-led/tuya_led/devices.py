"""Gemeinsame Fabrik für Geräte-Objekte (App und OpenDeck-Plugin)."""

from __future__ import annotations

import socket

from .backend import GenericDevice, Light, device_kind, log
from .ledvance import LedvanceDevice, LedvanceLight
from .tapo import TapoDevice, TapoLight
from .tuya import TuyaDevice, TuyaLight
from .wiz import WizLight, WizSocket
from .xiaomi import XiaomiFan
from .govee import GoveeLight
from .nanoleaf import NanoleafLight


class CameraOnlyDevice(GenericDevice):
    """Kamera nur für das Live-Bild (RTSP). „Erreichbar“ heißt: Videoport 554 antwortet."""
    vendor = "tapo"
    RTSP_PORT = 554

    @property
    def can_local(self) -> bool:
        return bool(self.ip)

    def refresh(self):
        with self._io_lock:
            ok = False
            if self.ip:
                try:
                    with socket.create_connection((self.ip, self.RTSP_PORT), timeout=2):
                        ok = True
                except OSError as exc:
                    log.info("%s: RTSP-Port nicht erreichbar (%s)", self.name, exc)
            self.state.online, self.state.transport = ok, ("lokal" if ok else "")
            return self.state

    def _send(self, changes: dict):
        raise RuntimeError("Diese Kamera lässt sich nur ansehen, nicht schalten.")


def device_class(info: dict):
    if info.get("camera_only"):
        return CameraOnlyDevice
    vendor = info.get("vendor", "tuya")
    is_light = device_kind(info.get("category", "")) == "light"
    if vendor == "tapo":
        return TapoLight if is_light else TapoDevice
    if vendor == "wiz":
        return WizLight if is_light else WizSocket
    if vendor == "ledvance":
        return LedvanceLight if is_light else LedvanceDevice
    if vendor == "xiaomi":
        return XiaomiFan
    if vendor == "govee":
        return GoveeLight
    if vendor == "nanoleaf":
        return NanoleafLight
    return TuyaLight if is_light else TuyaDevice


def resolve_account(info: dict, accounts: dict):
    """Konto-Objekt für ein Gerät. Alte Einträge ohne Konto → erstes passendes Konto."""
    acc_id = info.get("account")
    if acc_id:
        return accounts.get(acc_id)
    vendor = info.get("vendor", "tuya")
    return next((a for a in accounts.values() if getattr(a, "vendor", "tuya") == vendor), None)


def build_device(dev_id: str, info: dict, accounts: dict, existing=None, on_error=None):
    cls = device_class(info)
    dev = existing if type(existing) is cls else None
    if dev is None:
        if issubclass(cls, Light):
            dev = cls(id=dev_id, name=info.get("name", dev_id))
        else:
            dev = cls(dev_id, info.get("name", dev_id))
        dev.on_error = on_error
    dev.name = info.get("name", dev_id)
    dev.key = info.get("key", "")
    dev.ip = info.get("ip", "")
    dev.version = info.get("version", "3.3")
    dev.category = info.get("category", "")
    dev.model = info.get("model", "")
    dev.account_id = info.get("account", "")
    dev.account = resolve_account(info, accounts)
    if info.get("vendor") == "ledvance":
        dev.account = None   # nur lokal – das „Konto“ sammelt bloß die Geräte
    if isinstance(dev, TuyaDevice):   # Tuya und Ledvance
        dev.set_meta(info.get("mapping") or {}, info.get("specs") or {})
    if isinstance(dev, Light):
        dev.load_saved_effects(info.get("scenes") or {})
    if isinstance(dev, XiaomiFan):
        dev.configure(info)
    elif isinstance(dev, TapoDevice) and info.get("specs"):
        dev.set_tapo_meta(info["specs"], info.get("labels") or {})
    return dev


def kind_of(dev) -> str:
    return "light" if isinstance(dev, Light) else dev.kind


# --------------------------------------------------------------------------- #
# Gruppen-Mitglieder: ein ganzes Gerät oder ein einzelner Kanal (z. B. Steckdose 2)
# --------------------------------------------------------------------------- #
def member_is_on(dev, channel=None) -> bool:
    if isinstance(dev, Light):
        return bool(dev.state.on)
    if channel:
        return bool(dev.values.get(channel))
    return dev.any_on()


def member_set(dev, channel, on: bool) -> None:
    if isinstance(dev, GenericDevice) and channel:
        dev.apply({channel: bool(on)})
    else:
        dev.set_power(bool(on))


def member_label(dev, channel=None) -> str:
    return f"{dev.name} – {dev.label(channel)}" if channel else dev.name


def group_members(group: dict, devices: dict) -> list:
    """[(dev, channel), …] – Geräte, die es nicht mehr gibt, werden übersprungen."""
    out = []
    for m in group.get("members", []):
        dev = devices.get(m.get("device"))
        if dev is not None:
            out.append((dev, m.get("channel") or None))
    return out


def group_any_on(group: dict, devices: dict) -> bool:
    return any(member_is_on(d, c) for d, c in group_members(group, devices))


def group_set(group: dict, devices: dict, on: bool) -> None:
    for dev, channel in group_members(group, devices):
        member_set(dev, channel, on)
