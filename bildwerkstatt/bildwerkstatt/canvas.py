"""Bildfläche mit Auswahlrahmen zum Zuschneiden."""

import math

import cairo
from gi.repository import Gdk, GObject, Gtk
from PIL import Image

from . import image, theme

PREVIEW = 2048   # längste Seite der Vorschau in Pixeln
HANDLE = 12      # Fangbereich der Griffe
MARGIN = 18


class Canvas(Gtk.DrawingArea):
    __gsignals__ = {"selection-changed": (GObject.SignalFlags.RUN_FIRST, None, ())}

    def __init__(self):
        super().__init__(hexpand=True, vexpand=True, focusable=True)
        self.add_css_class("canvas")
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Bildvorschau, Ausschnitt mit der Maus aufziehen"])
        self.set_cursor(Gdk.Cursor.new_from_name("crosshair"))
        self.size = None        # Größe des echten Bildes
        self.selection = None   # (x, y, b, h) in Bildpixeln
        self.ratio = None       # festes Seitenverhältnis (Breite / Höhe) oder None
        self.surface = None
        self.set_draw_func(self._draw)
        gesture = Gtk.GestureDrag()
        gesture.connect("drag-begin", self._drag_begin)
        gesture.connect("drag-update", self._drag_update)
        self.add_controller(gesture)

    def set_image(self, im):
        self.size = im.size
        self.selection = None
        preview = im.copy()
        preview.thumbnail((PREVIEW, PREVIEW), Image.Resampling.BILINEAR)
        data = bytearray(preview.convert("RGBA").convert("RGBa").tobytes("raw", "BGRa"))
        self.surface = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_ARGB32, *preview.size)
        self.queue_draw()
        self.emit("selection-changed")

    def set_selection(self, sel):
        if sel != self.selection:
            self.selection = sel
            self.queue_draw()
            self.emit("selection-changed")

    def _geometry(self):
        """Maßstab und linke obere Ecke des Bildes in der Fläche; kleine Bilder werden nicht aufgeblasen."""
        w, h = self.get_width(), self.get_height()
        scale = min((w - 2 * MARGIN) / self.size[0], (h - 2 * MARGIN) / self.size[1], 1)
        scale = max(scale, 1e-4)
        return scale, (w - self.size[0] * scale) / 2, (h - self.size[1] * scale) / 2

    def _drag_begin(self, gesture, px, py):
        if self.size is None:
            gesture.set_state(Gtk.EventSequenceState.DENIED)
            return
        self.grab_focus()
        scale, ox, oy = self._geometry()
        x, y = (px - ox) / scale, (py - oy) / scale
        reach = HANDLE / scale
        self._edges = None
        if self.selection:
            sx, sy, sw, sh = self.selection
            if sx - reach <= x <= sx + sw + reach and sy - reach <= y <= sy + sh + reach:
                near = {"l": abs(x - sx), "r": abs(x - sx - sw), "o": abs(y - sy), "u": abs(y - sy - sh)}
                pick = [min(pair, key=near.get) for pair in ("lr", "ou")]
                self._edges = "".join(e for e in pick if near[e] <= reach)
                self._start = self.selection
        if self._edges is None:   # außerhalb: neuen Rahmen aufziehen
            self._edges = "ru"
            self._start = (min(max(round(x), 0), self.size[0]), min(max(round(y), 0), self.size[1]), 0, 0)

    def _drag_update(self, _gesture, dx, dy):
        scale = self._geometry()[0]
        self.set_selection(image.drag(self._start, self._edges, round(dx / scale), round(dy / scale), self.size,
                                      self.ratio))

    def _draw(self, _area, cr, _w, _h):
        if self.surface is None:
            return
        scale, ox, oy = self._geometry()
        w, h = self.size[0] * scale, self.size[1] * scale
        # Schachbrett: zeigt durchsichtige Stellen
        cr.rectangle(ox, oy, w, h)
        cr.clip()
        cr.set_source_rgb(0.80, 0.80, 0.80)
        cr.paint()
        cr.set_source_rgb(0.62, 0.62, 0.62)
        step = 10
        for row in range(int(h / step) + 1):
            for col in range(row % 2, int(w / step) + 1, 2):
                cr.rectangle(ox + col * step, oy + row * step, step, step)
        cr.fill()
        cr.save()
        cr.translate(ox, oy)
        cr.scale(w / self.surface.get_width(), h / self.surface.get_height())
        cr.set_source_surface(self.surface, 0, 0)
        cr.paint()
        cr.restore()
        if not self.selection:
            return
        x, y, sw, sh = (v * scale for v in self.selection)
        x, y = x + ox, y + oy
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        cr.rectangle(ox, oy, w, h)
        cr.rectangle(x, y, sw, sh)
        cr.set_source_rgba(0, 0, 0, 0.55)
        cr.fill()
        cr.reset_clip()
        accent = Gdk.RGBA()
        accent.parse(theme.PALETTES[theme.current]["green"])
        cr.set_source_rgb(accent.red, accent.green, accent.blue)
        cr.set_line_width(2)
        cr.rectangle(x, y, sw, sh)
        cr.stroke()
        for hx in (x, x + sw / 2, x + sw):
            for hy in (y, y + sh / 2, y + sh):
                if (hx, hy) != (x + sw / 2, y + sh / 2):
                    cr.arc(hx, hy, 5, 0, 2 * math.pi)
                    cr.fill()
