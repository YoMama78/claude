"""Gezeichnete Bausteine des Designs „Licht als Material“ (Cairo)."""

from __future__ import annotations

import colorsys
import math

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

from . import theme  # noqa: E402

try:
    import cairo
except ImportError:  # pragma: no cover – python3-cairo gehört zu python3-gobject
    cairo = None

WARM, MID, COLD = (1.0, 0.667, 0.353), (1.0, 0.941, 0.878), (0.784, 0.871, 1.0)


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def white_rgb(temp_pct: float) -> tuple[float, float, float]:
    """Farbtemperatur 0 (warm) … 100 (kalt) als Anzeigefarbe."""
    t = max(0.0, min(1.0, temp_pct / 100))
    a, b, k = (WARM, MID, t * 2) if t < 0.5 else (MID, COLD, (t - 0.5) * 2)
    return tuple(x + (y - x) * k for x, y in zip(a, b))


def hue_rgb(hue: float, sat: float) -> tuple[float, float, float]:
    """Farbton/Sättigung als leuchtende Anzeigefarbe (volle Helligkeit)."""
    return colorsys.hsv_to_rgb((hue % 360) / 360, max(0, min(100, sat)) / 100 * 0.92, 1)


def light_rgb(state) -> tuple[float, float, float]:
    """Die Farbe, in der eine Lampe gerade leuchtet."""
    if state.mode == "colour" and state.has_colour:
        return hue_rgb(state.hue, state.sat)
    return white_rgb(state.temp if state.has_temp else 30)


def light_level(state) -> int:
    return int(state.val if state.mode == "colour" and state.has_colour else state.brightness)


def rounded_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def _radial(cx, cy, radius, stops):
    """stops: [(offset, (r, g, b), alpha), …]"""
    if cairo is None:
        return None
    grad = cairo.RadialGradient(cx, cy, 0, cx, cy, radius)
    for off, (r, g, b), a in stops:
        grad.add_color_stop_rgba(off, r, g, b, a)
    return grad


# --------------------------------------------------------------------------- #
# Hintergrund einer Favoriten-Kachel: Fläche, Leuchten, Rand, Symbolkreis
# --------------------------------------------------------------------------- #
class TileBackground(Gtk.DrawingArea):
    RADIUS = 20
    ICON_X = ICON_Y = 14
    ICON_D = 40

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True)
        self.look = "off"         # "light" (leuchtet in glow), "on" (grün) oder "off"
        self.glow = None          # (r, g, b) oder None
        self.glow_alpha = 0.0
        self.set_draw_func(self._draw)

    def _colours(self):
        """(Grundfarbe, Rand rgba, Symbolhintergrund rgba) passend zum aktiven Theme."""
        dark = theme.is_dark()
        if self.look == "light" and self.glow is not None:
            a, g = self.glow_alpha, theme.display_rgb(self.glow)
            return theme.rgb("tile_lit"), (*g, a * (0.7 if dark else 0.9)), \
                (*g, 0.24 if dark else 0.32)
        if self.look == "on":
            g = theme.rgb("green")
            return theme.rgb("tile_lit"), (*g, 0.28 if dark else 0.45), (*g, 0.16 if dark else 0.14)
        ink = theme.rgb("ink")
        return theme.rgb("tile"), (*ink, 0.07 if dark else 0.12), (*ink, 0.06)

    def _draw(self, _area, cr, w, h):
        base, border, icon_bg = self._colours()
        rounded_rect(cr, 0.5, 0.5, w - 1, h - 1, self.RADIUS)
        cr.set_source_rgb(*base)
        cr.fill_preserve()
        if self.look == "light" and self.glow is not None and self.glow_alpha > 0:
            g = theme.display_rgb(self.glow)
            grad = _radial(w * 0.88, h * 1.05, math.hypot(w, h) * 0.95,
                           [(0, g, self.glow_alpha), (0.68, g, 0)])
            if grad is not None:
                cr.save()
                cr.clip_preserve()
                cr.set_source(grad)
                cr.fill_preserve()
                cr.restore()
        cr.set_source_rgba(*border)
        cr.set_line_width(1)
        cr.stroke()
        r = self.ICON_D / 2
        cr.arc(self.ICON_X + r, self.ICON_Y + r, r, 0, 2 * math.pi)
        cr.set_source_rgba(*icon_bg)
        cr.fill()


# --------------------------------------------------------------------------- #
# Leuchtende Scheibe mit Helligkeitsring (Lampenseite)
# --------------------------------------------------------------------------- #
class BrightnessDisc(Gtk.DrawingArea):
    def __init__(self, size: int = 264):
        super().__init__(content_width=size, content_height=size,
                         halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.colour = WARM
        self.level = 0       # 0–100
        self.lit = False
        self.set_draw_func(self._draw)

    def _draw(self, _area, cr, w, h):
        cx, cy = w / 2, h / 2
        rad = min(w, h) / 2
        colour = theme.display_rgb(self.colour)
        if self.lit:
            a = 0.12 + 0.55 * self.level / 100
            grad = _radial(cx, cy, rad, [(0, colour, a), (0.45, colour, a * 0.35),
                                         (0.7, colour, 0)])
        else:
            ink = theme.rgb("ink")
            grad = _radial(cx, cy, rad, [(0, ink, 0.04), (0.7, ink, 0)])
        if grad is not None:
            cr.arc(cx, cy, rad, 0, 2 * math.pi)
            cr.set_source(grad)
            cr.fill()
        ring = rad - 20
        cr.set_line_width(10)
        cr.arc(cx, cy, ring, 0, 2 * math.pi)
        cr.set_source_rgb(*theme.rgb("surface_2"))
        cr.stroke()
        if self.lit and self.level > 0:
            if cairo is not None:
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
            start = -math.pi / 2
            cr.arc(cx, cy, ring, start, start + 2 * math.pi * min(100, self.level) / 100)
            cr.set_source_rgb(*colour)
            cr.stroke()


# --------------------------------------------------------------------------- #
# Schuko-Steckdose
# --------------------------------------------------------------------------- #
class SocketFace(Gtk.DrawingArea):
    def __init__(self, size: int = 96):
        super().__init__(content_width=size, content_height=size, halign=Gtk.Align.CENTER)
        self.on = False
        self.set_draw_func(self._draw)

    def _draw(self, _area, cr, w, h):
        cx, cy = w / 2, h / 2
        green, green_bg = theme.rgb("green"), theme.rgb("green_bg")
        if self.on:
            grad = _radial(cx, cy, w / 2, [(0.75, green, 0.25), (1, green, 0)])
            if grad is not None:
                cr.arc(cx, cy, w / 2, 0, 2 * math.pi)
                cr.set_source(grad)
                cr.fill()
        face = w / 2 - 5
        cr.arc(cx, cy, face, 0, 2 * math.pi)
        cr.set_source_rgb(*theme.rgb("surface_2"))
        cr.fill_preserve()
        if self.on:
            cr.set_source_rgb(*green_bg)
            cr.set_line_width(3)
        else:
            cr.set_source_rgb(*theme.rgb("track"))
            cr.set_line_width(1)
        cr.stroke()
        recess = face * 0.8
        cr.arc(cx, cy, recess, 0, 2 * math.pi)
        cr.set_source_rgb(*theme.rgb("recess"))
        cr.fill()
        cr.set_source_rgb(*theme.rgb("track"))              # Schutzkontakte
        cr.rectangle(cx - 4, cy - recess + 4, 8, 6)
        cr.rectangle(cx - 4, cy + recess - 10, 8, 6)
        cr.fill()
        cr.set_source_rgb(*theme.rgb("hole"))               # Buchsen
        for dx in (-9.5, 9.5):
            cr.arc(cx + dx, cy, 5.5, 0, 2 * math.pi)
            cr.fill()
        lx, ly = cx + face * 0.68, cy - face * 0.78          # Betriebs-LED
        if self.on:
            grad = _radial(lx, ly, 9, [(0, green, 0.7), (1, green, 0)])
            if grad is not None:
                cr.arc(lx, ly, 9, 0, 2 * math.pi)
                cr.set_source(grad)
                cr.fill()
        cr.arc(lx, ly, 3.5, 0, 2 * math.pi)
        cr.set_source_rgb(*(green if self.on else theme.rgb("track")))
        cr.fill()


# --------------------------------------------------------------------------- #
# Farbtupfer (Farbvorlagen, Stimmungen, gemerkte Farben, Listenpunkt)
# --------------------------------------------------------------------------- #
class GlowDot(Gtk.DrawingArea):
    def __init__(self, size: int, colour=(1, 1, 1), glow: bool = False):
        pad = 6 if glow else 0
        super().__init__(content_width=size + 2 * pad, content_height=size + 2 * pad,
                         halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.size, self.pad = size, pad
        self.colour = colour
        self.glow = glow
        self.selected = False
        self.hollow = False   # ausgeschaltet: nur Ring
        self.set_draw_func(self._draw)

    def _draw(self, _area, cr, w, h):
        cx, cy, r = w / 2, h / 2, self.size / 2
        if self.hollow:
            cr.arc(cx, cy, r - 1.5, 0, 2 * math.pi)
            cr.set_source_rgb(*theme.rgb("track_dim"))
            cr.set_line_width(2)
            cr.stroke()
            return
        if self.glow:
            grad = _radial(cx, cy, r + self.pad, [(0.5, self.colour, 0.55), (1, self.colour, 0)])
            if grad is not None:
                cr.arc(cx, cy, r + self.pad, 0, 2 * math.pi)
                cr.set_source(grad)
                cr.fill()
        inner = r - 5 if self.selected else r
        cr.arc(cx, cy, inner, 0, 2 * math.pi)
        cr.set_source_rgb(*self.colour)
        cr.fill()
        if self.selected:
            cr.arc(cx, cy, r - 1.2, 0, 2 * math.pi)
            cr.set_source_rgb(*theme.rgb("text_strong"))
            cr.set_line_width(2.2)
            cr.stroke()
