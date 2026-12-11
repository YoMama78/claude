"""Reiter „LAN“ und „WLAN“: Geräte im Heimnetz."""

import ipaddress
import re

from gi.repository import Adw, Gtk

from ..util import fmt_mbit
from ..widgets import plain_row, Page, clear_box, group, info_row, label, stat_tile, tile_row

ICON_RULES = [
    (r"iphone|android|galaxy-?s|pixel|handy|phone|xiaomi-?\d|redmi|oneplus|smartphone", "phone-symbolic"),
    (r"ipad|tab|tablet|kindle", "tablet-symbolic"),
    (r"tv|oled|bravia|fire-?tv|chromecast|roku|appletv|shield|receiver", "tv-symbolic"),
    (r"drucker|printer|brother|epson|canon|hp-?\w*jet|laserjet|kyocera", "printer-symbolic"),
    (r"nas|synology|qnap|server|pve|proxmox|truenas|unraid", "drive-multidisk-symbolic"),
    (r"repeater|fritz|mesh|powerline|router|switch|access-?point|\bap\b", "fritz-lan-symbolic"),
    (r"sonos|echo|alexa|homepod|speaker|lautsprecher|nest-?audio", "audio-speakers-symbolic"),
    (r"cam|kamera|tapo-?c|ring|doorbell", "camera-web-symbolic"),
    (r"playstation|ps[45]|xbox|switch|steam-?deck|nintendo", "input-gaming-symbolic"),
    (r"watch|uhr", "preferences-system-time-symbolic"),
    (r"laptop|notebook|macbook|thinkpad|x1|zenbook|xps|latitude", "computer-symbolic"),
]


def device_icon(dev):
    name = (dev.get("name") or "").lower()
    for rx, icon in ICON_RULES:
        if re.search(rx, name):
            return icon
    if dev.get("kind") == "wlan":
        return "network-wireless-symbolic"
    return "computer-symbolic"


def signal_icon(pct):
    if pct is None:
        return "network-wireless-symbolic"
    if pct >= 75:
        return "network-wireless-signal-excellent-symbolic"
    if pct >= 50:
        return "network-wireless-signal-good-symbolic"
    if pct >= 25:
        return "network-wireless-signal-ok-symbolic"
    return "network-wireless-signal-weak-symbolic"


def _ip_key(dev):
    try:
        return (0, int(ipaddress.ip_address(dev.get("ip") or "")))
    except ValueError:
        return (1, dev.get("name", "").lower())


class DevicesPage(Page):
    def __init__(self, kind):
        super().__init__(error_icon="network-wired-disconnected-symbolic" if kind == "lan"
                         else "network-wireless-disabled-symbolic")
        self.kind = kind
        self.data = None

        bar = Gtk.Box(spacing=12)
        self.search = Gtk.SearchEntry(placeholder_text="Name, IP- oder MAC-Adresse suchen",
                                      hexpand=True)
        self.search.connect("search-changed", lambda *_: self._render())
        bar.append(self.search)
        self.show_inactive = Gtk.CheckButton(label="Inaktive anzeigen")
        self.show_inactive.connect("toggled", lambda *_: self._render())
        bar.append(self.show_inactive)
        self.content.append(bar)

        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        self.content.append(self.body)

    def update(self, data):
        self.data = data
        self._render()
        self.show_content()

    def _render(self):
        if self.data is None:
            return
        clear_box(self.body)
        devs = [d for d in self.data["hosts"] if d["kind"] == self.kind]
        active = [d for d in devs if d["active"]]
        q = self.search.get_text().strip().lower()

        def match(d):
            return not q or any(q in str(d.get(k, "")).lower() for k in ("name", "ip", "mac", "ssid"))

        # Kennzahlen
        if self.kind == "lan":
            gig = sum(1 for d in active if (d.get("speed") or 0) >= 1000)
            ports = sorted({d["port"] for d in active if d.get("port")})
            tiles = [
                stat_tile("Aktiv verbunden", str(len(active)), icon="fritz-lan-symbolic"),
                stat_tile("Bekannte Geräte", str(len(devs))),
                stat_tile("Mit ≥ 1 Gbit/s", str(gig)),
                stat_tile("Belegte LAN-Ports", ", ".join(map(str, ports)) or "–"),
            ]
        else:
            bands = {}
            for d in active:
                bands[d.get("band") or "?"] = bands.get(d.get("band") or "?", 0) + 1
            sig = [d["signal"] for d in active if d.get("signal") is not None]
            tiles = [
                stat_tile("Aktiv verbunden", str(len(active)), icon="network-wireless-symbolic"),
                stat_tile("2,4 GHz", str(bands.get("2,4 GHz", 0))),
                stat_tile("5 GHz", str(bands.get("5 GHz", 0) + bands.get("6 GHz", 0))),
                stat_tile("Ø Signalstärke", f"{round(sum(sig) / len(sig))} %" if sig else "–"),
            ]
            if bands.get("6 GHz"):
                tiles[2] = stat_tile("5 / 6 GHz", f"{bands.get('5 GHz', 0)} / {bands['6 GHz']}")
        self.body.append(tile_row(tiles, 2, 4))

        if self.kind == "wlan" and self.data.get("wlans"):
            rows = []
            for w in self.data["wlans"]:
                r = plain_row(Adw.ActionRow, w["ssid"] or f"Funknetz {w['index']}")
                parts = [w.get("band"), w.get("channel") and f"Kanal {w['channel']}",
                         w.get("standard") and f"802.11{w['standard']}"]
                r.set_subtitle(" · ".join(p for p in parts if p))
                img = Gtk.Image.new_from_icon_name(
                    "network-wireless-symbolic" if w["enabled"] else "network-wireless-disabled-symbolic")
                r.add_prefix(img)
                state = label((f"{w['clients']} Gerät" + ("" if w["clients"] == 1 else "e")) if w["enabled"] else "Aus",
                              css="dim-label" if w["enabled"] else "warning")
                r.add_suffix(state)
                rows.append(r)
            self.body.append(group("Funknetze", rows=rows))

        shown_active = sorted(filter(match, active), key=_ip_key)
        g = group(f"Verbunden ({len(shown_active)})")
        if shown_active:
            for d in shown_active:
                g.add(self._row(d))
        else:
            g.add(Adw.ActionRow(title="Keine passenden Geräte"))
        self.body.append(g)

        if self.show_inactive.get_active():
            inactive = sorted(filter(match, [d for d in devs if not d["active"]]),
                              key=lambda d: d.get("name", "").lower())
            gi = group(f"Nicht verbunden ({len(inactive)})")
            for d in inactive:
                gi.add(self._row(d))
            if not inactive:
                gi.add(Adw.ActionRow(title="Keine"))
            self.body.append(gi)

    def _row(self, d):
        row = plain_row(Adw.ExpanderRow, d["name"])
        row.set_subtitle(d.get("ip") or d.get("mac") or "")
        row.add_prefix(Gtk.Image.new_from_icon_name(device_icon(d)))
        if not d["active"]:
            row.add_css_class("dim-label")

        suffix = Gtk.Box(spacing=8, valign=Gtk.Align.CENTER)
        if d.get("guest"):
            tag = label("Gast", css=("caption-heading", "accent"))
            suffix.append(tag)
        if self.kind == "wlan":
            if d["active"] and d.get("signal") is not None:
                suffix.append(Gtk.Image.new_from_icon_name(signal_icon(d.get("signal"))))
                suffix.append(label(f"{d['signal']} %", css="numeric"))
            if d["active"] and d.get("band"):
                suffix.append(label(d["band"], css=("dim-label", "caption")))
        else:
            parts = []
            if d.get("port"):
                parts.append(f"LAN {d['port']}")
            if d["active"] and d.get("speed"):
                parts.append(fmt_mbit(d["speed"]))
            if parts:
                suffix.append(label(" · ".join(parts), css=("dim-label", "numeric")))
        row.add_suffix(suffix)

        details = [
            ("IPv4-Adresse", d.get("ip")),
            ("MAC-Adresse", d.get("mac")),
            ("Status", "Verbunden" if d["active"] else "Nicht verbunden"),
        ]
        if self.kind == "lan":
            details += [("Anschluss", f"LAN {d['port']}" if d.get("port") else d.get("iface")),
                        ("Verbindungsgeschwindigkeit", fmt_mbit(d.get("speed")) if d.get("speed") else None)]
        else:
            details += [("Funknetz (SSID)", d.get("ssid")), ("Frequenzband", d.get("band")),
                        ("Signalstärke", f"{d['signal']} %" if d.get("signal") is not None else None),
                        ("Datenrate", fmt_mbit(d.get("wlan_speed")) if d.get("wlan_speed") else None),
                        ("WLAN-Standard", f"802.11{d['standard']}" if d.get("standard")
                         and len(str(d["standard"])) <= 3 else d.get("standard")),
                        ("Kanalbandbreite", d.get("channel_width") and f"{d['channel_width']} MHz")]
        if d.get("source"):
            details.append(("Adressvergabe", d["source"]))
        if d.get("wan_access"):
            details.append(("Internetzugang", {"granted": "Erlaubt", "denied": "Gesperrt"}
                            .get(d["wan_access"], d["wan_access"])))
        if d.get("guest"):
            details.append(("Gastzugang", "Ja"))
        if d.get("update"):
            details.append(("Firmware-Update", "Verfügbar"))
        for title, value in details:
            if value not in (None, ""):
                row.add_row(info_row(title, value))
        return row
