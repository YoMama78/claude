"""Kleine gezeichnete Bausteine für die Tabelle: Farbpunkt und Signalbalken."""

import math

from gi.repository import Gtk

from . import theme
from .styles import hex_rgb


class ColorDot(Gtk.DrawingArea):
    def __init__(self, size=12):
        super().__init__(content_width=size, content_height=size, valign=Gtk.Align.CENTER)
        self.color = 0
        self.dim = False
        self.set_draw_func(self._draw)

    def set(self, color, dim=False):
        self.color, self.dim = color, dim
        self.queue_draw()

    def _draw(self, _a, cr, w, h):
        cr.set_source_rgba(*hex_rgb(theme.series(self.color), 0.4 if self.dim else 1.0))
        cr.arc(w / 2, h / 2, min(w, h) / 2 - 0.5, 0, 2 * math.pi)
        cr.fill()


class SignalBar(Gtk.DrawingArea):
    """Balken von −100 bis −30 dBm, Farbe nach Qualität."""

    def __init__(self, width=62, height=10):
        super().__init__(content_width=width, content_height=height, valign=Gtk.Align.CENTER)
        self.value = -100
        self.dim = False
        self.set_draw_func(self._draw)

    def set(self, value, dim=False):
        self.value, self.dim = value, dim
        self.queue_draw()

    def _draw(self, _a, cr, w, h):
        p = theme.palette()
        r = h / 2
        cr.set_source_rgba(*hex_rgb(p["text_muted"], 0.2))
        _pill(cr, 0, 0, w, h, r)
        cr.fill()
        f = max(0.04, min(1.0, (self.value + 100) / 70))
        col = p["green"] if self.value >= -67 else (p["warn"] if self.value >= -80 else p["red"])
        cr.set_source_rgba(*hex_rgb(col, 0.45 if self.dim else 1.0))
        _pill(cr, 0, 0, max(h, w * f), h, r)
        cr.fill()


def _pill(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, math.pi / 2)
    cr.arc(x + r, y + r, r, math.pi / 2, 3 * math.pi / 2)
    cr.close_path()
