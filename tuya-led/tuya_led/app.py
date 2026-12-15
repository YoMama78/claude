"""GTK4/libadwaita-Oberfläche der LED-Steuerung."""

from __future__ import annotations

import colorsys
import ipaddress
import logging
import math
import os
import subprocess
import sys
import threading
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import config  # noqa: E402
from .backend import (CAMERA_CATEGORIES, GenericDevice, Light, device_kind,  # noqa: E402
                      enum_name, format_value, make_account)
from .tuya import qr_login_poll, qr_login_start, scan_lan  # noqa: E402
from .devices import (build_device, group_any_on, group_members, group_set,  # noqa: E402
                      kind_of, member_is_on, member_label, member_set)
from . import theme  # noqa: E402
from .camera_sources import TAPO_QUALITIES, load_camera, open_in_player  # noqa: E402
from .tapo import camera_only_info  # noqa: E402
from .widgets import (BrightnessDisc, GlowDot, SocketFace, TileBackground,  # noqa: E402
                      hue_rgb, light_level, light_rgb, white_rgb)

APP_ID = "io.github.TuyaLED"
VERSION = "3.19.2"
log = logging.getLogger("tuya-led")

# Vorgefertigte Farben (Name, Farbton, Sättigung) und Stimmungen (… , Helligkeit)
COLOUR_PRESETS = [
    ("Rot", 0, 100), ("Orange", 24, 100), ("Bernstein", 40, 100), ("Gelb", 54, 100),
    ("Grün", 120, 90), ("Türkis", 174, 100), ("Blau", 222, 100), ("Violett", 272, 100),
    ("Magenta", 312, 100), ("Rosé", 340, 50),
]
MOODS = [("Abendrot", 12, 95, 70), ("Tiefsee", 214, 100, 45),
         ("Polarlicht", 152, 85, 55), ("Kerzenschein", 30, 100, 25)]


def hue_close(a: float, b: float, tol: float) -> bool:
    d = abs(a - b) % 360
    return min(d, 360 - d) <= tol


def colour_name(hue: float, sat: float) -> str:
    """Kleingeschriebener Farbname für Zustandstexte, z. B. „violett“."""
    if sat < 25:
        return "fast weiß"
    best = min(COLOUR_PRESETS[:-1], key=lambda p: min(abs(hue - p[1]) % 360, 360 - abs(hue - p[1]) % 360))
    name = best[0].lower()
    return f"zartes {name}" if sat < 60 else name


def temp_name(temp: float) -> str:
    return "warmweiß" if temp < 34 else "neutralweiß" if temp < 67 else "kaltweiß"


def caption(text: str, margin_top: int = 0) -> Gtk.Label:
    return Gtk.Label(label=text, xalign=0, css_classes=["caption-heading"],
                     margin_start=2, margin_top=margin_top)


def hex_rgb(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(max(0, min(1, c)) * 255) for c in rgb)


def parse_hex(text: str):
    """„#FF8800“, „ff8800“ oder „#F80“ → (Farbton 0–360, Sättigung 0–100, Helligkeit 1–100)."""
    t = text.strip().lstrip("#")
    if len(t) == 3:
        t = "".join(c * 2 for c in t)
    if len(t) != 6 or any(c not in "0123456789abcdefABCDEF" for c in t):
        return None
    r, g, b = (int(t[i:i + 2], 16) / 255 for i in (0, 2, 4))
    h, sat, v = colorsys.rgb_to_hsv(r, g, b)
    return round(h * 360) % 360, round(sat * 100), max(1, round(v * 100))


def state_hex(st) -> str:
    """Die eingestellte Farbe einer Lampe als HEX-Code (Farbton, Sättigung, Helligkeit)."""
    rgb = colorsys.hsv_to_rgb((st.hue % 360) / 360, max(0, min(100, st.sat)) / 100,
                              max(1, min(100, st.val)) / 100)
    return "#%02X%02X%02X" % tuple(round(c * 255) for c in rgb)


def add_css(text: str) -> Gtk.CssProvider:
    provider = Gtk.CssProvider()
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(text)
    else:
        provider.load_from_data(text.encode(), -1)
    # Über USER-Priorität: Ein eigenes ~/.config/gtk-4.0/gtk.css (z. B. ein Gruvbox-Theme)
    # würde sonst die Regler der App überdecken.
    Gtk.StyleContext.add_provider_for_display(
        Gdk.Display.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    return provider


def update_css(provider: Gtk.CssProvider, text: str) -> None:
    if hasattr(provider, "load_from_string"):
        provider.load_from_string(text)
    else:
        provider.load_from_data(text.encode(), -1)


def make_scale(lo: int, hi: int, css: str | None = None) -> Gtk.Scale:
    scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, 1)
    scale.set_draw_value(False)
    scale.set_hexpand(True)
    scale.set_size_request(200, -1)
    scale.set_valign(Gtk.Align.CENTER)
    if css:
        scale.add_css_class(css)
    return scale


# --------------------------------------------------------------------------- #
# Leuchtender Farbpunkt für die Geräteliste
# --------------------------------------------------------------------------- #
class ColourDot(GlowDot):
    def __init__(self, light: Light):
        super().__init__(14, glow=True)
        self.light = light

    def _draw(self, area, cr, w, h):
        st = self.light.state
        self.hollow = not (st.on and st.online)
        self.colour = light_rgb(st)
        super()._draw(area, cr, w, h)


# --------------------------------------------------------------------------- #
# Listeneintrag
# --------------------------------------------------------------------------- #
class LightRow(Adw.ActionRow):
    def __init__(self, light: Light, on_open, checked=None):
        super().__init__(title=GLib.markup_escape_text(light.name), activatable=True)
        self.light = light
        self._checked = checked if checked is not None else set()
        self._sync = False
        self.dot = ColourDot(light)
        self.add_prefix(self.dot)
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("notify::active", self._on_switch)
        self.add_suffix(self.switch)
        self.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.connect("activated", lambda _r: on_open(light))
        self.update()

    def win_checked(self) -> bool:
        return self.light.id in self._checked

    def _on_switch(self, sw, _p):
        if not self._sync:
            self.light.set_power(sw.get_active())
            self.dot.queue_draw()

    def update(self):
        st = self.light.state
        self._sync = True
        self.switch.set_active(st.on)
        self._sync = False
        self.switch.set_sensitive(st.online or self.light.can_local)
        self.set_subtitle(GLib.markup_escape_text(list_subtitle(self.light, self.win_checked())))
        self.set_title(GLib.markup_escape_text(self.light.name))
        self.dot.queue_draw()


# --------------------------------------------------------------------------- #
# Detailseite einer Lampe
# --------------------------------------------------------------------------- #
class LightPage(Adw.NavigationPage):
    """Lampenseite: leuchtende Scheibe mit Helligkeitsring, Weißlicht und Farben."""
    _counter = 0

    def __init__(self, win: "MainWindow", light: Light):
        super().__init__(title=light.name, tag=f"light-{light.id}")
        self.win, self.light = win, light
        self._sync = False
        LightPage._counter += 1
        n = LightPage._counter
        self._bri_class, self._sat_class = f"bri-{n}", f"sat-{n}"
        self._hue_class, self._temp_class = f"hue-{n}", f"temp-{n}"
        self._css = add_css("")
        self._saved_sig = None

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        header.pack_end(star_button(win, light))
        view.add_top_bar(header)
        body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        view.set_content(scrolled(body))
        self.set_child(view)

        # --- Scheibe
        disc = Gtk.Overlay(halign=Gtk.Align.CENTER)
        self.disc = BrightnessDisc(264)
        disc.set_child(self.disc)
        labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
                         halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.disc_value = Gtk.Label(css_classes=["disc-value"])
        self.disc_label = Gtk.Label(css_classes=["disc-label"])
        labels.append(self.disc_value)
        labels.append(self.disc_label)
        disc.add_overlay(labels)
        body.append(disc)

        # --- Helligkeit
        self.bright_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.bright_box.append(caption("Helligkeit"))
        self.bright = make_scale(1, 100, "big-scale")
        self.bright.add_css_class(self._bri_class)
        self.bright.connect("value-changed", self._on_bright)
        self.bright_box.append(self.bright)
        body.append(self.bright_box)

        # --- Schalter + Lichtart
        lst = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.power = Adw.SwitchRow(title="Eingeschaltet")
        self.power.connect("notify::active", self._on_power)
        lst.append(self.power)
        self.mode_row = Adw.ActionRow(title="Lichtart")
        seg = Gtk.Box(css_classes=["segmented"], valign=Gtk.Align.CENTER)
        self.btn_white = Gtk.ToggleButton(label="Weiß")
        self.btn_colour = Gtk.ToggleButton(label="Farbe", group=self.btn_white)
        self.btn_white.connect("toggled", self._on_mode)
        seg.append(self.btn_white)
        seg.append(self.btn_colour)
        self.mode_row.add_suffix(seg)
        lst.append(self.mode_row)
        # Effekte (z. B. Nanoleaf) – nur sichtbar, wenn das Gerät welche meldet
        self._effects_shown: tuple = ()
        self.effect_model = Gtk.StringList()
        self.effect_row = Adw.ComboRow(title="Effekt", model=self.effect_model, visible=False)
        self.effect_row.connect("notify::selected", self._on_effect)
        lst.append(self.effect_row)
        # Laufende Szene aus der Hersteller-App unter einem Namen merken (z. B. Tuya/LSC)
        self.capture_row = Adw.ActionRow(title="Laufende Szene merken",
                                         subtitle="Szene aus der App unter einem Namen speichern",
                                         visible=False)
        cap_btn = Gtk.Button(label="Merken …", valign=Gtk.Align.CENTER)
        cap_btn.connect("clicked", self._on_capture)
        self.capture_row.add_suffix(cap_btn)
        lst.append(self.capture_row)
        # Gemerkte Effekte verwalten
        self._saved_shown: tuple = ()
        self.modes_row = Adw.SpinRow.new_with_range(1, 64, 1)
        self.modes_row.set_title("Anzahl Leuchtmodi")
        self.modes_row.set_subtitle("So viele Modi bietet die App der Lichterkette")
        self.modes_row.set_visible(False)
        self.modes_row.connect("notify::value", self._on_mode_count)
        lst.append(self.modes_row)
        self.saved_row = Adw.ExpanderRow(title="Gemerkte Effekte", visible=False)
        self._saved_children: list = []
        lst.append(self.saved_row)
        body.append(lst)

        # --- Weißlicht
        self.white_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.white_box.append(caption("Farbtemperatur"))
        self.temp = make_scale(0, 100, "big-scale")
        self.temp.add_css_class("temp-scale")
        self.temp.add_css_class(self._temp_class)
        self.temp.connect("value-changed", self._on_temp)
        self.white_box.append(self.temp)
        quick = Gtk.Box(spacing=8, homogeneous=True, margin_top=4)
        self.quick_btns = []
        for label, val in (("Warm", 10), ("Neutral", 50), ("Kalt", 90)):
            b = Gtk.Button(label=label, css_classes=["quick"])
            b.connect("clicked", lambda _b, v=val: self._pick_temp(v))
            quick.append(b)
            self.quick_btns.append((val, b))
        self.white_box.append(quick)
        body.append(self.white_box)

        # --- Farben
        self.colour_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.colour_box.append(caption("Farben"))
        grid = Gtk.Grid(column_spacing=6, row_spacing=14, column_homogeneous=True)
        self.preset_btns = []
        for i, (name, h, s) in enumerate(COLOUR_PRESETS):
            dot = GlowDot(46, hue_rgb(h, s))
            lbl = Gtk.Label(label=name, css_classes=["preset-label"])
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
            box.append(dot)
            box.append(lbl)
            b = Gtk.Button(child=box, css_classes=["preset"], tooltip_text=name)
            b.update_property([Gtk.AccessibleProperty.LABEL], [name])
            b.connect("clicked", lambda _b, h=h, s=s: self._pick_colour(h, s))
            grid.attach(b, i % 5, i // 5, 1, 1)
            self.preset_btns.append((h, s, dot, lbl))
        self.colour_box.append(grid)

        self.colour_box.append(caption("Stimmungen", margin_top=8))
        moods = Gtk.Grid(column_spacing=10, row_spacing=10, column_homogeneous=True)
        self.mood_btns = []
        for i, (name, h, s, bri) in enumerate(MOODS):
            row = Gtk.Box(spacing=12)
            row.append(GlowDot(26, hue_rgb(h, s), glow=True))
            texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1, valign=Gtk.Align.CENTER)
            texts.append(Gtk.Label(label=name, xalign=0, css_classes=["tile-name"]))
            texts.append(Gtk.Label(label=f"{bri} % Helligkeit", xalign=0, css_classes=["preset-label"]))
            row.append(texts)
            b = Gtk.Button(child=row, css_classes=["mood"])
            b.connect("clicked", lambda _b, h=h, s=s, v=bri: self._pick_colour(h, s, v))
            moods.attach(b, i % 2, i // 2, 1, 1)
            self.mood_btns.append((h, s, bri, b))
        self.colour_box.append(moods)

        self.colour_box.append(caption("Eigene Farbe", margin_top=8))
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, css_classes=["panel"])
        panel.append(Gtk.Label(label="Farbton", xalign=0, css_classes=["disc-label"]))
        self.hue = make_scale(0, 360, "big-scale")
        self.hue.add_css_class("hue-scale")
        self.hue.add_css_class(self._hue_class)
        self.hue.connect("value-changed", self._on_custom)
        panel.append(self.hue)
        panel.append(Gtk.Label(label="Sättigung", xalign=0, css_classes=["disc-label"], margin_top=4))
        self.sat = make_scale(10, 100, "big-scale")
        self.sat.add_css_class("sat-scale")
        self.sat.add_css_class(self._sat_class)
        self.sat.connect("value-changed", self._on_custom)
        panel.append(self.sat)
        hex_row = Gtk.Box(spacing=10, margin_top=6)
        hex_row.append(Gtk.Label(label="HEX-Code", xalign=0, hexpand=True, css_classes=["disc-label"]))
        self.hex_entry = Gtk.Entry(max_length=7, width_chars=9, max_width_chars=9,
                                   placeholder_text="#FF8800", css_classes=["hex-entry"],
                                   valign=Gtk.Align.CENTER)
        self.hex_entry.update_property([Gtk.AccessibleProperty.LABEL], ["HEX-Code der Farbe"])
        self.hex_entry.connect("activate", self._on_hex)
        self.hex_entry.connect("changed", lambda e: e.remove_css_class("error"))
        self._hex_focus = Gtk.EventControllerFocus()
        self._hex_focus.connect("leave", self._on_hex_leave)
        self.hex_entry.add_controller(self._hex_focus)
        hex_row.append(self.hex_entry)
        hex_btn = Gtk.Button(label="Übernehmen", css_classes=["quick"], valign=Gtk.Align.CENTER)
        hex_btn.connect("clicked", lambda _b: self._on_hex(self.hex_entry))
        hex_row.append(hex_btn)
        panel.append(hex_row)
        self.saved_flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, column_spacing=10,
                                      row_spacing=10, max_children_per_line=10, margin_top=6)
        panel.append(self.saved_flow)
        self.colour_box.append(panel)
        body.append(self.colour_box)

        # --- Verbindung
        conn = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.conn_row = Adw.ExpanderRow(title="Verbindung")
        self.conn_row.add_row(name_row(light, self.win))
        self.ip_row = Adw.EntryRow(title="IP-Adresse", show_apply_button=True)
        self.ip_row.set_text(light.ip or "")
        self.ip_row.connect("apply", self._on_conn_apply)
        self.conn_row.add_row(self.ip_row)
        self.versions = ["3.1", "3.2", "3.3", "3.4", "3.5"]
        self.ver_row = Adw.ComboRow(title="Protokollversion", model=Gtk.StringList.new(self.versions))
        if light.version in self.versions:
            self.ver_row.set_selected(self.versions.index(light.version))
        self.ver_row.connect("notify::selected", self._on_conn_apply)
        self.ver_row.set_visible(uses_tuya_protocol(light))
        self.conn_row.add_row(self.ver_row)
        self.conn_row.add_row(Adw.ActionRow(title="Gerät", subtitle=GLib.markup_escape_text(
            device_subtitle(light)), css_classes=["property"]))
        self.conn_row.add_row(Adw.ActionRow(title="Geräte-ID", subtitle=light.id,
                                            subtitle_selectable=True, css_classes=["property"]))
        conn.append(self.conn_row)
        body.append(conn)

        self.sync()

    # ---------------- Zustand → Widgets ----------------
    def sync(self):
        st = self.light.state
        level = light_level(st)
        rgb = light_rgb(st)
        colour_mode = st.mode == "colour" and st.has_colour
        self._sync = True
        try:
            self.power.set_active(st.on)
            self.btn_colour.set_active(colour_mode)
            self.btn_white.set_active(not colour_mode)
            self.mode_row.set_visible(st.has_colour and (st.has_white or st.has_temp))
            effects = tuple(getattr(self.light, "effects", ()) or ())
            unknown_scene = st.mode == "scene" and not st.effect
            first = "Szene aus der App" if unknown_scene else "Kein Effekt"
            shown = (first,) + effects
            if shown != self._effects_shown:
                self._effects_shown = shown
                self.effect_model.splice(0, self.effect_model.get_n_items(), list(shown))
            self.effect_row.set_visible(bool(effects) or unknown_scene)
            if effects or unknown_scene:
                active = st.effect if st.mode == "scene" else ""
                self.effect_row.set_selected(effects.index(active) + 1 if active in effects else 0)
            self.capture_row.set_visible(self.light.can_capture_effect())
            has_modes = bool(getattr(self.light, "has_mode_count", lambda: False)())
            self.modes_row.set_visible(has_modes)
            if has_modes and int(self.modes_row.get_value()) != self.light.mode_count():
                self.modes_row.set_value(self.light.mode_count())
            self._sync_saved()
            self.bright_box.set_visible(st.has_white or st.has_colour)
            self.bright.set_value(max(1, level))
            in_effect = st.mode == "scene"
            self.white_box.set_visible(st.has_temp and not colour_mode and not in_effect)
            self.colour_box.set_visible(colour_mode)
            self.temp.set_value(st.temp)
            self.hue.set_value(st.hue)
            self.sat.set_value(max(10, st.sat))
            if not self._hex_focus.get_property("contains-focus"):   # nicht beim Tippen überschreiben
                self.hex_entry.set_text(state_hex(st))
        finally:
            self._sync = False

        self.disc.colour, self.disc.level, self.disc.lit = rgb, level, bool(st.on)
        self.disc.queue_draw()
        if not st.online and self.light.id in self.win.checked:
            self.disc_value.set_label("–")
            self.disc_label.set_label("Nicht erreichbar")
        elif st.on:
            self.disc_value.set_label(f"{level} %")
            if st.mode == "scene":
                self.disc_label.set_label(st.effect or "Szene")
            else:
                self.disc_label.set_label(colour_name(st.hue, st.sat).capitalize() if colour_mode
                                          else temp_name(st.temp) if st.has_temp else "eingeschaltet")
        else:
            self.disc_value.set_label("Aus")
            self.disc_label.set_label("Zum Einschalten den Schalter antippen")

        for val, b in self.quick_btns:
            (b.add_css_class if abs(st.temp - val) < 12 else b.remove_css_class)("selected")
        for h, s, dot, lbl in self.preset_btns:
            sel = colour_mode and hue_close(st.hue, h, 6) and abs(st.sat - s) < 8
            if dot.selected != sel:
                dot.selected = sel
                dot.queue_draw()
            (lbl.add_css_class if sel else lbl.remove_css_class)("selected")
        for h, s, bri, b in self.mood_btns:
            sel = colour_mode and hue_close(st.hue, h, 6) and abs(st.sat - s) < 8 and abs(level - bri) < 4
            (b.add_css_class if sel else b.remove_css_class)("selected")
        self._fill_saved()

        update_css(self._css,
                   f"scale.{self._bri_class} > trough > highlight {{ background-color: "
                   f"{hex_rgb(theme.display_rgb(rgb))}; }}\n"
                   f"scale.{self._sat_class} > trough {{ background-image: linear-gradient(to right, "
                   f"{hex_rgb(hue_rgb(st.hue, 10))}, {hex_rgb(hue_rgb(st.hue, 100))}); }}\n"
                   # Knöpfe zeigen die Farbe an ihrer Position
                   f"scale.{self._bri_class} > trough > slider {{ background: {hex_rgb(rgb)}; }}\n"
                   f"scale.{self._hue_class} > trough > slider {{ background: {hex_rgb(hue_rgb(st.hue, 100))}; }}\n"
                   f"scale.{self._sat_class} > trough > slider {{ background: {hex_rgb(hue_rgb(st.hue, st.sat))}; }}\n"
                   f"scale.{self._temp_class} > trough > slider {{ background: {hex_rgb(white_rgb(st.temp))}; }}")
        conn = {"lokal": f"Lokal verbunden, {self.light.ip}"
                         f"{', Protokoll ' + self.light.version if uses_tuya_protocol(self.light) else ''}",
                "cloud": "Über die Cloud verbunden"}.get(st.transport, "Nicht erreichbar")
        self.conn_row.set_subtitle(GLib.markup_escape_text(conn))
        self.win.update_row(self.light)

    def _fill_saved(self):
        cols = config.load_saved_colours(self.light.id)
        sig = tuple(map(tuple, cols))
        if sig == self._saved_sig:
            return
        self._saved_sig = sig
        child = self.saved_flow.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self.saved_flow.remove(child)
            child = nxt
        for i, (h, s) in enumerate(cols):
            b = Gtk.Button(child=GlowDot(34, hue_rgb(h, s)), css_classes=["saved-colour"],
                           tooltip_text="Gemerkte Farbe – Rechtsklick entfernt sie")
            b.update_property([Gtk.AccessibleProperty.LABEL], [f"Gemerkte Farbe {i + 1}"])
            b.connect("clicked", lambda _b, h=h, s=s: self._pick_colour(h, s))
            click = Gtk.GestureClick(button=3)
            click.connect("pressed", lambda *_a, i=i: self._forget(i))
            b.add_controller(click)
            self.saved_flow.append(b)
        remember = Gtk.Button(css_classes=["remember"])
        box = Gtk.Box(spacing=6)
        box.append(Gtk.Image(icon_name="list-add-symbolic"))
        box.append(Gtk.Label(label="Farbe merken"))
        remember.set_child(box)
        remember.connect("clicked", lambda _b: self._remember())
        self.saved_flow.append(remember)

    # ---------------- Widgets → Lampe ----------------
    def _on_power(self, row, _p):
        if not self._sync:
            self.light.set_power(row.get_active())
            self.sync()

    def _on_effect(self, row, _p):
        if self._sync:
            return
        idx = row.get_selected()
        effects = self._effects_shown[1:]
        st = self.light.state
        if 0 < idx <= len(effects):
            self.light.set_effect(effects[idx - 1])
        elif idx == 0 and st.mode == "scene" and st.effect:
            self.light.set_mode("colour" if st.has_colour else "white")
        self.sync()

    def _on_mode_count(self, row, _p):
        if self._sync or not getattr(self.light, "has_mode_count", lambda: False)():
            return
        n = int(row.get_value())
        if n != self.light.mode_count():
            self.light.set_mode_count(n)
            self.light._update_effects()
            self.sync()

    def _on_capture(self, _btn):
        entry = Gtk.Entry(placeholder_text="z. B. Weihnachten, Kamin, Disco", activates_default=True)
        dlg = Adw.AlertDialog(heading="Szene merken",
                              body="Unter welchem Namen soll die gerade laufende Szene erscheinen?",
                              extra_child=entry)
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("save", "Merken")
        dlg.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
        dlg.set_default_response("save")
        dlg.set_response_enabled("save", False)       # erst mit Namen
        entry.connect("changed", lambda e: dlg.set_response_enabled("save", bool(e.get_text().strip())))
        suggestion = getattr(self.light, "suggested_effect_name", lambda: "")()
        if suggestion and suggestion not in self.light.effects:
            entry.set_text(suggestion)                # Name aus der Hersteller-App vorschlagen

        def done(_d, resp):
            name = entry.get_text().strip()
            if resp != "save" or not name:
                return
            if name in self.light.effects and name not in self.light.saved_effects:
                self.win.toast(f"„{name}“ ist schon ein eingebauter Effekt – bitte anderen Namen wählen")
                return
            light = self.light

            def work():             # kann das Gerät fragen (Tapo) – nicht im UI-Thread
                try:
                    light.capture_effect(name)
                    msg = f"Szene als „{name}“ gemerkt"
                except Exception as exc:  # noqa: BLE001
                    msg = str(exc)

                def finish():
                    self.win.toast(msg)
                    self.sync()
                    return False
                GLib.idle_add(finish)
            threading.Thread(target=work, daemon=True).start()

        dlg.connect("response", done)
        dlg.present(self.get_root())
        GLib.idle_add(lambda: entry.grab_focus() and False)   # Cursor gleich ins Namensfeld

    def _on_forget(self, name: str):
        self.light.forget_effect(name)
        if name in self.light.effects and name not in getattr(self.light, "_builtin", {}):
            self.light.effects = [e for e in self.light.effects if e != name]
        self.win.toast(f"„{name}“ gelöscht")
        self.sync()

    def _sync_saved(self):
        names = tuple(self.light.saved_effects)
        if names == self._saved_shown:
            return
        self._saved_shown = names
        for child in self._saved_children:
            self.saved_row.remove(child)
        self._saved_children = []
        for name in names:
            r = Adw.ActionRow(title=GLib.markup_escape_text(name))
            b = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                           tooltip_text="Löschen", css_classes=["flat"])
            b.connect("clicked", lambda _b, n=name: self._on_forget(n))
            r.add_suffix(b)
            self.saved_row.add_row(r)
            self._saved_children.append(r)
        self.saved_row.set_subtitle(f"{len(names)} gespeichert")
        self.saved_row.set_visible(bool(names))

    def _on_mode(self, _btn):
        if not self._sync:
            self.light.set_mode("white" if self.btn_white.get_active() else "colour")
            self.sync()

    def _on_bright(self, scale):
        if not self._sync:
            self.light.set_brightness(int(scale.get_value()))
            self.sync()

    def _on_temp(self, scale):
        if not self._sync:
            self.light.set_temp(int(scale.get_value()))
            self.sync()

    def _pick_temp(self, val):
        self.light.set_temp(val)
        self.sync()

    def _on_custom(self, _scale):
        if not self._sync:
            self.light.set_colour(int(self.hue.get_value()), int(self.sat.get_value()))
            self.sync()

    def _on_hex_leave(self, *_args):
        # Erst kurz warten: Ein Klick auf „Übernehmen“ nimmt dem Feld den Fokus,
        # und die eingetippte Farbe darf vorher nicht überschrieben werden.
        def later():
            if not self._hex_focus.get_property("contains-focus"):
                self.sync()
            return False
        GLib.timeout_add(300, later)

    def _on_hex(self, entry):
        hsv = parse_hex(entry.get_text())
        if hsv is None:
            entry.add_css_class("error")
            self.win.toast("Bitte einen HEX-Code wie #FF8800 eingeben.")
            return
        self._pick_colour(*hsv)
        entry.set_text(state_hex(self.light.state))

    def _pick_colour(self, h, s, val=None):
        self.light.set_colour(h, s, val)
        self.sync()

    def _remember(self):
        st = self.light.state
        config.add_saved_colour(self.light.id, st.hue, st.sat)
        self._fill_saved()

    def _forget(self, index):
        config.remove_saved_colour(self.light.id, index)
        self._fill_saved()

    def _on_conn_apply(self, *_args):
        if self._sync:
            return
        self.light.ip = self.ip_row.get_text().strip()
        self.light.version = self.versions[self.ver_row.get_selected()]
        self.win.save_light_connection(self.light)
        self.win.refresh_states([self.light])


# --------------------------------------------------------------------------- #
# Steckdosen, Schalter & alle anderen Geräte
# --------------------------------------------------------------------------- #
KIND_ICONS = {"switch": "ac-adapter-symbolic", "fan": "weather-windy-symbolic",
              "other": "emblem-system-symbolic"}
SUMMARY_CODES = ("cur_power", "fan_speed_percent", "fan_speed_enum", "va_temperature",
                 "temp_current", "va_humidity", "humidity_value", "battery_percentage",
                 "percent_state")
ONLY_WHEN_ON = {"cur_power", "fan_speed_percent", "fan_speed_enum"}
COUNTDOWN_OPTIONS = [(0, "Aus"), (900, "15 Minuten"), (1800, "30 Minuten"), (3600, "1 Stunde"),
                     (7200, "2 Stunden"), (14400, "4 Stunden"), (28800, "8 Stunden")]
BUTTON_ENUMS = {"open", "stop", "close", "continue"}
SKIP_TYPES = {"Raw", "Json", "String"}


VENDOR_NAMES = {"tuya": "Tuya", "tapo": "TP-Link Tapo", "wiz": "Philips WiZ",
                "ledvance": "Ledvance Smart+", "xiaomi": "Xiaomi", "govee": "Govee",
                "nanoleaf": "Nanoleaf"}
VENDOR_SHORT = {"tapo": "Tapo", "wiz": "WiZ", "ledvance": "Ledvance", "xiaomi": "Xiaomi",
                "govee": "Govee", "nanoleaf": "Nanoleaf"}   # Tuya: kein Zusatz


def name_row(dev, win) -> Adw.EntryRow:
    """Eingabezeile zum Umbenennen. Eigene Namen bleiben bei der Gerätesuche erhalten."""
    row = Adw.EntryRow(title="Name", show_apply_button=True)
    row.set_text(dev.name)
    row.connect("apply", lambda r: win.rename_device(dev, r.get_text()))
    return row


def vendor_short(dev) -> str:
    return VENDOR_SHORT.get(getattr(dev, "vendor", "tuya"), "")


def uses_tuya_protocol(dev) -> bool:
    """Tuya-Protokoll mit wählbarer Version (Tuya selbst und Ledvance)."""
    return getattr(dev, "vendor", "tuya") in ("tuya", "ledvance")


def device_subtitle(dev) -> str:
    vendor = VENDOR_NAMES.get(dev.vendor, "Tuya")
    detail = getattr(dev, "model", "") or dev.category or "?"
    return f"{vendor} · {detail}"


def transport_text(dev) -> str:
    if dev.state.transport == "lokal":
        return f"Lokal · {dev.ip}"
    if dev.state.transport == "cloud":
        return "Über Tuya-Cloud"
    return "Nicht erreichbar"


class DeviceRow(Adw.ActionRow):
    def __init__(self, dev: GenericDevice, on_open, checked=None):
        super().__init__(title=GLib.markup_escape_text(dev.name), activatable=True)
        self.dev = dev
        self._checked = checked if checked is not None else set()
        self._sync = False
        self.add_prefix(Gtk.Image(icon_name=device_icon(dev)))
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("notify::active", self._on_switch)
        self.add_suffix(self.switch)
        self.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.connect("activated", lambda _r: on_open(dev))
        self.update()

    def _on_switch(self, sw, _p):
        if not self._sync:
            self.dev.set_power(sw.get_active())

    def update(self):
        dev = self.dev
        self._sync = True
        self.switch.set_visible(bool(dev.main_switches()))
        self.switch.set_active(dev.any_on())
        self._sync = False
        self.switch.set_sensitive(dev.state.online or dev.can_local)
        self.set_subtitle(GLib.markup_escape_text(list_subtitle(dev, dev.id in self._checked)))
        self.set_title(GLib.markup_escape_text(dev.name))


SOCKET_CATEGORIES = {"cz", "pc", "wkcz", "qjdcz"}


class SocketButton(Gtk.Button):
    """Eine gezeichnete Schuko-Steckdose, die per Klick schaltet."""

    def __init__(self, name: str):
        super().__init__(css_classes=["socket-btn"])
        self.name = name
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.face = SocketFace(96)
        box.append(self.face)
        self.name_lbl = Gtk.Label(label=name, css_classes=["socket-name"],
                                  ellipsize=Pango.EllipsizeMode.END, max_width_chars=12)
        box.append(self.name_lbl)
        self.state_lbl = Gtk.Label(label="aus", css_classes=["socket-state"])
        box.append(self.state_lbl)
        self.set_child(box)
        self.set_on(False)

    def set_on(self, on: bool):
        self.face.on = on
        self.face.queue_draw()
        self.state_lbl.set_label("an" if on else "aus")
        (self.state_lbl.add_css_class if on else self.state_lbl.remove_css_class)("on")
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [f"Steckdose {self.name}, {'an' if on else 'aus'}"])


class DevicePage(Adw.NavigationPage):
    """Wird automatisch aus dem Befehlssatz des Geräts aufgebaut."""

    def __init__(self, win: "MainWindow", dev: GenericDevice):
        super().__init__(title=dev.name, tag=f"dev-{dev.id}")
        self.win, self.dev = win, dev
        self._sync = False
        self._sig = None
        self._groups: list = []
        self.widgets: dict = {}  # code -> (art, widget, extra)

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Aktualisieren")
        refresh.connect("clicked", lambda _b: self.win.refresh_states([self.dev]))
        header.pack_end(refresh)
        header.pack_end(star_button(win, dev))
        view.add_top_bar(header)
        self.page = Adw.PreferencesPage()
        view.set_content(self.page)
        self.set_child(view)

        # Verbindung (immer ganz unten)
        g = Adw.PreferencesGroup(title="Verbindung")
        self.conn_row = Adw.ActionRow(title="Status")
        g.add(self.conn_row)
        g.add(name_row(dev, self.win))
        self.ip_row = Adw.EntryRow(title="IP-Adresse", show_apply_button=True)
        self.ip_row.set_text(dev.ip or "")
        self.ip_row.connect("apply", self._on_conn_apply)
        g.add(self.ip_row)
        self.versions = ["3.1", "3.2", "3.3", "3.4", "3.5"]
        self.ver_row = Adw.ComboRow(title="Protokollversion", model=Gtk.StringList.new(self.versions))
        if dev.version in self.versions:
            self.ver_row.set_selected(self.versions.index(dev.version))
        self.ver_row.connect("notify::selected", self._on_conn_apply)
        self.ver_row.set_visible(uses_tuya_protocol(dev))
        g.add(self.ver_row)
        id_row = Adw.ActionRow(title="Geräte-ID", subtitle=dev.id, subtitle_selectable=True,
                               css_classes=["property"])
        g.add(id_row)
        cat_row = Adw.ActionRow(title="Gerät",
                                subtitle=GLib.markup_escape_text(device_subtitle(dev)),
                                css_classes=["property"])
        g.add(cat_row)
        self.conn_group = g
        self.sync()

    # ---------------- Aufbau ----------------
    def _rebuild(self):
        for g in self._groups + [self.conn_group]:
            if g.get_parent() is not None:
                self.page.remove(g)
        self._groups, self.widgets = [], {}
        dev = self.dev
        funcs = dev.functions

        main = dev.main_switches()

        # Kamera: Live-Bild
        if dev.category in CAMERA_CATEGORIES:
            g = Adw.PreferencesGroup()
            live = Gtk.Button(css_classes=["pill", "suggested-action"], halign=Gtk.Align.CENTER,
                              margin_top=6, margin_bottom=6)
            live.set_child(Adw.ButtonContent(icon_name="camera-video-symbolic",
                                             label="Live-Bild ansehen"))
            live.connect("clicked", lambda _b: self.win.open_camera(self.dev))
            g.add(live)
            self._groups.append(g)
            if dev.vendor == "tapo":
                self._groups.append(self._tapo_camera_group())

        # Steckdosen als gezeichnete Schuko-Dosen
        socket_codes = set()
        if dev.category in SOCKET_CATEGORIES and main:
            socket_codes = set(main)
            g = Adw.PreferencesGroup()
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            strip = Gtk.Box(css_classes=["strip-body"], homogeneous=True, spacing=10)
            for code in main:
                name = dev.label(code) if len(main) > 1 else "Steckdose"
                btn = SocketButton(name)
                btn.connect("clicked", lambda _b, c=code: self._set(c, not bool(self.dev.values.get(c))))
                strip.append(btn)
                self.widgets[code] = ("socket", btn, None)
            box.append(strip)
            if len(main) > 1:
                both = Gtk.Box(spacing=8, homogeneous=True)
                for label, val in (("Alle einschalten", True), ("Alle ausschalten", False)):
                    b = Gtk.Button(label=label, css_classes=["quick"])
                    b.connect("clicked", lambda _b, v=val: self._set_many(main, v))
                    both.append(b)
                box.append(both)
            g.add(box)
            self._groups.append(g)

        # Verbrauch als große Zahlen
        stat_codes = [c for c in ("cur_power",) if c in dev.statuses or c in dev.values]
        energy = next((c for c in ("today_energy", "add_ele") if c in dev.statuses or c in dev.values), None)
        if energy:
            stat_codes.append(energy)
        if stat_codes:
            g = Adw.PreferencesGroup(title="Verbrauch")
            grid = Gtk.Grid(column_spacing=10, column_homogeneous=True)
            captions = {"cur_power": "Leistung jetzt", "today_energy": "Verbrauch heute",
                        "add_ele": "Verbrauch seit Reset"}
            for i, code in enumerate(stat_codes):
                cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, css_classes=["stat"])
                value = Gtk.Label(label="–", xalign=0, css_classes=["stat-value"])
                cell.append(value)
                cell.append(Gtk.Label(label=captions[code], xalign=0, css_classes=["muted"]))
                grid.attach(cell, i, 0, 1, 1)
                self.widgets[code] = ("stat", value, None)
            g.add(grid)
            self._groups.append(g)

        # Schalter
        bools = [c for c, f in funcs.items() if f["type"] == "Boolean"]
        if not funcs:
            bools = [c for c, v in dev.values.items() if isinstance(v, bool)]
        bools = [c for c in bools if c not in socket_codes]
        bools.sort(key=lambda c: (c not in main, len(c), c))
        if bools:
            g = Adw.PreferencesGroup(title="Schalter")
            for code in bools:
                row = Adw.SwitchRow(title=dev.label(code))
                row.connect("notify::active", lambda r, _p, c=code: self._set(c, r.get_active()))
                g.add(row)
                self.widgets[code] = ("bool", row, None)
            self._groups.append(g)

        # Einstellungen
        g = Adw.PreferencesGroup(title="Einstellungen")
        settings_rows = 0
        for code, f in sorted(funcs.items()):
            vals, typ = f["values"], f["type"]
            if typ == "Enum" and set(vals.get("range", [])) & BUTTON_ENUMS:
                row = Adw.ActionRow(title=dev.label(code))
                box = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
                for opt in vals.get("range", []):
                    b = Gtk.Button(label=enum_name(opt))
                    b.connect("clicked", lambda _b, c=code, o=opt: self._set(c, o))
                    box.append(b)
                row.add_suffix(box)
                g.add(row)
                settings_rows += 1
            elif typ == "Enum" and vals.get("range"):
                opts = list(vals["range"])
                row = Adw.ComboRow(title=dev.label(code),
                                   model=Gtk.StringList.new([enum_name(o) for o in opts]))
                row.connect("notify::selected",
                            lambda r, _p, c=code, o=opts: self._set(c, o[r.get_selected()]))
                g.add(row)
                settings_rows += 1
                self.widgets[code] = ("enum", row, opts)
            elif typ == "Integer" and code.startswith("countdown"):
                row = Adw.ComboRow(title=dev.label(code),
                                   model=Gtk.StringList.new([t for _, t in COUNTDOWN_OPTIONS]))
                row.connect("notify::selected", lambda r, _p, c=code: self._set(
                    c, COUNTDOWN_OPTIONS[r.get_selected()][0]))
                g.add(row)
                settings_rows += 1
                self.widgets[code] = ("countdown", row, None)
            elif typ == "Integer" and "max" in vals:
                lo, hi = int(vals.get("min", 0)), int(vals["max"])
                if hi <= lo:
                    continue
                row = Adw.ActionRow(title=dev.label(code))
                scale = make_scale(lo, hi)
                scale.set_increments(max(1, int(vals.get("step", 1))), max(1, (hi - lo) // 10))
                scale.connect("value-changed", lambda s, c=code, r=row: self._on_scale(c, s, r))
                row.add_suffix(scale)
                g.add(row)
                settings_rows += 1
                self.widgets[code] = ("int", scale, row)
        # Nur anzeigen, wenn wirklich Zeilen drin sind (Schuko-Dosen und Verbrauch
        # stehen in self.widgets, gehören aber nicht in diese Gruppe)
        if settings_rows:
            self._groups.append(g)

        # Messwerte / Status (nur lesbar)
        codes = [c for c in list(dev.statuses) + list(dev.values)
                 if c not in funcs and c not in bools and c not in socket_codes
                 and c not in stat_codes]
        seen, shown = set(), []
        for c in codes:
            if c in seen:
                continue
            seen.add(c)
            if dev.spec(c).get("type") in SKIP_TYPES:
                continue
            shown.append(c)
        if shown:
            g = Adw.PreferencesGroup(title="Messwerte &amp; Status")
            for code in shown:
                row = Adw.ActionRow(title=dev.label(code), css_classes=["property"])
                g.add(row)
                self.widgets[code] = ("ro", row, None)
            self._groups.append(g)

        if not self._groups:
            g = Adw.PreferencesGroup(
                description="Für dieses Gerät liegen noch keine Daten vor. Mit ↻ aktualisieren "
                            "oder in der Hauptansicht neu nach Geräten suchen.")
            self._groups.append(g)
        for g in self._groups + [self.conn_group]:
            self.page.add(g)

    # ---------------- Zustand → Widgets ----------------
    def sync(self):
        dev = self.dev
        sig = (tuple(sorted(dev.functions)), tuple(sorted(dev.statuses)), tuple(sorted(dev.values)))
        if sig != self._sig:
            self._sig = sig
            self._rebuild()
        self._sync = True
        try:
            for code, (art, w, extra) in self.widgets.items():
                if code not in dev.values:
                    continue
                val = dev.values[code]
                if art == "bool":
                    w.set_active(bool(val))
                elif art == "socket":
                    w.set_on(bool(val))
                elif art == "stat":
                    w.set_label(format_value(code, val, dev.spec(code)))
                elif art == "enum" and val in extra:
                    w.set_selected(extra.index(val))
                elif art == "countdown":
                    secs = [s for s, _ in COUNTDOWN_OPTIONS]
                    w.set_selected(secs.index(val) if val in secs else 0)
                    w.set_subtitle(f"noch {val // 60} min" if val else "")
                elif art == "int":
                    w.set_value(float(val))
                    extra.set_subtitle(format_value(code, val, dev.spec(code)))
                elif art == "ro":
                    w.set_subtitle(GLib.markup_escape_text(format_value(code, val, dev.spec(code))))
        finally:
            self._sync = False
        self.conn_row.set_subtitle({"lokal": f"Lokal verbunden ({dev.ip}"
                                             f"{', v' + dev.version if uses_tuya_protocol(dev) else ''})",
                                    "cloud": "Über Tuya-Cloud"}.get(dev.state.transport,
                                                                    "Nicht erreichbar"))
        self.win.update_row(dev)

    # ---------------- Widgets → Gerät ----------------
    def _set(self, code, value):
        if not self._sync:
            self.dev.apply({code: value})
            self.win.update_row(self.dev)
            self.sync()

    def _tapo_camera_group(self) -> Adw.PreferencesGroup:
        """Kamerakonto der Tapo-Kamera (für RTSP) – nicht der TP-Link-Login."""
        info = config.load_devices().get(self.dev.id, {})
        g = Adw.PreferencesGroup(
            title="Kamerakonto",
            description="Für das Live-Bild: In der Tapo-App die Kamera öffnen → Zahnrad → "
                        "Erweiterte Einstellungen → Kamerakonto. Dort Benutzername und Passwort "
                        "anlegen und hier eintragen. Das ist nicht dein TP-Link-Login.")
        user = Adw.EntryRow(title="Benutzername", show_apply_button=True)
        user.set_text(info.get("camera_user", ""))
        user.connect("apply", lambda r: self._save_camera(camera_user=r.get_text().strip()))
        g.add(user)
        pw = Adw.PasswordEntryRow(title="Passwort", show_apply_button=True)
        pw.set_text(info.get("camera_password", ""))
        pw.connect("apply", lambda r: self._save_camera(camera_password=r.get_text()))
        g.add(pw)
        codes = [c for c, _ in TAPO_QUALITIES]
        quality = Adw.ComboRow(title="Bildqualität",
                               model=Gtk.StringList.new([n for _, n in TAPO_QUALITIES]))
        current = info.get("camera_quality", "stream1")
        quality.set_selected(codes.index(current) if current in codes else 0)
        quality.connect("notify::selected",
                        lambda r, _p: self._save_camera(camera_quality=codes[r.get_selected()]))
        g.add(quality)
        return g

    def _save_camera(self, **fields):
        config.update_device(self.dev.id, **fields)
        self.win.toast("Kamerakonto gespeichert.")

    def _set_many(self, codes, value):
        self.dev.apply({c: bool(value) for c in codes})
        self.win.update_row(self.dev)
        self.sync()

    def _on_scale(self, code, scale, row):
        val = int(scale.get_value())
        row.set_subtitle(format_value(code, val, self.dev.spec(code)))
        self._set(code, val)

    def _on_conn_apply(self, *_args):
        if self._sync:
            return
        self.dev.ip = self.ip_row.get_text().strip()
        self.dev.version = self.versions[self.ver_row.get_selected()]
        self.win.save_light_connection(self.dev)
        self.win.refresh_states([self.dev])


# --------------------------------------------------------------------------- #
# Favoriten & Rubriken
# --------------------------------------------------------------------------- #
KIND_SECTIONS = [
    ("light", "Lichter", "display-brightness-symbolic"),
    ("switch", "Steckdosen & Schalter", "ac-adapter-symbolic"),
    ("fan", "Ventilatoren", "weather-windy-symbolic"),
    ("other", "Weitere Geräte", "emblem-system-symbolic"),
]
SWITCH_ICON_CATEGORIES = {"kg", "tdq", "dlq", "znjdq", "szjqr"}


def device_icon(dev) -> str:
    if dev.category in CAMERA_CATEGORIES:
        return "camera-video-symbolic"
    kind = kind_of(dev)
    if kind == "light":
        return "display-brightness-symbolic"
    if kind == "switch":
        return "system-shutdown-symbolic" if dev.category in SWITCH_ICON_CATEGORIES \
            else "ac-adapter-symbolic"
    if kind == "fan":
        return "weather-windy-symbolic"
    return "emblem-system-symbolic"


def state_text(dev, checked: bool) -> str:
    """Kurzer Zustand, z. B. „An, 70 %, warmweiß“, „An, 12,3 W“ oder „Aus“."""
    if not dev.state.online:
        return "Nicht erreichbar" if checked else "Wird abgefragt …"
    if isinstance(dev, Light):
        st = dev.state
        if not st.on:
            return "Aus"
        parts = ["An"]
        if st.has_white or st.has_colour:
            parts.append(f"{light_level(st)} %")
        if getattr(dev, "music_on", False):
            parts.append("Sync-to-Sound")
        elif st.mode == "scene" and st.effect:
            parts.append(f"Effekt „{st.effect}“")
        elif st.mode == "scene" and getattr(dev, "effects", None):
            parts.append("Szene")
        elif st.mode == "colour" and st.has_colour:
            parts.append(colour_name(st.hue, st.sat))
        elif st.has_temp:
            parts.append(temp_name(st.temp))
        return ", ".join(parts)
    parts = []
    main = dev.main_switches()
    if main:
        n = sum(1 for c in main if dev.values.get(c))
        if len(main) == 1:
            parts.append("An" if n else "Aus")
        else:
            parts.append("Alle aus" if n == 0 else f"{n} von {len(main)} an")
    for code in SUMMARY_CODES:
        if code in dev.values and (code not in ONLY_WHEN_ON or not main or dev.any_on()):
            parts.append(format_value(code, dev.values[code], dev.spec(code)))
            break
    return ", ".join(parts) or "Online"


def list_subtitle(dev, checked: bool) -> str:
    text = state_text(dev, checked)
    short = vendor_short(dev)
    return f"{text}, {short}" if short else text


def scrolled(child) -> Gtk.ScrolledWindow:
    # tightening_threshold = maximum_size: volle Breite bis 640 px weitergeben. Sonst lässt
    # Adw.Clamp oberhalb von 400 px einen Teil der Breite als Rand stehen, und es passen
    # weniger Favoriten-Kacheln nebeneinander.
    clamp = Adw.Clamp(maximum_size=640, tightening_threshold=640, child=child,
                      margin_top=24, margin_bottom=24, margin_start=12, margin_end=12)
    return Gtk.ScrolledWindow(child=clamp, hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)


class Section(Gtk.Box):
    """Rubrik mit Symbol + Überschrift und einer Liste im Adwaita-Stil."""

    def __init__(self, title: str, icon: str):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._header = Gtk.Box(spacing=8, margin_start=4)
        self._header.append(Gtk.Image(icon_name=icon, css_classes=["section-icon"]))
        self._header.append(Gtk.Label(label=title, xalign=0, hexpand=True, css_classes=["heading"]))
        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, css_classes=["boxed-list"])
        self.append(self._header)
        self.append(self.list)

    def set_header_suffix(self, widget):
        self._header.append(widget)

    def add(self, row):
        self.list.append(row)

    def remove(self, row):
        self.list.remove(row)


class BaseTile(Gtk.FlowBoxChild):
    """Gemeinsame Kachel für Geräte und Gruppen: Symbolkreis, Schalter, Name, Zustand."""

    def __init__(self, win: "MainWindow", icon_name: str, name: str):
        super().__init__(css_classes=["fav-child"])
        self.win = win
        self._sync = False
        overlay = Gtk.Overlay()
        self.bg = TileBackground()
        self.bg.set_size_request(160, 146)
        overlay.set_child(self.bg)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, margin_top=14, margin_bottom=14,
                          margin_start=14, margin_end=14)
        top = Gtk.Box()
        icon_box = Gtk.Box(width_request=40, height_request=40, halign=Gtk.Align.START,
                           valign=Gtk.Align.START)
        icon_box.set_hexpand(False)   # sonst wird die Fläche in die Breite gezogen
        self.icon = Gtk.Image(icon_name=icon_name, pixel_size=20, hexpand=True,
                              vexpand=True, css_classes=["tile-icon"])
        icon_box.append(self.icon)
        top.append(icon_box)
        top.append(Gtk.Box(hexpand=True))
        self.switch = Gtk.Switch(valign=Gtk.Align.START)
        self.switch.update_property([Gtk.AccessibleProperty.LABEL], [f"{name} ein- oder ausschalten"])
        self.switch.connect("notify::active", self._on_switch)
        top.append(self.switch)
        content.append(top)

        bottom = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3, vexpand=True,
                         valign=Gtk.Align.END)
        # max_width_chars begrenzt die *bevorzugte* Breite: Sonst bestimmt der längste Text,
        # wie breit jede Kachel sein will, und es passen weniger Kacheln in eine Reihe.
        self.name = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=8,
                              hexpand=True, css_classes=["tile-name"])
        self.detail = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, max_width_chars=8,
                                hexpand=True, css_classes=["tile-detail"])
        bottom.append(self.name)
        bottom.append(self.detail)
        content.append(bottom)
        overlay.add_overlay(content)
        self.set_child(overlay)

    # Darstellung: "light" (leuchtet in rgb), "on" (grün, ohne Leuchten) oder "off"
    def paint(self, look: str, rgb=None, level: int = 0):
        bg = self.bg
        for cls in ("light-on", "plug-on", "off"):
            self.icon.remove_css_class(cls)
        if look == "light" and rgb is not None:
            bg.look, bg.glow, bg.glow_alpha = "light", rgb, 0.16 + 0.5 * max(0, min(100, level)) / 100
            self.icon.add_css_class("light-on")
        elif look == "on":
            bg.look, bg.glow, bg.glow_alpha = "on", None, 0
            self.icon.add_css_class("plug-on")
        else:
            bg.look, bg.glow, bg.glow_alpha = "off", None, 0
            self.icon.add_css_class("off")
        bg.queue_draw()
        (self.detail.remove_css_class if look != "off" else self.detail.add_css_class)("off")

    def set_switch(self, visible: bool, active: bool, sensitive: bool = True):
        self._sync = True
        self.switch.set_visible(visible)
        self.switch.set_active(bool(active))
        self._sync = False
        self.switch.set_sensitive(sensitive)

    def _on_switch(self, sw, _p):
        if not self._sync:
            self.toggled(sw.get_active())

    def toggled(self, on: bool):  # in Unterklassen
        pass


class FavoriteTile(BaseTile):
    """Ein Gerät als Kachel: leuchtet in der echten Lichtfarbe, Steckdosen zeigen Leistung."""

    def __init__(self, win: "MainWindow", dev):
        self.dev = dev
        super().__init__(win, device_icon(dev), dev.name)
        self.update()

    def _has_switch(self) -> bool:
        return isinstance(self.dev, Light) or bool(self.dev.main_switches())

    def toggled(self, on: bool):
        member_set(self.dev, None, on)
        self.win.device_changed(self.dev)

    def update(self):
        dev = self.dev
        online = dev.state.online
        has = self._has_switch()
        is_on = bool(member_is_on(dev)) if has else False
        self.set_switch(has, is_on, online or dev.can_local)
        lit = (is_on if has else online) and online
        if lit and isinstance(dev, Light):
            self.paint("light", light_rgb(dev.state), light_level(dev.state))
        else:
            self.paint("on" if lit else "off")
        self.name.set_label(dev.name)
        self.detail.set_label(state_text(dev, dev.id in self.win.checked))
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [f"{dev.name}, {self.detail.get_label()}"])


class GroupTile(BaseTile):
    """Eine Gruppe als Kachel – leuchtet in der Mischfarbe ihrer eingeschalteten Lampen."""

    def __init__(self, win: "MainWindow", group: dict):
        self.group = group
        super().__init__(win, "view-grid-symbolic", group["name"])
        self.update()

    def toggled(self, on: bool):
        self.win.set_group_power(self.group, on)

    def update(self):
        members = group_members(self.group, self.win.lights)
        on = [(d, c) for d, c in members if member_is_on(d, c) and d.state.online]
        self.set_switch(bool(members), bool(on))
        lights = [d for d, _c in on if isinstance(d, Light)]
        if lights:
            weights = [max(5, light_level(d.state)) for d in lights]
            total = sum(weights)
            rgb = tuple(sum(light_rgb(d.state)[i] * w for d, w in zip(lights, weights)) / total
                        for i in range(3))
            self.paint("light", rgb, max(light_level(d.state) for d in lights))
        else:
            self.paint("on" if on else "off")
        if not members:
            text = "Keine Geräte"
        elif not on:
            text = "Alle aus"
        elif len(on) == len(members):
            text = "Alle an" if len(members) > 1 else "An"
        else:
            text = f"{len(on)} von {len(members)} an"
        self.name.set_label(self.group["name"])
        self.detail.set_label(text)
        self.update_property([Gtk.AccessibleProperty.LABEL], [f"Gruppe {self.group['name']}, {text}"])


class HintTile(Gtk.FlowBoxChild):
    def __init__(self):
        super().__init__(css_classes=["fav-child"], focusable=False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.FILL,
                      css_classes=["hint-tile"])
        box.set_size_request(160, 146)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, vexpand=True,
                        valign=Gtk.Align.CENTER)
        inner.append(Gtk.Image(icon_name="non-starred-symbolic", halign=Gtk.Align.START))
        inner.append(Gtk.Label(label="Weitere Favoriten: auf der Geräteseite den Stern antippen.",
                               wrap=True, xalign=0, max_width_chars=14))
        box.append(inner)
        self.set_child(box)


def star_button(win: "MainWindow", dev) -> Gtk.ToggleButton:
    btn = Gtk.ToggleButton(active=dev.id in config.load_favorites(), valign=Gtk.Align.CENTER,
                           css_classes=["flat", "fav-star"])

    def sync():
        on = btn.get_active()
        btn.set_icon_name("starred-symbolic" if on else "non-starred-symbolic")
        (btn.add_css_class if on else btn.remove_css_class)("starred")
        btn.set_tooltip_text("Aus den Favoriten entfernen" if on else "Zu den Favoriten hinzufügen")

    def toggled(b):
        sync()
        win.set_favorite(dev, b.get_active())

    sync()
    btn.connect("toggled", toggled)
    return btn


# --------------------------------------------------------------------------- #
# Gruppen
# --------------------------------------------------------------------------- #
class GroupRow(Adw.ActionRow):
    def __init__(self, win: "MainWindow", group: dict):
        super().__init__(title=GLib.markup_escape_text(group["name"]), activatable=True)
        self.win, self.group = win, group
        self._sync = False
        self.add_prefix(Gtk.Image(icon_name="view-grid-symbolic"))
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("notify::active", self._on_switch)
        self.add_suffix(self.switch)
        self.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        self.connect("activated", lambda _r: win.open_group(self.group))
        self.update()

    def _on_switch(self, sw, _p):
        if not self._sync:
            self.win.set_group_power(self.group, sw.get_active())

    def update(self):
        members = group_members(self.group, self.win.lights)
        on = sum(1 for d, c in members if member_is_on(d, c))
        self._sync = True
        self.switch.set_active(on > 0)
        self._sync = False
        self.switch.set_sensitive(bool(members))
        self.set_subtitle(f"{len(members)} Gerät(e) · {on} an" if members else "Keine Geräte")


class GroupPage(Adw.NavigationPage):
    """Gruppe schalten und Mitglieder einzeln bedienen."""

    def __init__(self, win: "MainWindow", group: dict):
        super().__init__(title=group["name"], tag=f"group-{group['id']}")
        self.win, self.group = win, group
        self._sync = False
        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        edit = Gtk.Button(icon_name="document-edit-symbolic", tooltip_text="Gruppe bearbeiten")
        edit.connect("clicked", lambda _b: win.edit_group(self.group))
        header.pack_end(edit)
        view.add_top_bar(header)
        self.page = Adw.PreferencesPage()
        view.set_content(self.page)
        self.set_child(view)
        self._groups = []
        self.rebuild()

    def set_group(self, group: dict):
        self.group = group
        self.set_title(group["name"])
        self.rebuild()

    def rebuild(self):
        for g in self._groups:
            self.page.remove(g)
        self._groups, self.rows = [], []
        members = group_members(self.group, self.win.lights)

        g = Adw.PreferencesGroup()
        row = Adw.ActionRow(title="Ganze Gruppe")
        box = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
        for label, on in (("Alle an", True), ("Alle aus", False)):
            b = Gtk.Button(label=label)
            b.connect("clicked", lambda _b, on=on: self.win.set_group_power(self.group, on))
            box.append(b)
        box.set_sensitive(bool(members))
        row.add_suffix(box)
        g.add(row)
        self._groups.append(g)

        g = Adw.PreferencesGroup(title="Geräte in der Gruppe")
        if not members:
            g.set_description("Noch keine Geräte – über das Stift-Symbol oben rechts hinzufügen.")
        for dev, channel in members:
            r = Adw.SwitchRow(title=GLib.markup_escape_text(member_label(dev, channel)))
            r.connect("notify::active", lambda w, _p, d=dev, c=channel: self._on_member(d, c, w))
            g.add(r)
            self.rows.append((dev, channel, r))
        self._groups.append(g)
        for g in self._groups:
            self.page.add(g)
        self.sync()

    def sync(self):
        self._sync = True
        for dev, channel, r in self.rows:
            r.set_active(member_is_on(dev, channel))
            sub = transport_text(dev)
            r.set_subtitle(GLib.markup_escape_text((f"{vendor_short(dev)} · " if vendor_short(dev) else "") + sub))
        self._sync = False

    def _on_member(self, dev, channel, row):
        if not self._sync:
            member_set(dev, channel, row.get_active())
            self.win.device_changed(dev)


class GroupEditPage(Adw.NavigationPage):
    """Neue Gruppe anlegen oder bestehende bearbeiten."""

    def __init__(self, win: "MainWindow", group: dict | None):
        is_new = group is None
        super().__init__(title="Neue Gruppe" if is_new else "Gruppe bearbeiten",
                         tag=f"group-edit-{'new' if is_new else group['id']}")
        self.win = win
        self.group = group or {"name": "", "members": []}
        selected = {(m.get("device"), m.get("channel") or None)
                    for m in self.group.get("members", [])}
        self.checks = []  # (device_id, channel, CheckButton)

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        save = Gtk.Button(label="Speichern", css_classes=["suggested-action"])
        save.connect("clicked", self._on_save)
        header.pack_end(save)
        view.add_top_bar(header)
        self.banner = Adw.Banner()
        view.add_top_bar(self.banner)
        page = Adw.PreferencesPage()
        view.set_content(page)
        self.set_child(view)

        g = Adw.PreferencesGroup()
        self.name_row = Adw.EntryRow(title="Name der Gruppe (z. B. „Wohnzimmer“)")
        self.name_row.set_text(self.group.get("name", ""))
        g.add(self.name_row)
        page.add(g)

        titles = {"light": "Lichter", "switch": "Steckdosen & Schalter", "fan": "Ventilatoren",
                  "other": "Weitere Geräte"}
        devices = sorted(win.lights.values(), key=lambda d: d.name.lower())
        for kind, title in titles.items():
            devs = [d for d in devices if kind_of(d) == kind]
            if not devs:
                continue
            g = Adw.PreferencesGroup(title=title)
            for dev in devs:
                name = GLib.markup_escape_text(dev.name)
                sub = vendor_short(dev)
                channels = dev.main_switches() if isinstance(dev, GenericDevice) else []
                if len(channels) > 1:
                    exp = Adw.ExpanderRow(title=GLib.markup_escape_text(name),
                                          subtitle="Ganzes Gerät oder einzelne Kanäle")
                    exp.add_row(self._check_row("Ganzes Gerät", dev.id, None, selected))
                    for c in channels:
                        exp.add_row(self._check_row(GLib.markup_escape_text(dev.label(c)),
                                                    dev.id, c, selected))
                    if any(d == dev.id for d, _c in selected):
                        exp.set_expanded(True)
                    g.add(exp)
                else:
                    g.add(self._check_row(name, dev.id, None, selected, sub))
            page.add(g)

        if not is_new:
            g = Adw.PreferencesGroup()
            delete = Gtk.Button(label="Gruppe löschen", halign=Gtk.Align.CENTER,
                                css_classes=["pill", "destructive-action"])
            delete.connect("clicked", self._on_delete)
            g.add(delete)
            page.add(g)

    def _check_row(self, title, dev_id, channel, selected, subtitle=""):
        check = Gtk.CheckButton(valign=Gtk.Align.CENTER, active=(dev_id, channel) in selected)
        row = Adw.ActionRow(title=title, subtitle=subtitle, activatable_widget=check)
        row.add_prefix(check)
        self.checks.append((dev_id, channel, check))
        return row

    def _on_save(self, _btn):
        name = self.name_row.get_text().strip()
        if not name:
            self.banner.set_title("Bitte einen Namen für die Gruppe eingeben.")
            self.banner.set_revealed(True)
            return
        members = [{"device": d, "channel": c} for d, c, chk in self.checks if chk.get_active()]
        # „Ganzes Gerät“ schließt einzelne Kanäle desselben Geräts ein
        whole = {m["device"] for m in members if not m["channel"]}
        members = [m for m in members if not m["channel"] or m["device"] not in whole]
        group = config.save_group(dict(self.group, name=name, members=members))
        self.win.group_saved(group)

    def _on_delete(self, _btn):
        dlg = Adw.AlertDialog(heading=f"„{self.group['name']}“ löschen?",
                              body="Die Geräte selbst bleiben erhalten.")
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("delete", "Löschen")
        dlg.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("cancel")
        dlg.connect("response", lambda _d, r: r == "delete" and self.win.group_deleted(self.group["id"]))
        dlg.present(self.win)


# --------------------------------------------------------------------------- #
# Kamera: Live-Bild läuft als eigener Prozess (siehe camera_viewer.py)
# --------------------------------------------------------------------------- #
SIGNAL_NAMES = {11: "Speicherzugriffsfehler", 6: "Programmabbruch", 9: "beendet",
                4: "unzulässiger Befehl", 7: "Busfehler", 8: "Rechenfehler"}


class CameraProcess:
    """Startet das Videofenster als eigenen Prozess und meldet Abstürze an die App."""

    def __init__(self, win: "MainWindow", dev, safe: bool = False):
        self.win, self.dev, self.safe = win, dev, safe
        self.lines: list[str] = []
        pkg_root = str(Path(__file__).resolve().parent.parent)
        env = dict(os.environ)
        env["PYTHONPATH"] = pkg_root + os.pathsep + env.get("PYTHONPATH", "")
        if safe:
            # Sicherer Modus: Software-Zeichnen, Bilder selbst übergeben
            env["GSK_RENDERER"] = "cairo"
            env["TUYA_LED_SINK"] = "appsink"
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "tuya_led.camera_viewer", "--device", dev.id],
            cwd=pkg_root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
            text=True, errors="replace")
        threading.Thread(target=self._watch, daemon=True).start()

    @property
    def running(self) -> bool:
        return self.proc.poll() is None

    def _watch(self):
        for line in self.proc.stderr:
            line = line.rstrip()
            sys.stderr.write(f"[Kamera] {line}\n")
            self.lines = (self.lines + [line])[-40:]
        code = self.proc.wait()
        GLib.idle_add(self.win.camera_finished, self, code)

    def describe_exit(self, code: int) -> str:
        if code < 0:
            sig = -code
            return f"Das Videofenster ist abgestürzt ({SIGNAL_NAMES.get(sig, 'Signal')}, Signal {sig})."
        return f"Das Videofenster wurde mit Fehlercode {code} beendet."


# --------------------------------------------------------------------------- #
# QR-Code-Anzeige
# --------------------------------------------------------------------------- #
class QrView(Gtk.DrawingArea):
    def __init__(self, data: str):
        super().__init__(content_width=260, content_height=260, halign=Gtk.Align.CENTER)
        import qrcode  # python3-qrcode
        qr = qrcode.QRCode(border=3, error_correction=qrcode.constants.ERROR_CORRECT_M)
        qr.add_data(data)
        qr.make(fit=True)
        self.matrix = qr.get_matrix()
        self.set_draw_func(self._draw)

    def _draw(self, _area, cr, w, h):
        n = len(self.matrix)
        size = min(w, h)
        cell = size / n
        ox, oy = (w - size) / 2, (h - size) / 2
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(ox, oy, size, size)
        cr.fill()
        cr.set_source_rgb(0, 0, 0)
        for y, row in enumerate(self.matrix):
            for x, filled in enumerate(row):
                if filled:
                    cr.rectangle(ox + x * cell, oy + y * cell, cell + 0.4, cell + 0.4)
        cr.fill()


def help_rows(expander: Adw.ExpanderRow, steps: list[str]) -> None:
    for text in steps:
        lbl = Gtk.Label(label=text, use_markup=True, wrap=True, xalign=0,
                        margin_top=8, margin_bottom=8, margin_start=12, margin_end=12)
        r = Adw.PreferencesRow(activatable=False)
        r.set_child(lbl)
        expander.add_row(r)


# --------------------------------------------------------------------------- #
# Tapo-Kamera von Hand hinzufügen (nur Live-Bild, ohne Gerätesuche)
# --------------------------------------------------------------------------- #
class AddCameraDialog(Adw.Dialog):
    def __init__(self, win: "MainWindow"):
        super().__init__(title="Tapo-Kamera hinzufügen", content_width=480, content_height=560)
        self.win = win
        view = Adw.ToolbarView()
        header = Adw.HeaderBar(show_end_title_buttons=False, show_start_title_buttons=False)
        cancel = Gtk.Button(label="Abbrechen")
        cancel.connect("clicked", lambda _b: self.close())
        header.pack_start(cancel)
        save = Gtk.Button(label="Hinzufügen", css_classes=["suggested-action"])
        save.connect("clicked", self._on_save)
        header.pack_end(save)
        view.add_top_bar(header)
        self.banner = Adw.Banner()
        view.add_top_bar(self.banner)

        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Für Kameras, die die Gerätesuche nicht findet. Die App zeigt dann nur das "
                        "Live-Bild (RTSP) – dafür reicht das Kamerakonto aus der Tapo-App: Kamera "
                        "öffnen → Zahnrad → Erweiterte Einstellungen → Kamerakonto.")
        self.name_row = Adw.EntryRow(title="Name (z. B. „Kamera Flur“)")
        self.ip_row = Adw.EntryRow(title="IP-Adresse (z. B. 192.168.178.69)")
        g.add(self.name_row)
        g.add(self.ip_row)
        page.add(g)
        g = Adw.PreferencesGroup(title="Kamerakonto")
        self.user_row = Adw.EntryRow(title="Benutzername")
        self.pw_row = Adw.PasswordEntryRow(title="Passwort")
        self.codes = [c for c, _ in TAPO_QUALITIES]
        self.quality_row = Adw.ComboRow(title="Bildqualität",
                                        model=Gtk.StringList.new([n for _, n in TAPO_QUALITIES]))
        for w in (self.user_row, self.pw_row, self.quality_row):
            g.add(w)
        page.add(g)
        view.set_content(page)
        self.set_child(view)

    def _on_save(self, _btn):
        ip = self.ip_row.get_text().strip()
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            self.banner.set_title("Bitte eine gültige IP-Adresse eingeben, z. B. 192.168.178.69.")
            self.banner.set_revealed(True)
            return
        info = camera_only_info(ip, name=self.name_row.get_text().strip() or None)
        tapo_acc = next((a["id"] for a in config.load_accounts() if a.get("mode") == "tapo"), "")
        config.update_device(info["id"], **info, account=tapo_acc, manual=True,
                             camera_user=self.user_row.get_text().strip(),
                             camera_password=self.pw_row.get_text(),
                             camera_quality=self.codes[self.quality_row.get_selected()])
        self.close()
        self.win.camera_added(info["id"])


# --------------------------------------------------------------------------- #
# Konten-Dialog
# --------------------------------------------------------------------------- #
MODE_INFO = {
    "smartlife": ("phone-symbolic", "Smart-Life-/Tuya-App"),
    "developer": ("dialog-password-symbolic", "Tuya-Developer-Projekt"),
    "tapo": ("network-wireless-symbolic", "TP-Link Tapo"),
    "wiz": ("display-brightness-symbolic", "Philips WiZ"),
    "ledvance": ("preferences-other-symbolic", "Ledvance / Osram Smart+ WiFi"),
    "xiaomi": ("weather-windy-symbolic", "Xiaomi / Mi Home"),
    "govee": ("network-workgroup-symbolic", "Govee"),
    "nanoleaf": ("view-grid-symbolic", "Nanoleaf"),
}


class DiagnoseWindow(Adw.Window):
    """Führt diagnose.py in einem eigenen Fenster aus und zeigt die Ausgabe live an."""

    SCRIPT = Path(__file__).resolve().parent.parent / "diagnose.py"

    def __init__(self, parent: Gtk.Window | None = None):
        super().__init__(title="Diagnose", default_width=760, default_height=640,
                         transient_for=parent)
        self._proc = None
        self._gen = 0              # verwirft Ausgaben eines abgebrochenen Laufs

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title="Diagnose", subtitle="")
        header.set_title_widget(self.title)
        self.copy_btn = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="Ausgabe kopieren")
        self.copy_btn.connect("clicked", self._copy)
        self.rerun_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Erneut ausführen")
        self.rerun_btn.connect("clicked", lambda _b: self.start())
        header.pack_start(self.rerun_btn)
        header.pack_end(self.copy_btn)
        view.add_top_bar(header)

        self.text = Gtk.TextView(editable=False, monospace=True, cursor_visible=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, top_margin=12, bottom_margin=12,
                                 left_margin=14, right_margin=14)
        self.buf = self.text.get_buffer()
        self.buf.create_tag("head", weight=Pango.Weight.BOLD)
        self.buf.create_tag("bad", foreground=theme.color("red"))
        self.buf.create_tag("good", foreground=theme.color("green"))
        self.scroller = Gtk.ScrolledWindow(child=self.text, vexpand=True)
        view.set_content(self.scroller)

        self.toast = Adw.ToastOverlay(child=view)
        self.set_content(self.toast)
        self.connect("close-request", self._on_close)
        self.start()

    # ---------------- Lauf ----------------
    def start(self):
        self._stop()
        self._gen += 1
        gen = self._gen
        self.buf.set_text("")
        self.rerun_btn.set_sensitive(False)
        self.title.set_subtitle("Läuft … (der LAN-Scan dauert ca. 20 Sekunden)")
        if not self.SCRIPT.exists():
            self._append(f"diagnose.py nicht gefunden ({self.SCRIPT}).\n"
                         "Bitte die App mit install.sh neu installieren.\n", gen)
            self._finished(1, gen)
            return
        env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONWARNINGS="ignore")
        try:
            self._proc = subprocess.Popen(
                [sys.executable, "-u", str(self.SCRIPT)], cwd=str(self.SCRIPT.parent),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                text=True, encoding="utf-8", errors="replace", env=env)
        except OSError as exc:
            self._append(f"Konnte die Diagnose nicht starten: {exc}\n", gen)
            self._finished(1, gen)
            return
        threading.Thread(target=self._reader, args=(self._proc, gen), daemon=True).start()

    def _reader(self, proc, gen):
        for line in proc.stdout:
            GLib.idle_add(self._append, line, gen)
        code = proc.wait()
        GLib.idle_add(self._finished, code, gen)

    NOISE = ("libEGL warning", "MESA:", "Gtk-WARNING", "Gdk-WARNING", "Unable to acquire session bus")

    def _append(self, line: str, gen: int):
        if gen != self._gen or line.startswith(self.NOISE):
            return False
        end = self.buf.get_end_iter()
        tags = []
        if line.startswith("==="):
            tags = ["head"]
        elif any(w in line for w in ("FEHLER", "FEHLT", "NEIN", "ABGELEHNT")):
            tags = ["bad"]
        elif "erreichbar: ja" in line:
            tags = ["good"]
        self.buf.insert_with_tags_by_name(end, line, *tags) if tags else self.buf.insert(end, line)
        adj = self.scroller.get_vadjustment()
        GLib.idle_add(lambda: adj.set_value(adj.get_upper()) and False)
        return False

    def _finished(self, code: int, gen: int):
        if gen != self._gen:
            return False
        self._proc = None
        self.rerun_btn.set_sensitive(True)
        self.title.set_subtitle("Fertig" if code == 0 else f"Beendet mit Fehler (Code {code})")
        return False

    def _stop(self):
        proc, self._proc = self._proc, None
        if proc and proc.poll() is None:
            proc.terminate()

    def _on_close(self, *_):
        self._gen += 1
        self._stop()
        return False

    def _copy(self, _btn):
        text = self.buf.get_text(self.buf.get_start_iter(), self.buf.get_end_iter(), False)
        self.get_clipboard().set(text)
        self.toast.add_toast(Adw.Toast(title="Ausgabe kopiert – sie enthält keine Passwörter oder Keys",
                                       timeout=3))


class AccountDialog(Adw.Dialog):
    POLL_SECONDS = 2
    POLL_MAX = 150  # 5 Minuten

    def __init__(self, win: "MainWindow"):
        super().__init__(title="Konten", content_width=520, content_height=700)
        self.win = win
        self._poll_id = 0
        self._poll_busy = False
        self._poll_count = 0
        self._qr_token = None
        self._user_code = ""
        self.nav = Adw.NavigationView()
        self.nav.connect("popped", lambda *_: self._stop_poll())
        self.set_child(self.nav)
        self.nav.add(self._overview_page())
        self.connect("closed", lambda *_: self._stop_poll())

    @staticmethod
    def _page(title, content, end_button=None):
        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        if end_button:
            header.pack_end(end_button)
        view.add_top_bar(header)
        banner = Adw.Banner()
        view.add_top_bar(banner)
        view.set_content(content)
        return Adw.NavigationPage(title=title, child=view), banner

    @staticmethod
    def _error(banner, msg):
        banner.set_title(GLib.markup_escape_text(msg.replace("\n", " – ")))
        banner.set_revealed(True)

    @staticmethod
    def _label_row(group) -> Adw.EntryRow:
        row = Adw.EntryRow(title="Bezeichnung (optional, z. B. „Wohnung“)")
        group.add(row)
        return row

    # ---------------- Übersicht ----------------
    def _overview_page(self):
        page = Adw.PreferencesPage()
        self.accounts_group = Adw.PreferencesGroup(title="Verbundene Konten")
        page.add(self.accounts_group)
        self._account_rows = []
        self._fill_accounts()

        g = Adw.PreferencesGroup(title="Konto hinzufügen")
        for mode, sub, builder in (
            ("smartlife", "Empfohlen für Tuya – QR-Code scannen, kein Developer-Konto nötig",
             self._smartlife_page),
            ("tapo", "Tapo-Steckdosen, -Lampen und -Leisten (auch Kasa) – lokal im Heimnetz",
             self._tapo_page),
            ("wiz", "WiZ-Lampen und -Steckdosen – ohne Konto, lokal im Heimnetz",
             self._wiz_page),
            ("ledvance", "Geräte aus der Ledvance-App – mit Geräte-ID und Local Key",
             self._ledvance_page),
            ("xiaomi", "Xiaomi-Ventilatoren aus Mi Home – mit IP-Adresse und Token",
             self._xiaomi_page),
            ("govee", "Govee-Lampen und -Strips – lokal, „LAN Control“ in der Govee-App",
             self._govee_page),
            ("nanoleaf", "Panels und Lines – lokal, per Knopfdruck koppeln",
             self._nanoleaf_page),
            ("developer", "Access ID &amp; Secret von iot.tuya.com", self._developer_page),
        ):
            icon, title = MODE_INFO[mode]
            row = Adw.ActionRow(title=title, subtitle=sub, activatable=True)
            row.add_prefix(Gtk.Image(icon_name=icon))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda _r, b=builder: self.nav.push(b()))
            g.add(row)
        page.add(g)

        g = Adw.PreferencesGroup(title="Sicherheit")
        loc = config.secrets_location()
        sub = {"keyring": "Im Schlüsselbund der Anmeldung – verschlüsselt, mit dem "
                          "Anmeldekennwort entsperrt",
               "mixed": "Teils im Schlüsselbund, teils in den Konfigurationsdateien – "
                        "der Rest wird beim nächsten Start verschoben",
               "file": "In den Konfigurationsdateien (nur für dich lesbar). Für den "
                       "Schlüsselbund libsecret installieren und neu starten"}[loc]
        if loc == "file" and config.keyring.disabled():
            sub = "In den Konfigurationsdateien (TUYA_LED_NO_KEYRING ist gesetzt)"
        row = Adw.ActionRow(title="Kennwörter und Schlüssel", subtitle=sub)
        row.add_prefix(Gtk.Image(icon_name="channel-secure-symbolic" if loc == "keyring"
                                 else "dialog-warning-symbolic"))
        g.add(row)
        page.add(g)

        g = Adw.PreferencesGroup(title="Fehlersuche")
        row = Adw.ActionRow(title="Diagnose ausführen",
                            subtitle="Prüft Pakete, Konten und Erreichbarkeit der Geräte – "
                                     "in einem eigenen Fenster", activatable=True)
        row.add_prefix(Gtk.Image(icon_name="utilities-terminal-symbolic"))
        row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        row.connect("activated", lambda _r: self._open_diagnose())
        g.add(row)
        page.add(g)
        nav_page, _ = self._page("Konten", page)
        return nav_page

    def _open_diagnose(self):
        win = getattr(self.win, "_diagnose_win", None)
        if win is not None and win.get_visible():
            win.present()     # schon offen – nach vorne holen statt zweimal laufen lassen
            return
        self.win._diagnose_win = DiagnoseWindow(self.win)
        self.win._diagnose_win.present()

    def _fill_accounts(self):
        for row in self._account_rows:
            self.accounts_group.remove(row)
        self._account_rows = []
        accounts = config.load_accounts()
        if not accounts:
            row = Adw.ActionRow(title="Noch kein Konto verbunden", css_classes=["dim-label"])
            self.accounts_group.add(row)
            self._account_rows.append(row)
            return
        devices = config.load_devices()
        for acc in accounts:
            icon, kind = MODE_INFO.get(acc.get("mode", "developer"), MODE_INFO["developer"])
            n = sum(1 for d in devices.values() if d.get("account") == acc["id"])
            row = Adw.ActionRow(title=GLib.markup_escape_text(acc.get("label") or acc["id"]),
                                subtitle=GLib.markup_escape_text(f"{kind} · {n} Gerät(e)"))
            row.add_prefix(Gtk.Image(icon_name=icon))
            btn = Gtk.Button(icon_name="user-trash-symbolic", valign=Gtk.Align.CENTER,
                             tooltip_text="Konto entfernen", css_classes=["flat"])
            btn.connect("clicked", lambda _b, a=acc: self._confirm_remove(a))
            row.add_suffix(btn)
            self.accounts_group.add(row)
            self._account_rows.append(row)

    def _confirm_remove(self, acc):
        name = acc.get("label") or acc["id"]
        dlg = Adw.AlertDialog(heading=f"„{name}“ entfernen?",
                              body="Das Konto und seine Geräte werden aus der App entfernt. "
                                   "In der Hersteller-App (Smart Life, Tapo, WiZ, Ledvance, Mi Home, "
                                   "Govee, Nanoleaf) "
                                   "ändert sich nichts.")
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("remove", "Entfernen")
        dlg.set_response_appearance("remove", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_default_response("cancel")

        def on_response(_d, resp):
            if resp == "remove":
                self.win.remove_account(acc["id"])
                self._fill_accounts()

        dlg.connect("response", on_response)
        dlg.present(self)

    # ---------------- Smart Life ----------------
    def _smartlife_page(self):
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Du meldest dich mit deinem normalen Smart-Life- bzw. Tuya-Smart-Konto an "
                        "und bestätigst die Anmeldung per QR-Code in der App. Für ein zweites "
                        "Konto einfach mit dem anderen Konto in der App scannen.")
        exp = Adw.ExpanderRow(title="Wo finde ich den Benutzercode?")
        help_rows(exp, [
            "1. Die <b>Smart-Life</b>- bzw. <b>Tuya-Smart</b>-App öffnen.",
            "2. Unten auf <b>Ich</b> tippen, dann oben rechts auf das <b>Zahnrad</b> (Einstellungen).",
            "3. <b>Konto und Sicherheit</b> → <b>Benutzercode</b> – den Code abschreiben.",
        ])
        g.add(exp)
        self.code_row = Adw.EntryRow(title="Benutzercode")
        self.code_row.connect("entry-activated", lambda *_: self._start_qr())
        g.add(self.code_row)
        self.sl_label = self._label_row(g)
        page.add(g)

        g = Adw.PreferencesGroup()
        self.qr_btn = Gtk.Button(label="QR-Code anzeigen", halign=Gtk.Align.CENTER,
                                 css_classes=["pill", "suggested-action"])
        self.qr_btn.connect("clicked", lambda _b: self._start_qr())
        g.add(self.qr_btn)
        page.add(g)

        page.add(Adw.PreferencesGroup(
            description="Hinweis: Tuya vergibt für diese Anmeldung keine eigenen Kennungen an "
                        "Privatleute. Die App nutzt deshalb – wie andere Community-Tools – die "
                        "Kennung der Home-Assistant-Integration. In der App kann sie daher als "
                        "„Home Assistant“ erscheinen."))
        nav_page, self.sl_banner = self._page("Smart-Life-App", page)
        return nav_page

    def _start_qr(self):
        code = self.code_row.get_text().strip()
        if not code:
            self._error(self.sl_banner, "Bitte den Benutzercode aus der App eingeben.")
            return
        self.sl_banner.set_revealed(False)
        self.qr_btn.set_sensitive(False)
        self.qr_btn.set_label("Fordere QR-Code an …")

        def work():
            try:
                token = qr_login_start(code)
                GLib.idle_add(self._show_qr, code, token, None)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._show_qr, code, None, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _show_qr(self, code, token, err):
        self.qr_btn.set_sensitive(True)
        self.qr_btn.set_label("QR-Code anzeigen")
        if err:
            self._error(self.sl_banner, err)
            return
        try:
            qr = QrView(f"tuyaSmart--qrLogin?token={token}")
        except ImportError:
            self._error(self.sl_banner, "Das Paket python3-qrcode fehlt: sudo dnf install python3-qrcode")
            return
        self._user_code, self._qr_token = code, token

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, valign=Gtk.Align.CENTER,
                      margin_top=24, margin_bottom=24, margin_start=24, margin_end=24)
        frame = Gtk.Box(halign=Gtk.Align.CENTER, css_classes=["card"])
        for side in ("top", "bottom", "start", "end"):
            getattr(qr, f"set_margin_{side}")(12)
        frame.append(qr)
        box.append(frame)
        box.append(Gtk.Label(
            label="In der <b>Smart-Life-App</b>: <b>Ich</b> → Scan-Symbol oben rechts → "
                  "diesen Code scannen und die Anmeldung bestätigen.",
            use_markup=True, wrap=True, justify=Gtk.Justification.CENTER))
        status = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        status.append(spinner)
        self.qr_status = Gtk.Label(label="Warte auf Bestätigung …", css_classes=["dim-label"])
        status.append(self.qr_status)
        box.append(status)
        scroller = Gtk.ScrolledWindow(child=box, hscrollbar_policy=Gtk.PolicyType.NEVER)
        page, self.qr_banner = self._page("QR-Code scannen", scroller)
        self.nav.push(page)

        self._poll_count = 0
        self._poll_id = GLib.timeout_add_seconds(self.POLL_SECONDS, self._poll_tick)

    def _stop_poll(self):
        if self._poll_id:
            GLib.source_remove(self._poll_id)
            self._poll_id = 0

    def _poll_tick(self):
        if self._poll_busy:
            return GLib.SOURCE_CONTINUE
        self._poll_count += 1
        if self._poll_count > self.POLL_MAX:
            self._poll_id = 0
            self.nav.pop()
            self._error(self.sl_banner, "Der QR-Code ist abgelaufen. Bitte erneut anfordern.")
            return GLib.SOURCE_REMOVE
        self._poll_busy = True
        token, code = self._qr_token, self._user_code

        def work():
            try:
                info = qr_login_poll(token, code)
            except Exception:  # noqa: BLE001 – Netzwerkfehler: einfach weiter versuchen
                info = None
            GLib.idle_add(self._poll_result, info)

        threading.Thread(target=work, daemon=True).start()
        return GLib.SOURCE_CONTINUE

    def _poll_result(self, info):
        self._poll_busy = False
        if not info or not self._poll_id:
            return
        self._stop_poll()
        self.qr_status.set_label("Bestätigt – lade Geräte …")
        acc = config.smartlife_account(self._user_code, info, self.sl_label.get_text())
        self._verify(acc, lambda obj: obj.list_devices(), self.qr_banner)

    # ---------------- Tapo ----------------
    def _tapo_page(self):
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Tapo-Geräte werden direkt im Heimnetz gesteuert. Die Zugangsdaten deiner "
                        "Tapo-App (TP-Link-ID) braucht die App nur, um die verschlüsselte "
                        "Verbindung zu den Geräten aufzubauen – sie gehen an keinen Server.")
        exp = Adw.ExpanderRow(title="Wichtig: Drittanbieter-Kompatibilität einschalten",
                              subtitle="Bei neuerer Tapo-Firmware nötig")
        help_rows(exp, [
            "1. Die <b>Tapo</b>-App öffnen.",
            "2. <b>Ich</b> → <b>Tapo Lab</b> → <b>Kompatibilität mit Drittanbietern</b> einschalten.",
            "3. Der PC muss im selben Netz wie die Geräte sein (kein Gast-WLAN, kein VPN).",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(title="TP-Link-ID")
        self.tapo_user = Adw.EntryRow(title="E-Mail-Adresse")
        self.tapo_pass = Adw.PasswordEntryRow(title="Passwort")
        g.add(self.tapo_user)
        g.add(self.tapo_pass)
        self.tapo_label = self._label_row(g)
        page.add(g)

        self.tapo_btn = Gtk.Button(label="Verbinden", css_classes=["suggested-action"])
        self.tapo_btn.connect("clicked", self._on_tapo_save)
        nav_page, self.tapo_banner = self._page("TP-Link Tapo", page, self.tapo_btn)
        return nav_page

    def _on_tapo_save(self, _btn):
        user, pw = self.tapo_user.get_text().strip(), self.tapo_pass.get_text()
        if not user or not pw:
            self._error(self.tapo_banner, "Bitte E-Mail-Adresse und Passwort eingeben.")
            return
        self.tapo_btn.set_sensitive(False)
        self.tapo_btn.set_label("Suche Geräte …")
        acc = config.tapo_account(user, pw, self.tapo_label.get_text())
        self._verify(acc, lambda obj: obj.discover(), self.tapo_banner, self.tapo_btn)

    # ---------------- WiZ ----------------
    def _wiz_acc(self):
        return next((a for a in config.load_accounts() if a.get("mode") == "wiz"), None)

    def _wiz_page(self):
        existing = self._wiz_acc()
        self._wiz_names = dict((existing or {}).get("names") or {})
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="WiZ-Lampen und -Steckdosen werden direkt im Heimnetz gesteuert – "
                        "ohne Konto und ohne Cloud. Die App findet sie automatisch. Die Geräte "
                        "müssen dafür einmal in der WiZ-App eingerichtet sein.")
        exp = Adw.ExpanderRow(title="Signierschlüssel – nur bei neuerer Firmware nötig",
                              subtitle="Wenn sich Lampen anzeigen, aber nicht schalten lassen")
        help_rows(exp, [
            "Neuere WiZ-Firmware nimmt Befehle nur noch signiert an. Der Schlüssel gilt für "
            "dein ganzes Zuhause.",
            "1. In der <b>WiZ</b>-App das Zuhause für die <b>lokale Integration exportieren</b> "
            "(JSON-Datei).",
            "2. Die Datei unten mit „Exportdatei wählen …“ öffnen – oder den Wert von "
            "<tt>udp_signing_key</tt> (32 Zeichen) einfügen.",
            "Enthält die Datei auch Gerätenamen, übernimmt die App sie.",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(title="Signierschlüssel (optional)")
        self.wiz_key = Adw.PasswordEntryRow(title="udp_signing_key")
        if existing:
            self.wiz_key.set_text(existing.get("signing_key", ""))
        g.add(self.wiz_key)
        pick = Adw.ButtonRow(title="Exportdatei wählen …") if hasattr(Adw, "ButtonRow") else None
        if pick is not None:
            pick.connect("activated", lambda _r: self._wiz_pick_export())
            g.add(pick)
        else:
            btn = Gtk.Button(label="Exportdatei wählen …", halign=Gtk.Align.START, margin_top=8)
            btn.connect("clicked", lambda _b: self._wiz_pick_export())
            g.add(btn)
        self.wiz_names_row = Adw.ActionRow(title="Gerätenamen aus dem Export",
                                           css_classes=["property"])
        self._show_wiz_names()
        g.add(self.wiz_names_row)
        page.add(g)

        self.wiz_btn = Gtk.Button(label="Speichern & suchen" if existing else "Geräte suchen",
                                  css_classes=["suggested-action"])
        self.wiz_btn.connect("clicked", self._on_wiz_save)
        nav_page, self.wiz_banner = self._page("Philips WiZ", page, self.wiz_btn)
        return nav_page

    def _show_wiz_names(self):
        n = len(self._wiz_names)
        self.wiz_names_row.set_visible(n > 0)
        self.wiz_names_row.set_subtitle(f"{n} Name(n) übernommen")

    def _wiz_pick_export(self):
        dlg = Gtk.FileDialog(title="WiZ-Export öffnen")
        flt = Gtk.FileFilter(name="JSON-Dateien")
        flt.add_pattern("*.json")
        store = Gio.ListStore.new(Gtk.FileFilter)
        store.append(flt)
        dlg.set_filters(store)

        def done(d, res):
            try:
                f = d.open_finish(res)
            except GLib.Error:
                return   # abgebrochen
            self._wiz_read_export(f.get_path())

        dlg.open(self.get_root() if isinstance(self.get_root(), Gtk.Window) else None, None, done)

    def _wiz_read_export(self, path):
        import json
        from .wiz import parse_export
        try:
            with open(path, encoding="utf-8") as fh:
                key, names = parse_export(json.load(fh))
        except (OSError, ValueError) as exc:
            self._error(self.wiz_banner, f"Datei nicht lesbar: {exc}")
            return
        if not key and not names:
            self._error(self.wiz_banner, "In der Datei steht weder ein Signierschlüssel "
                                         "(udp_signing_key) noch ein Gerätename.")
            return
        self.wiz_banner.set_revealed(False)
        if key:
            self.wiz_key.set_text(key)
        self._wiz_names.update(names)
        self._show_wiz_names()

    def _on_wiz_save(self, _btn):
        from .wiz import clean_signing_key
        try:
            key = clean_signing_key(self.wiz_key.get_text())
        except ValueError as exc:
            self._error(self.wiz_banner, str(exc))
            return
        existing = self._wiz_acc()
        if existing:
            # Nur Schlüssel/Namen ändern – Verbindungen mit neuem Schlüssel neu aufbauen
            config.update_account(existing["id"], signing_key=key, names=self._wiz_names)
            obj = self.win.accounts.get(existing["id"])
            if obj is not None:
                obj.close()
                obj.signing_key, obj.names = key or None, dict(self._wiz_names)
            self.close()
            self.win.toast("WiZ-Einstellungen gespeichert – suche Geräte …")
            self.win.discover()
            return
        self.wiz_btn.set_sensitive(False)
        self.wiz_btn.set_label("Suche Geräte …")
        acc = dict(config.wiz_account(key), names=self._wiz_names)
        self._verify(acc, lambda obj: obj.discover(), self.wiz_banner, self.wiz_btn)

    # ---------------- Ledvance ----------------
    def _ledvance_page(self):
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Ledvance- bzw. Osram-Smart+-WiFi-Geräte sind technisch Tuya-Geräte, "
                        "stecken aber in der Ledvance-App. Mit Geräte-ID und Local Key steuert die "
                        "App sie direkt im Heimnetz. IP-Adresse, Protokoll und Gerätetyp findet "
                        "sie selbst. Für jedes Gerät einmal eintragen.")
        exp = Adw.ExpanderRow(title="Wo finde ich Geräte-ID und Local Key?")
        help_rows(exp, [
            "1. Die <b>Ledvance</b>-App öffnen.",
            "2. <b>Mehr</b> → <b>Sprachassistenten</b> → <b>Home Assistant</b> → <b>WLAN</b> "
            "und das Gerät wählen (je nach App-Version leicht anders benannt).",
            "3. Dort stehen <b>Geräte-ID</b> und <b>Local Key</b>.",
            "Der Local Key ändert sich, wenn das Gerät in der Ledvance-App neu eingerichtet "
            "wird – dann hier neu eintragen.",
            "Zigbee-Lampen von Osram/Ledvance gehen hier nicht – die lassen sich z. B. an "
            "eine Hue-Bridge koppeln.",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(title="Gerät")
        self.ldv_name = Adw.EntryRow(title="Name (z. B. „Deckenlampe Küche“)")
        self.ldv_id = Adw.EntryRow(title="Geräte-ID")
        self.ldv_key = Adw.PasswordEntryRow(title="Local Key")
        self.ldv_ip = Adw.EntryRow(title="IP-Adresse (optional – sonst wird gesucht)")
        for w in (self.ldv_name, self.ldv_id, self.ldv_key, self.ldv_ip):
            g.add(w)
        page.add(g)

        self.ldv_btn = Gtk.Button(label="Hinzufügen", css_classes=["suggested-action"])
        self.ldv_btn.connect("clicked", self._on_ledvance_save)
        nav_page, self.ldv_banner = self._page("Ledvance", page, self.ldv_btn)
        return nav_page

    def _on_ledvance_save(self, _btn):
        dev_id = self.ldv_id.get_text().strip()
        key = self.ldv_key.get_text().strip()
        ip = self.ldv_ip.get_text().strip()
        name = self.ldv_name.get_text().strip()
        if not dev_id or not key:
            self._error(self.ldv_banner, "Bitte Geräte-ID und Local Key eingeben.")
            return
        if ip:
            try:
                ipaddress.ip_address(ip)
            except ValueError:
                self._error(self.ldv_banner, "Bitte eine gültige IP-Adresse eingeben "
                                             "oder das Feld leer lassen.")
                return
        self.ldv_banner.set_revealed(False)
        self.ldv_btn.set_sensitive(False)
        self.ldv_btn.set_label("Prüfe …" if ip else "Suche im Netz …")

        def work():
            from .ledvance import probe
            try:
                info = probe(dev_id, key, ip, name)
                acc = next((a for a in config.load_accounts() if a.get("mode") == "ledvance"), None)
                new_acc = acc is None
                if new_acc:
                    acc = config.add_account(config.ledvance_account())
                config.update_device(dev_id, **info, account=acc["id"],
                                     custom_name=bool(name), manual=bool(ip))
                obj = make_account(acc) if new_acc else None
                GLib.idle_add(self._ledvance_done, acc, obj, info, None)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._ledvance_done, None, None, None, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _ledvance_done(self, acc, obj, info, err):
        self.ldv_btn.set_sensitive(True)
        self.ldv_btn.set_label("Hinzufügen")
        if err:
            self._error(self.ldv_banner, err)
            return
        self.close()
        kind = "Lampe" if info.get("category") == "dj" else "Steckdose"
        if obj is not None:
            self.win.account_added(acc, obj)
        else:
            self.win.discover()
        self.win.toast(f"{kind} „{info['name']}“ hinzugefügt ({info['ip']}, Protokoll {info['version']}).")

    # ---------------- Xiaomi ----------------
    def _xiaomi_page(self):
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Xiaomi-Ventilatoren werden direkt im Heimnetz gesteuert. Dafür braucht "
                        "die App die IP-Adresse und das Token des Geräts. Das Modell erkennt sie "
                        "selbst. Für jedes Gerät einmal eintragen.")
        exp = Adw.ExpanderRow(title="Wo bekomme ich das Token?")
        help_rows(exp, [
            "Das Token (32 Zeichen) steckt in deinem Xiaomi-Konto, nicht im Gerät.",
            "1. Den <b>Xiaomi-cloud-tokens-extractor</b> von PiotrMachowski (GitHub) "
            "herunterladen und unter Linux starten: <tt>python3 token_extractor.py</tt>",
            "2. Mit dem Mi-Home-Konto anmelden und den Server wählen, auf dem die Geräte "
            "liegen (in Deutschland meist <tt>de</tt>).",
            "3. Die Liste zeigt Name, IP-Adresse, Modell und <b>Token</b> jedes Geräts.",
            "Das Token ändert sich, wenn der Lüfter in Mi Home neu eingerichtet wird.",
            "Beim ersten Hinzufügen holt die App die Gerätebeschreibung von miot-spec.org "
            "(braucht einmal Internet). Danach läuft alles lokal.",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(title="Gerät")
        self.xi_name = Adw.EntryRow(title="Name (z. B. „Ventilator Büro“)")
        self.xi_ip = Adw.EntryRow(title="IP-Adresse")
        self.xi_token = Adw.PasswordEntryRow(title="Token")
        for w in (self.xi_name, self.xi_ip, self.xi_token):
            g.add(w)
        page.add(g)

        self.xi_btn = Gtk.Button(label="Hinzufügen", css_classes=["suggested-action"])
        self.xi_btn.connect("clicked", self._on_xiaomi_save)
        nav_page, self.xi_banner = self._page("Xiaomi", page, self.xi_btn)
        return nav_page

    def _on_xiaomi_save(self, _btn):
        from .xiaomi import clean_token
        ip, name = self.xi_ip.get_text().strip(), self.xi_name.get_text().strip()
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            self._error(self.xi_banner, "Bitte die IP-Adresse des Lüfters eingeben "
                                        "(steht im Router bzw. in der Fritz!Box).")
            return
        try:
            token = clean_token(self.xi_token.get_text())
        except ValueError as exc:
            self._error(self.xi_banner, str(exc))
            return
        self.xi_banner.set_revealed(False)
        self.xi_btn.set_sensitive(False)
        self.xi_btn.set_label("Prüfe …")

        def work():
            from .xiaomi import probe
            try:
                info = probe(ip, token, name)
                acc = next((a for a in config.load_accounts() if a.get("mode") == "xiaomi"), None)
                new_acc = acc is None
                if new_acc:
                    acc = config.add_account(config.xiaomi_account())
                dev_id = f"xiaomi-{info.get('mac') or ip}"
                config.update_device(dev_id, **info, account=acc["id"], custom_name=bool(name))
                obj = make_account(acc) if new_acc else None
                GLib.idle_add(self._xiaomi_done, acc, obj, info, None)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._xiaomi_done, None, None, None, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _xiaomi_done(self, acc, obj, info, err):
        self.xi_btn.set_sensitive(True)
        self.xi_btn.set_label("Hinzufügen")
        if err:
            self._error(self.xi_banner, err)
            return
        self.close()
        if obj is not None:
            self.win.account_added(acc, obj)
        else:
            self.win.discover()
        self.win.toast(f"„{info['name']}“ hinzugefügt ({info['model']}).")

    # ---------------- Govee ----------------
    def _govee_acc(self):
        return next((a for a in config.load_accounts() if a.get("mode") == "govee"), None)

    def _govee_page(self):
        existing = self._govee_acc()
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Govee-Lampen und -Strips werden über Govees offizielle LAN-Schnittstelle "
                        "direkt im Heimnetz gesteuert – ohne Konto und ohne Cloud.")
        exp = Adw.ExpanderRow(title="Vorher in der Govee-App: „LAN Control“ einschalten",
                              subtitle="Einmal pro Gerät – sonst findet die App es nicht")
        help_rows(exp, [
            "1. In der <b>Govee Home</b>-App das Gerät öffnen.",
            "2. Oben rechts auf das <b>Zahnrad</b> (Einstellungen) tippen.",
            "3. <b>LAN Control</b> einschalten. Fehlt der Schalter, unterstützt das Modell die "
            "lokale Steuerung nicht.",
            "Der PC muss im selben Netz sein. Die App braucht UDP-Port 4002 – läuft Home "
            "Assistant mit Govee-Integration auf demselben PC, kann es Konflikte geben.",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(
            title="IP-Adressen (optional)",
            description="Nur nötig, wenn die automatische Suche nichts findet (z. B. Geräte in "
                        "einem anderen Netzsegment). Mehrere durch Komma trennen.")
        self.gv_hosts = Adw.EntryRow(title="z. B. 192.168.178.40, 192.168.178.41")
        if existing:
            self.gv_hosts.set_text(", ".join(existing.get("hosts") or []))
        g.add(self.gv_hosts)
        page.add(g)

        self.gv_btn = Gtk.Button(label="Speichern & suchen" if existing else "Geräte suchen",
                                 css_classes=["suggested-action"])
        self.gv_btn.connect("clicked", self._on_govee_save)
        nav_page, self.gv_banner = self._page("Govee", page, self.gv_btn)
        return nav_page

    def _on_govee_save(self, _btn):
        hosts = [h.strip() for h in self.gv_hosts.get_text().replace(";", ",").split(",") if h.strip()]
        for h in hosts:
            try:
                ipaddress.ip_address(h)
            except ValueError:
                self._error(self.gv_banner, f"„{h}“ ist keine gültige IP-Adresse.")
                return
        existing = self._govee_acc()
        if existing:
            config.update_account(existing["id"], hosts=hosts)
            obj = self.win.accounts.get(existing["id"])
            if obj is not None:
                obj.hosts = hosts
            self.close()
            self.win.toast("Govee gespeichert – suche Geräte …")
            self.win.discover()
            return
        self.gv_btn.set_sensitive(False)
        self.gv_btn.set_label("Suche Geräte …")
        self._verify(config.govee_account(hosts), lambda obj: obj.discover(), self.gv_banner,
                     self.gv_btn)

    # ---------------- Nanoleaf ----------------
    def _nanoleaf_page(self):
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Nanoleaf Light Panels, Canvas, Shapes, Elements und Lines werden über die "
                        "lokale Schnittstelle gesteuert – samt den Effekten aus der Nanoleaf-App. "
                        "Für jedes Gerät einmal koppeln.")
        exp = Adw.ExpanderRow(title="So wird gekoppelt")
        help_rows(exp, [
            "1. IP-Adresse eintragen oder mit <b>Suchen</b> im Netz finden lassen.",
            "2. Am Controller den <b>Einschaltknopf 5–7 Sekunden</b> halten, bis die LEDs blinken.",
            "3. Innerhalb von <b>30 Sekunden</b> auf <b>Koppeln</b> drücken.",
            "Geräte ohne Knopf (z. B. Essentials mit Matter über WLAN, ab Firmware 3.0.10): das "
            "Koppeln in der Nanoleaf-App in den Geräteeinstellungen starten.",
            "Nicht unterstützt: Essentials nur mit Thread, Skylight und die Remote.",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(title="Gerät")
        self.nl_ip = Adw.EntryRow(title="IP-Adresse")
        find_btn = Gtk.Button(label="Suchen", valign=Gtk.Align.CENTER, css_classes=["flat"])
        find_btn.connect("clicked", self._on_nanoleaf_find)
        self.nl_ip.add_suffix(find_btn)
        self.nl_name = Adw.EntryRow(title="Name (optional – sonst der aus der Nanoleaf-App)")
        g.add(self.nl_ip)
        g.add(self.nl_name)
        page.add(g)

        self.nl_btn = Gtk.Button(label="Koppeln", css_classes=["suggested-action"])
        self.nl_btn.connect("clicked", self._on_nanoleaf_pair)
        nav_page, self.nl_banner = self._page("Nanoleaf", page, self.nl_btn)
        return nav_page

    def _on_nanoleaf_find(self, btn):
        btn.set_sensitive(False)
        btn.set_label("Suche …")

        def work():
            from .nanoleaf import find
            try:
                found = find()
            except Exception as exc:  # noqa: BLE001
                found, err = [], str(exc)
            else:
                err = None
            GLib.idle_add(done, found, err)

        def done(found, err):
            btn.set_sensitive(True)
            btn.set_label("Suchen")
            known = {d.get("ip") for d in config.load_devices().values() if d.get("vendor") == "nanoleaf"}
            new = [f for f in found if f["ip"] not in known]
            if err or not found:
                self._error(self.nl_banner, err or "Kein Nanoleaf-Gerät gefunden. Bitte die IP-Adresse "
                                                   "eintragen (steht im Router bzw. in der Fritz!Box).")
                return
            pick = (new or found)[0]
            self.nl_ip.set_text(pick["ip"])
            if not self.nl_name.get_text():
                self.nl_name.set_text(pick["name"])
            more = f" – außerdem: {', '.join(f['name'] for f in (new or found)[1:])}" \
                if len(new or found) > 1 else ""
            self.nl_banner.set_title(GLib.markup_escape_text(
                f"Gefunden: {pick['name']} ({pick['ip']}){more}"))
            self.nl_banner.set_revealed(True)

        threading.Thread(target=work, daemon=True).start()

    def _on_nanoleaf_pair(self, _btn):
        ip, name = self.nl_ip.get_text().strip(), self.nl_name.get_text().strip()
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            self._error(self.nl_banner, "Bitte die IP-Adresse des Nanoleaf-Controllers eingeben "
                                        "oder „Suchen“ antippen.")
            return
        self.nl_banner.set_revealed(False)
        self.nl_btn.set_sensitive(False)
        self.nl_btn.set_label("Kopple …")

        def work():
            from .nanoleaf import pair, probe
            try:
                info = probe(ip, pair(ip), name)
                acc = next((a for a in config.load_accounts() if a.get("mode") == "nanoleaf"), None)
                new_acc = acc is None
                if new_acc:
                    acc = config.add_account(config.nanoleaf_account())
                dev_id = info.pop("id")
                config.update_device(dev_id, **info, account=acc["id"], custom_name=bool(name))
                obj = make_account(acc) if new_acc else None
                GLib.idle_add(self._nanoleaf_done, acc, obj, info, None)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._nanoleaf_done, None, None, None, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _nanoleaf_done(self, acc, obj, info, err):
        self.nl_btn.set_sensitive(True)
        self.nl_btn.set_label("Koppeln")
        if err:
            self._error(self.nl_banner, err)
            return
        self.close()
        if obj is not None:
            self.win.account_added(acc, obj)
        else:
            self.win.discover()
        self.win.toast(f"„{info['name']}“ gekoppelt ({info['model']}).")

    # ---------------- Developer-Projekt ----------------
    def _developer_page(self):
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup(
            description="Offizielle Tuya-Cloud-API über ein kostenloses Developer-Projekt. "
                        "Hinweis: Das IoT-Core-Abo muss alle paar Monate verlängert werden.")
        exp = Adw.ExpanderRow(title="So bekommst du Access ID &amp; Secret",
                              subtitle="Einmalige Einrichtung, ca. 5 Minuten")
        help_rows(exp, [
            "1. Auf <a href='https://iot.tuya.com'>iot.tuya.com</a> kostenlos registrieren.",
            "2. <b>Cloud → Development → Create Cloud Project</b>: Development Method "
            "„Smart Home“, Data Center „Central Europe“.",
            "3. Im Projekt unter <b>Overview</b> Access ID und Access Secret kopieren.",
            "4. <b>Devices → Link App Account → Add App Account</b>: QR-Code mit der App scannen.",
            "5. Unter <b>Service API</b> prüfen, dass „IoT Core“ aktiv ist.",
        ])
        g.add(exp)
        page.add(g)

        g = Adw.PreferencesGroup(title="Zugangsdaten")
        self.id_row = Adw.EntryRow(title="Access ID / Client ID")
        self.secret_row = Adw.PasswordEntryRow(title="Access Secret / Client Secret")
        self.region_codes = [c for c, _ in config.REGIONS]
        self.region_row = Adw.ComboRow(title="Rechenzentrum",
                                       model=Gtk.StringList.new([n for _, n in config.REGIONS]))
        for w in (self.id_row, self.secret_row, self.region_row):
            g.add(w)
        self.dev_label = self._label_row(g)
        page.add(g)

        self.save_btn = Gtk.Button(label="Verbinden", css_classes=["suggested-action"])
        self.save_btn.connect("clicked", self._on_dev_save)
        nav_page, self.dev_banner = self._page("Developer-Projekt", page, self.save_btn)
        return nav_page

    def _on_dev_save(self, _btn):
        aid, secret = self.id_row.get_text().strip(), self.secret_row.get_text().strip()
        if not aid or not secret:
            self._error(self.dev_banner, "Bitte Access ID und Secret eingeben.")
            return
        self.save_btn.set_sensitive(False)
        self.save_btn.set_label("Prüfe …")
        acc = config.developer_account(aid, secret, self.region_codes[self.region_row.get_selected()],
                                       self.dev_label.get_text())
        self._verify(acc, lambda obj: obj.list_devices(), self.dev_banner, self.save_btn)

    # ---------------- Prüfen & Speichern ----------------
    def _verify(self, acc: dict, check, banner, button=None):
        """Speichert das Konto, prüft es im Hintergrund und nimmt es bei Fehlern wieder raus."""
        banner.set_revealed(False)

        def work():
            saved = config.add_account(acc)
            try:
                obj = make_account(saved)
                check(obj)
                GLib.idle_add(self._finish, saved, obj, None, banner, button)
            except Exception as exc:  # noqa: BLE001
                config.remove_account(saved["id"])
                GLib.idle_add(self._finish, None, None, str(exc), banner, button)

        threading.Thread(target=work, daemon=True).start()

    def _finish(self, acc, obj, err, banner, button):
        if button is not None:
            button.set_sensitive(True)
            button.set_label("Verbinden")
        if err:
            self._error(banner, err)
            if self._qr_token and banner is getattr(self, "qr_banner", None):
                self.qr_status.set_label("Anmeldung fehlgeschlagen")
            return
        self.close()
        self.win.account_added(acc, obj)


# --------------------------------------------------------------------------- #
# Hauptfenster
# --------------------------------------------------------------------------- #
class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, default_width=620, default_height=960,
                         title="LED-Steuerung")
        self.accounts: dict = {}   # Konto-ID -> Konto-Objekt
        self.lights: dict[str, Light] = {}
        self.rows: dict[str, LightRow] = {}
        self.fav_rows: dict = {}
        self.camera_windows: dict = {}
        self.checked: set = set()   # IDs der Geräte, die schon einmal abgefragt wurden
        self.pages: dict[str, LightPage] = {}
        self.busy = False

        self.toasts = Adw.ToastOverlay()
        self.nav = Adw.NavigationView()
        self.toasts.set_child(self.nav)
        self.set_content(self.toasts)
        self.nav.add(self._build_main_page())
        self.nav.connect("popped", self._on_popped)

        self._startup()
        GLib.timeout_add_seconds(60, self._poll)

    # ---------------- Aufbau ----------------
    def _build_main_page(self) -> Adw.NavigationPage:
        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic",
                                      tooltip_text="Geräte suchen und aktualisieren")
        self.refresh_btn.connect("clicked", lambda _b: self.discover())
        header.pack_start(self.refresh_btn)
        self.busy_spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        self.busy_spinner.set_visible(False)
        self.busy_spinner.set_tooltip_text("Suche Geräte …")
        header.pack_start(self.busy_spinner)
        menu = Gio.Menu()
        main = Gio.Menu()
        main.append("Konten …", "app.account")
        main.append("Tapo-Kamera hinzufügen …", "app.add-camera")
        menu.append_section(None, main)
        design = Gio.Menu()
        for key, label in theme.THEMES.items():
            design.append(label, f"app.theme::{key}")
        look = Gio.Menu()
        look.append_submenu("Design", design)
        menu.append_section(None, look)
        about = Gio.Menu()
        about.append("Über LED-Steuerung", "app.about")
        menu.append_section(None, about)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu,
                                       primary=True, tooltip_text="Hauptmenü"))
        view.add_top_bar(header)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        empty = Adw.StatusPage(icon_name="display-brightness-symbolic",
                               title="Konto verbinden",
                               description="Verbinde ein Konto (Smart Life/Tuya, Tapo, WiZ, Ledvance, Xiaomi, Govee "
                                           "oder Nanoleaf), "
                                           "um deine Geräte zu finden.")
        btn = Gtk.Button(label="Konto einrichten", halign=Gtk.Align.CENTER,
                         css_classes=["pill", "suggested-action"], action_name="app.account")
        empty.set_child(btn)
        self.stack.add_named(empty, "empty")

        spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        spinner.set_size_request(48, 48)
        spinner.set_halign(Gtk.Align.CENTER)
        loading = Adw.StatusPage(title="Suche Geräte …",
                                 description="Abfrage der Konten und Scan im lokalen Netz. "
                                             "Das dauert etwa 20 Sekunden.")
        loading.set_child(spinner)
        self.stack.add_named(loading, "loading")

        self.error_page = Adw.StatusPage(icon_name="dialog-warning-symbolic",
                                         title="Keine Geräte gefunden")
        box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        retry = Gtk.Button(label="Erneut versuchen", css_classes=["pill", "suggested-action"])
        retry.connect("clicked", lambda _b: self.discover())
        box.append(retry)
        box.append(Gtk.Button(label="Konten prüfen", css_classes=["pill"], action_name="app.account"))
        self.error_page.set_child(box)
        self.stack.add_named(self.error_page, "error")

        # ----- Reiter 1: Favoriten -----
        self.view_stack = Adw.ViewStack()
        self.fav_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        fav_empty = Adw.StatusPage(
            icon_name="starred-symbolic", title="Noch keine Favoriten",
            description="Öffne unter „Alle Geräte“ ein Gerät und tippe oben rechts auf den "
                        "Stern – dann erscheint es hier.")
        show_all = Gtk.Button(label="Alle Geräte anzeigen", halign=Gtk.Align.CENTER,
                              css_classes=["pill", "suggested-action"])
        show_all.connect("clicked", lambda _b: self.view_stack.set_visible_child_name("devices"))
        fav_empty.set_child(show_all)
        self.fav_stack.add_named(fav_empty, "empty")
        fav_body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=22)
        self.chip_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.chip_box.append(caption("Gruppen"))
        self.chip_flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                     min_children_per_line=2, max_children_per_line=4,
                                     column_spacing=12, row_spacing=12, valign=Gtk.Align.START,
                                     activate_on_single_click=True)
        self.chip_flow.connect("child-activated", self._on_tile_activated)
        self.chip_box.append(self.chip_flow)
        fav_body.append(self.chip_box)
        self.devices_caption = caption("Geräte")
        fav_body.append(self.devices_caption)
        self.fav_flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                    min_children_per_line=2, max_children_per_line=4,
                                    column_spacing=12, row_spacing=12, valign=Gtk.Align.START,
                                    activate_on_single_click=True)
        self.fav_flow.connect("child-activated", self._on_tile_activated)
        fav_body.append(self.fav_flow)
        self.fav_stack.add_named(scrolled(fav_body), "list")
        self.group_chips: list = []
        self.view_stack.add_titled_with_icon(self.fav_stack, "favorites", "Favoriten",
                                             "starred-symbolic")

        # ----- Reiter 2: Alle Geräte, nach Typ -----
        sections = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=28)
        self.group_section = Section("Gruppen", "view-grid-symbolic")
        add_btn = Gtk.Button(icon_name="list-add-symbolic", tooltip_text="Neue Gruppe",
                             css_classes=["flat"], valign=Gtk.Align.CENTER)
        add_btn.connect("clicked", lambda _b: self.edit_group(None))
        self.group_section.set_header_suffix(add_btn)
        self.group_section.set_visible(False)
        sections.append(self.group_section)
        self.group_rows: list = []
        self.group_pages: dict = {}
        self.groups = {kind: Section(title, icon) for kind, title, icon in KIND_SECTIONS}
        box = Gtk.Box(css_classes=["linked"], valign=Gtk.Align.CENTER)
        for label, on in (("Alle an", True), ("Alle aus", False)):
            b = Gtk.Button(label=label, css_classes=["flat"])
            b.connect("clicked", lambda _b, on=on: self._all(on))
            box.append(b)
        self.groups["light"].set_header_suffix(box)
        for sec in self.groups.values():
            sec.set_visible(False)
            sections.append(sec)
        self.view_stack.add_titled_with_icon(scrolled(sections), "devices", "Alle Geräte",
                                             "view-list-symbolic")
        self.view_stack.set_visible_child_name("favorites")  # Start immer mit den Favoriten
        self.stack.add_named(self.view_stack, "list")

        # Titel: Reiter-Umschalter, solange die Geräteliste sichtbar ist
        self.title_stack = Gtk.Stack()
        self.title_stack.add_named(Adw.ViewSwitcher(stack=self.view_stack,
                                                    policy=Adw.ViewSwitcherPolicy.WIDE), "tabs")
        self.title_stack.add_named(Adw.WindowTitle(title="LED-Steuerung"), "title")
        header.set_title_widget(self.title_stack)
        self.stack.connect("notify::visible-child-name", lambda *_: self.title_stack.set_visible_child_name(
            "tabs" if self.stack.get_visible_child_name() == "list" else "title"))

        view.set_content(self.stack)
        return Adw.NavigationPage(title="LED-Steuerung", child=view, tag="main")

    # ---------------- Start ----------------
    def _startup(self):
        devices = config.load_devices()
        self._apply_devices(devices)
        self.stack.set_visible_child_name("list" if devices else "empty")
        if devices:
            # lokal klappt auch ohne Cloud; Tapo/WiZ folgen, sobald ihr Konto verbunden ist
            needs_acc = ("tapo", "wiz") if config.load_accounts() else ()
            self.refresh_states([d for d in self.lights.values() if d.vendor not in needs_acc])
        if config.load_accounts():
            self.connect_accounts(discover=not devices)

    def connect_accounts(self, discover: bool = False):
        """Erzeugt (im Hintergrund) Objekte für alle gespeicherten Konten."""
        accounts = config.load_accounts()

        def work():
            objs, errors = {}, []
            for acc in accounts:
                if acc["id"] in self.accounts:
                    objs[acc["id"]] = self.accounts[acc["id"]]
                    continue
                try:
                    objs[acc["id"]] = make_account(acc)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{acc.get('label') or acc['id']}: {exc}")
            GLib.idle_add(self._accounts_ready, objs, errors, discover)

        threading.Thread(target=work, daemon=True).start()

    def _accounts_ready(self, objs: dict, errors: list, discover: bool):
        self.accounts = objs
        self._apply_devices(config.load_devices())
        # Tapo und WiZ brauchen ihr Konto-Objekt schon zum Lesen – die erste Abfrage beim
        # Start lief ohne. Jetzt gleich nachholen statt bis zur nächsten Runde zu warten.
        waiting = [d for d in self.lights.values() if d.vendor in ("tapo", "wiz")]
        if waiting and not discover:
            self.refresh_states(waiting)
        if errors:
            self.show_error("Anmeldung fehlgeschlagen – " + "\n".join(errors))
        if discover:
            self.discover()

    def account_added(self, acc: dict, obj):
        """Vom Konten-Dialog nach erfolgreicher Prüfung aufgerufen (schon gespeichert)."""
        self.accounts[acc["id"]] = obj
        self.toast(f"Konto „{acc['label']}“ hinzugefügt – suche Geräte …")
        self.discover()

    def remove_account(self, acc_id: str):
        config.remove_account(acc_id)
        self.accounts.pop(acc_id, None)
        remaining = {a["id"] for a in config.load_accounts()}
        devices = {k: v for k, v in config.load_devices().items()
                   if v.get("account") in remaining or
                   (not v.get("account") and remaining)}
        config.save_devices(devices)
        self._apply_devices(devices)

    # ---------------- Geräte suchen ----------------
    def discover(self):
        if self.busy:
            return
        accounts = config.load_accounts()
        if not accounts:
            self.get_application().activate_action("account", None)
            return
        self._set_busy(True)

        def work():
            results, errors, any_tuya, rejected = {}, [], False, []
            for acc in accounts:
                name = acc.get("label") or acc["id"]
                try:
                    obj = self.accounts.get(acc["id"])
                    if obj is None:
                        obj = make_account(acc)
                        self.accounts[acc["id"]] = obj
                    if acc.get("mode") in config.LOCAL_VENDORS:
                        try:
                            found = obj.discover()
                        finally:
                            rejected.extend(getattr(obj, "last_rejected", []) or [])
                    else:
                        found = obj.list_devices()
                        any_tuya = True
                        for d in found:
                            if device_kind(d.get("category", "")) != "light" and not d.get("specs"):
                                try:
                                    d["specs"] = obj.specs(d["id"])
                                except Exception as exc:  # noqa: BLE001
                                    log.info("Befehlssatz für %s fehlt: %s", d.get("name"), exc)
                    results[acc["id"]] = (config.vendor_of(acc), found)
                except Exception as exc:  # noqa: BLE001
                    errors.append(f"{name}: {exc}")
            lan = scan_lan() if any_tuya else {}
            GLib.idle_add(self._on_discovered, results, lan, errors, rejected)

        threading.Thread(target=work, daemon=True).start()

    def show_error(self, msg: str):
        log.warning(msg)
        if self.lights:
            self.toast(msg.replace("\n", " – "))
        else:
            self.error_page.set_description(GLib.markup_escape_text(msg))
            self.stack.set_visible_child_name("error")

    def _on_discovered(self, results: dict, lan: dict, errors: list, rejected=None):
        self._set_busy(False)
        saved = config.load_devices()
        account_ids = {a["id"] for a in config.load_accounts()}
        first_tuya = next((a["id"] for a in config.load_accounts()
                           if a.get("mode") not in config.LOCAL_VENDORS), None)
        devices = {}
        # Geräte von Konten, die gerade nicht erreichbar waren, behalten
        for dev_id, info in saved.items():
            acc_id = info.get("account") or (first_tuya if info.get("vendor", "tuya") == "tuya" else None)
            if acc_id in account_ids and acc_id not in results:
                devices[dev_id] = dict(info, account=acc_id)
            elif info.get("camera_only") and info.get("manual"):
                devices[dev_id] = info   # von Hand hinzugefügte Kamera immer behalten
        # Reine Live-Bild-Kameras nach IP – falls dieselbe Kamera jetzt vollwertig erkannt wird
        camera_only_by_ip = {info.get("ip"): dev_id for dev_id, info in saved.items()
                             if info.get("camera_only") and info.get("ip")}
        for acc_id, (vendor, found) in results.items():
            for d in found:
                entry = dict(saved.get(d["id"], {}))
                old_id = camera_only_by_ip.get(d.get("ip")) if (
                    d.get("category") == "tapo_camera" and not d.get("camera_only")) else None
                if old_id and old_id != d["id"]:
                    # Kamerakonto, Favorit und Gruppen von der alten Kennung übernehmen
                    for k in ("camera_user", "camera_password", "camera_quality"):
                        if saved[old_id].get(k) and not entry.get(k):
                            entry[k] = saved[old_id][k]
                    config.move_device_refs(old_id, d["id"])
                    devices.pop(old_id, None)
                    camera_only_by_ip.pop(d.get("ip"), None)
                    log.info("Kamera %s jetzt vollwertig erkannt (%s → %s)", d.get("ip"), old_id, d["id"])
                name = entry.get("name") if entry.get("custom_name") else None
                entry.update(name=name or d.get("name") or d["id"], key=d.get("key", ""),
                             category=d.get("category", ""), account=acc_id, vendor=vendor)
                for opt in ("mapping", "specs", "model", "labels", "mac"):
                    if d.get(opt):
                        entry[opt] = d[opt]
                if not entry.get("manual"):
                    if vendor == "tuya" and d["id"] in lan:
                        entry.update(lan[d["id"]])
                    elif vendor in config.LOCAL_VENDORS and d.get("ip"):
                        entry["ip"] = d["ip"]
                        if vendor == "ledvance" and d.get("version"):
                            entry["version"] = d["version"]
                if d.get("camera_only") and d.get("ip") not in camera_only_by_ip and \
                        any(e.get("ip") == d.get("ip") and e.get("category") == "tapo_camera"
                            and not e.get("camera_only") for e in devices.values()):
                    continue   # dieselbe Kamera ist schon vollwertig in der Liste
                devices[d["id"]] = entry
        if results:
            config.save_devices(devices)
            self._apply_devices(devices)
            found_local = sum(1 for d in devices.values() if d.get("ip"))
            self.toast(f"{len(devices)} Gerät(e) gefunden, {found_local} davon im LAN.")
            self.refresh_states()
        if errors:
            self.show_error("\n".join(errors))
        if rejected:
            self._notify_rejected(rejected)

    # ---------------- Abgelehnte Tapo-Geräte ----------------
    def _notify_rejected(self, rejected: list):
        n = len(rejected)
        toast = Adw.Toast(title=(f"{n} Tapo-Gerät hat die Anmeldung abgelehnt" if n == 1
                                 else f"{n} Tapo-Geräte haben die Anmeldung abgelehnt"),
                          button_label="Was tun?", timeout=12)
        toast.connect("button-clicked", lambda _t: self._explain_rejected(rejected))
        self.toasts.add_toast(toast)

    def _explain_rejected(self, rejected: list):
        names = {"camera": "Kamera – Live-Bild geht trotzdem", "lightstrip": "LED-Strip",
                 "bulb": "Lampe", "plug": "Steckdose", "strip": "Steckdosenleiste",
                 "wallswitch": "Schalter", "hub": "Hub"}
        lines = "\n".join(f"• {r['ip']} ({names.get(r.get('type'), r.get('type') or 'Gerät')})"
                          for r in rejected)
        dlg = Adw.AlertDialog(
            heading="Tapo-Geräte haben die Anmeldung abgelehnt",
            body=f"{lines}\n\nNeuere Tapo-Firmware lässt fremde Apps nur zu, wenn das erlaubt ist:\n"
                 "1. In der Tapo-App unter Ich → Drittanbieter-Dienste (bzw. Tapo Lab) die "
                 "„Drittanbieter-Kompatibilität“ einschalten – oder einmal aus- und wieder "
                 "einschalten.\n"
                 "2. Das Gerät in der Tapo-App öffnen und kurz bedienen (Handy im selben WLAN).\n"
                 "3. Hier mit ↻ neu suchen.\n\n"
                 "Hilft das nicht, stimmen evtl. E-Mail/Passwort des Tapo-Kontos nicht "
                 "(Menü → Konten).")
        dlg.add_response("close", "Schließen")
        dlg.add_response("retry", "Neu suchen")
        dlg.set_response_appearance("retry", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda _d, r: r == "retry" and self.discover())
        dlg.present(self)

    def _apply_devices(self, devices: dict):
        for dev_id in list(self.lights):
            if dev_id not in devices:
                self.lights.pop(dev_id)
        on_error = lambda _d, m: GLib.idle_add(self.toast, m)  # noqa: E731
        for dev_id, info in devices.items():
            self.lights[dev_id] = build_device(dev_id, info, self.accounts,
                                               existing=self.lights.get(dev_id), on_error=on_error)
        # Zeilen nach Gruppe und Name neu aufbauen
        for row in self.rows.values():
            row.group.remove(row)
        self.rows = {}
        for dev in sorted(self.lights.values(), key=lambda d: d.name.lower()):
            row = (LightRow(dev, self.open_light, self.checked) if isinstance(dev, Light)
                   else DeviceRow(dev, self.open_light, self.checked))
            row.group = self.groups[kind_of(dev)]
            row.group.add(row)
            row.switch.connect("notify::active", lambda *_, d=dev: self.update_row(d))
            self.rows[dev.id] = row
        for kind, g in self.groups.items():
            g.set_visible(any(kind_of(d) == kind for d in self.lights.values()))
        self._build_group_rows()
        self._build_favorites()
        self.stack.set_visible_child_name("list" if self.lights else "empty")

    # ---------------- Favoriten ----------------
    def _build_favorites(self):
        self._clear_flow(self.fav_flow)
        self.fav_rows = {}
        for dev_id in config.load_favorites():
            dev = self.lights.get(dev_id)
            if dev is not None:
                tile = FavoriteTile(self, dev)
                self.fav_flow.append(tile)
                self.fav_rows[dev_id] = tile
        self._clear_flow(self.chip_flow)
        self.group_chips = [GroupTile(self, g)
                            for g in sorted(config.load_groups(), key=lambda g: g["name"].lower())]
        for tile in self.group_chips:
            self.chip_flow.append(tile)
        self.chip_box.set_visible(bool(self.group_chips))
        # Überschrift „Geräte“ nur, wenn darüber auch Gruppen stehen
        self.devices_caption.set_visible(bool(self.group_chips))
        # Hinweis-Kachel immer, sobald die Startseite etwas zeigt
        if self.fav_rows or self.group_chips:
            self.fav_flow.append(HintTile())
        self.fav_stack.set_visible_child_name(
            "list" if self.fav_rows or self.group_chips else "empty")

    @staticmethod
    def _clear_flow(flow: Gtk.FlowBox):
        child = flow.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            flow.remove(child)
            child = nxt

    def _on_tile_activated(self, _flow, child):
        if isinstance(child, FavoriteTile):
            self.open_light(child.dev)
        elif isinstance(child, GroupTile):
            self.open_group(child.group)

    def set_favorite(self, dev, on: bool):
        config.set_favorite(dev.id, on)
        self._build_favorites()
        self.toast(f"„{dev.name}“ " + ("zu den Favoriten hinzugefügt." if on
                                        else "aus den Favoriten entfernt."))

    # ---------------- Gruppen ----------------
    def _build_group_rows(self):
        for row in self.group_rows:
            self.group_section.remove(row)
        self.group_rows = []
        groups = sorted(config.load_groups(), key=lambda g: g["name"].lower())
        if not groups:
            row = Adw.ActionRow(title="Noch keine Gruppen",
                                subtitle="Mit + Geräte zu einer Gruppe zusammenfassen, "
                                         "z. B. „Wohnzimmer“ oder „Schreibtisch“",
                                css_classes=["dim-label"])
            self.group_rows.append(row)
            self.group_section.add(row)
        for group in groups:
            row = GroupRow(self, group)
            self.group_rows.append(row)
            self.group_section.add(row)
        self.group_section.set_visible(bool(self.lights))

    def _update_groups(self):
        for chip in self.group_chips:
            chip.update()
        for row in self.group_rows:
            if isinstance(row, GroupRow):
                row.update()
        for page in self.group_pages.values():
            page.sync()

    def set_group_power(self, group: dict, on: bool):
        group_set(group, self.lights, on)
        for dev, _c in group_members(group, self.lights):
            self.device_changed(dev, update_groups=False)
        self._update_groups()
        # nach kurzer Zeit echten Zustand nachladen
        GLib.timeout_add_seconds(2, lambda: self.refresh_states(
            [d for d, _c in group_members(group, self.lights)]) and False)

    def device_changed(self, dev, update_groups=True):
        self.update_row(dev)
        page = self.pages.get(dev.id)
        if page:
            page.sync()
        if update_groups:
            self._update_groups()

    def open_group(self, group: dict):
        page = GroupPage(self, group)
        self.group_pages[group["id"]] = page
        self.nav.push(page)
        members = [d for d, _c in group_members(group, self.lights)]
        if members:
            self.refresh_states(members)

    def edit_group(self, group: dict | None):
        self.nav.push(GroupEditPage(self, group))

    def group_saved(self, group: dict):
        self.nav.pop()
        self._build_group_rows()
        self._build_favorites()
        page = self.group_pages.get(group["id"])
        if page:
            page.set_group(group)
        else:
            self.open_group(group)
        self.toast(f"Gruppe „{group['name']}“ gespeichert.")

    def group_deleted(self, group_id: str):
        config.delete_group(group_id)
        self.group_pages.pop(group_id, None)
        self.nav.pop_to_tag("main")
        self._build_group_rows()
        self._build_favorites()

    def rename_device(self, dev, name: str):
        name = name.strip()
        if not name or name == dev.name:
            return
        config.update_device(dev.id, name=name, custom_name=True)
        self._apply_devices(config.load_devices())
        page = self.pages.get(dev.id)
        if page is not None:
            page.set_title(name)
        self.toast(f"Umbenannt in „{name}“")

    def save_light_connection(self, light):
        devices = config.load_devices()
        entry = devices.setdefault(light.id, {"name": light.name, "key": light.key,
                                              "vendor": light.vendor,
                                              "account": light.account_id})
        entry.update(ip=light.ip, version=light.version, manual=bool(light.ip))
        config.save_devices(devices)

    # ---------------- Zustände ----------------
    def refresh_states(self, lights=None):
        for light in (lights or list(self.lights.values())):
            threading.Thread(target=self._refresh_one, args=(light,), daemon=True).start()

    def _refresh_one(self, light: Light):
        light.refresh()
        self.checked.add(light.id)
        GLib.idle_add(self._light_updated, light)

    def _light_updated(self, light: Light):
        self.device_changed(light)

    def update_row(self, light: Light):
        for row in (self.rows.get(light.id), self.fav_rows.get(light.id)):
            if row:
                row.update()
        self._update_groups()

    def _poll(self):
        if not self.busy and self.lights:
            self.refresh_states()
        return GLib.SOURCE_CONTINUE

    def _all(self, on: bool):
        for light in [d for d in self.lights.values() if isinstance(d, Light)]:
            light.set_power(on)
            self.device_changed(light, update_groups=False)
        self._update_groups()

    # ---------------- Navigation ----------------
    def camera_added(self, dev_id: str):
        self._apply_devices(config.load_devices())
        dev = self.lights.get(dev_id)
        if dev is not None:
            self.refresh_states([dev])
            self.view_stack.set_visible_child_name("devices")
            self.open_light(dev)
            self.toast(f"„{dev.name}“ hinzugefügt.")

    def open_camera(self, dev):
        proc = self.camera_windows.get(dev.id)
        if proc is not None and proc.running:
            self.toast(f"Das Live-Bild von „{dev.name}“ ist schon geöffnet.")
            return
        try:
            self.camera_windows[dev.id] = CameraProcess(self, dev)
        except OSError as exc:
            self.show_error(f"Videofenster konnte nicht starten: {exc}")

    def camera_finished(self, proc: CameraProcess, code: int):
        if self.camera_windows.get(proc.dev.id) is proc:
            self.camera_windows.pop(proc.dev.id)
        if code == 0:
            return
        log.warning("Videofenster beendet mit Code %s", code)
        if code < 0 and not proc.safe:
            # Absturz in Grafik/Video: einmal im sicheren Modus neu starten
            self.toast("Videofenster abgestürzt – starte neu im sicheren Modus …")
            try:
                self.camera_windows[proc.dev.id] = CameraProcess(self, proc.dev, safe=True)
                return
            except OSError as exc:
                log.warning("Neustart im sicheren Modus fehlgeschlagen: %s", exc)
        dlg = Adw.AlertDialog(heading="Live-Bild abgebrochen", body=proc.describe_exit(code) +
                              " Die App läuft normal weiter. Du kannst den Stream im externen "
                              "Player öffnen oder mir die Meldungen unten schicken.")
        text = "\n".join(proc.lines[-25:]) or "(keine Meldungen)"
        lbl = Gtk.Label(label=text, selectable=True, wrap=True, xalign=0, yalign=0,
                        css_classes=["monospace", "caption"])
        sc = Gtk.ScrolledWindow(child=lbl, min_content_height=160, max_content_height=240,
                                propagate_natural_height=True)
        dlg.set_extra_child(sc)
        dlg.add_response("close", "Schließen")
        dlg.add_response("external", "Im externen Player öffnen")
        dlg.set_response_appearance("external", Adw.ResponseAppearance.SUGGESTED)
        dlg.connect("response", lambda _d, r: r == "external" and self._external_player(proc.dev))
        dlg.present(self)

    def _external_player(self, dev):
        def work():
            try:
                _name, source = load_camera(dev.id)
                player = open_in_player(source.stream_url(dev.id, "rtsp"))
                GLib.idle_add(self.toast, f"Live-Bild geöffnet in {player}")
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self.toast, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def open_light(self, light: Light):
        try:
            page = LightPage(self, light) if isinstance(light, Light) else DevicePage(self, light)
        except Exception as exc:  # noqa: BLE001 – lieber Hinweis als stilles Nichts
            log.exception("Geräteseite für %s lässt sich nicht öffnen", light.name)
            self.toast(f"Seite von „{light.name}“ lässt sich nicht öffnen: {exc}")
            return
        self.pages[light.id] = page
        self.nav.push(page)
        self.refresh_states([light])

    def _on_popped(self, _nav, page):
        if isinstance(page, LightPage):
            self.pages.pop(page.light.id, None)
        elif isinstance(page, DevicePage):
            self.pages.pop(page.dev.id, None)
        elif isinstance(page, GroupPage):
            self.group_pages.pop(page.group["id"], None)

    # ---------------- Hilfen ----------------
    def _set_busy(self, busy: bool):
        self.busy = busy
        self.refresh_btn.set_sensitive(not busy)
        self.busy_spinner.set_visible(busy)
        if busy and not self.lights:
            self.stack.set_visible_child_name("loading")
        elif not busy:
            self.stack.set_visible_child_name("list" if self.lights else "empty")

    def toast(self, msg: str):
        t = Adw.Toast(title=GLib.markup_escape_text(msg.replace("\n", " – ")))
        t.set_timeout(6)
        self.toasts.add_toast(t)


# --------------------------------------------------------------------------- #
# Anwendung
# --------------------------------------------------------------------------- #
class TuyaLedApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.DEFAULT_FLAGS)

    def do_startup(self):
        Adw.Application.do_startup(self)
        try:
            config.migrate_secrets()    # Kennwörter & Keys in den Schlüsselbund (falls vorhanden)
        except Exception:  # noqa: BLE001
            logging.getLogger("tuya-led").exception("Zugangsdaten nicht verschoben")
        # Design „Licht als Material“ – Gruvbox (Standard), Dunkel oder Hell
        name = theme.set_theme(config.load_settings().get("theme", theme.DEFAULT))
        self._apply_scheme()
        self._css = add_css(theme.css())
        action = Gio.SimpleAction.new_stateful("theme", GLib.VariantType.new("s"),
                                               GLib.Variant("s", name))
        action.connect("change-state", self._on_theme)
        self.add_action(action)

        for name, cb, accel in (("account", self._on_account, None),
                                ("add-camera", lambda *_: AddCameraDialog(self._win()).present(self._win()), None),
                                ("about", self._on_about, None),
                                ("refresh", lambda *_: self._win().discover(), "<primary>r"),
                                ("quit", lambda *_: self.quit(), "<primary>q")):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", cb)
            self.add_action(action)
            if accel:
                self.set_accels_for_action(f"app.{name}", [accel])

    @staticmethod
    def _apply_scheme():
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if theme.is_dark() else Adw.ColorScheme.FORCE_LIGHT)

    def _on_theme(self, action, value):
        name = theme.set_theme(value.get_string())
        action.set_state(GLib.Variant("s", name))
        config.save_setting("theme", name)
        self._apply_scheme()
        update_css(self._css, theme.css())

        def redraw(widget):         # gezeichnete Kacheln, Scheibe, Steckdosen neu malen
            if isinstance(widget, Gtk.DrawingArea):
                widget.queue_draw()
            elif isinstance(widget, Adw.NavigationPage) and callable(getattr(widget, "sync", None)):
                try:
                    widget.sync()   # seitenbezogene Farben (z. B. Helligkeitsregler) neu setzen
                except Exception:  # noqa: BLE001
                    pass
            child = widget.get_first_child()
            while child is not None:
                redraw(child)
                child = child.get_next_sibling()
        for win in self.get_windows():
            redraw(win)

    def do_activate(self):
        self._win().present()

    def do_shutdown(self):
        win = self.props.active_window
        for acc in (getattr(win, "accounts", {}) or {}).values():
            if hasattr(acc, "close"):
                acc.close(timeout=3)   # Tapo-Verbindungen sauber schließen
        Adw.Application.do_shutdown(self)

    def _win(self) -> MainWindow:
        return self.props.active_window or MainWindow(self)

    def _on_account(self, *_a):
        AccountDialog(self._win()).present(self._win())

    def _on_about(self, *_a):
        about = Adw.AboutDialog(
            application_name="LED-Steuerung", application_icon="display-brightness-symbolic", version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", "https://github.com/YoMama78/claude/tree/main/tuya-led")
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self._win())


ABOUT_DETAILS = (
    "Die LED-Steuerung bringt Lampen, LED-Strips, Steckdosen, Ventilatoren und Kameras verschiedener "
    "Hersteller in eine gemeinsame Oberfläche unter GNOME: Tuya/Smart Life, TP-Link Tapo und Kasa, "
    "Philips WiZ, Ledvance/Osram Smart+, Xiaomi-Ventilatoren, Govee und Nanoleaf.\n\n"
    "Gesteuert wird zuerst direkt im Heimnetz – schnell und ohne Umweg über fremde Server. Antwortet "
    "ein Tuya-Gerät dort nicht, übernimmt automatisch die Cloud.\n\n"
    "Gruppen schalten mehrere Geräte auch über Hersteller hinweg, etwa „Wohnzimmer“ oder "
    "„Fernsehabend“. Dazu kommen Effekte und Szenen, Farb-Presets, Stimmungen, Verbrauchswerte, ein "
    "Live-Fenster für Kameras und mehrere Konten. Das OpenDeck-Plugin „Tuya Schalter“ schaltet Geräte "
    "und Gruppen zusätzlich per Stream Deck.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    return TuyaLedApp().run(sys.argv)
