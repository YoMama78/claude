"""Diagramme mit Cairo: Kanalbelegung je Band, Signalverlauf und die Anzeige zum Verfolgen."""

import math
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gtk, Pango, PangoCairo  # noqa: E402

from . import theme, wifi  # noqa: E402
from .styles import hex_rgb  # noqa: E402

DBM_MIN, DBM_MAX = -100, -20


def _set(cr, color, alpha=1.0):
    cr.set_source_rgba(*hex_rgb(color, alpha))


def _layout(cr, text, size=9, bold=False):
    lay = PangoCairo.create_layout(cr)
    fd = Pango.FontDescription.from_string(f"Sans {'Bold ' if bold else ''}{size}")
    lay.set_font_description(fd)
    lay.set_text(text, -1)
    w, h = lay.get_pixel_size()
    return lay, w, h


def text(cr, x, y, s, color, size=9, align="left", bold=False, valign="top", alpha=1.0):
    lay, w, h = _layout(cr, s, size, bold)
    if align == "center":
        x -= w / 2
    elif align == "right":
        x -= w
    if valign == "middle":
        y -= h / 2
    elif valign == "bottom":
        y -= h
    _set(cr, color, alpha)
    cr.move_to(x, y)
    PangoCairo.show_layout(cr, lay)
    return x, y, w, h


def _round_rect(cr, x, y, w, h, r):
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


class _Chart(Gtk.DrawingArea):
    margin = (16, 14, 26, 46)   # oben, rechts, unten, links

    def __init__(self, source, height):
        super().__init__(hexpand=True, content_height=height)
        self.source = source            # liefert (records, ausgewählte BSSID)
        self.set_draw_func(self._draw)

    def plot_area(self, w, h):
        t, r, b, left = self.margin
        return left, t, w - left - r, h - t - b

    def y_of(self, dbm, y0, ph):
        dbm = max(DBM_MIN, min(DBM_MAX, dbm))
        return y0 + ph * (DBM_MAX - dbm) / (DBM_MAX - DBM_MIN)

    def draw_y_grid(self, cr, x0, y0, pw, ph, p):
        for d in range(DBM_MIN, DBM_MAX + 1, 10):
            y = round(self.y_of(d, y0, ph)) + 0.5
            _set(cr, p["text_muted"], 0.18 if d not in (DBM_MIN,) else 0.35)
            cr.set_line_width(1)
            cr.move_to(x0, y)
            cr.line_to(x0 + pw, y)
            cr.stroke()
            if d < DBM_MAX:
                text(cr, x0 - 6, y, str(d).replace("-", "−"), p["text_muted"], 8, align="right", valign="middle")
        text(cr, x0 - 6, y0 - 14, "dBm", p["text_muted"], 8, align="right")


# ------------------------------------------------------------------ Kanalbelegung

class SpectrumChart(_Chart):
    def __init__(self, band, source, on_select=None, height=230):
        super().__init__(source, height)
        self.band = band
        self.on_select = on_select
        self._shapes = []
        click = Gtk.GestureClick()
        click.connect("pressed", self._on_click)
        self.add_controller(click)
        self.set_cursor_from_name("pointer")

    def x_of(self, f, x0, pw):
        lo, hi = wifi.BAND_RANGES[self.band]
        return x0 + pw * (f - lo) / (hi - lo)

    def _channels(self):
        if self.band == "2.4":
            return list(range(1, 15))
        if self.band == "5":
            return list(range(36, 66, 4)) + list(range(100, 145, 4)) + list(range(149, 178, 4))
        return list(range(1, 234, 4))

    def _draw(self, _area, cr, w, h):
        p = theme.palette()
        records, selected = self.source()
        x0, y0, pw, ph = self.plot_area(w, h)
        lo, hi = wifi.BAND_RANGES[self.band]
        # DFS-Bereich im 5-GHz-Band
        if self.band == "5":
            a, b = self.x_of(wifi.DFS_5GHZ[0], x0, pw), self.x_of(wifi.DFS_5GHZ[1], x0, pw)
            _set(cr, p["warn"], 0.07)
            cr.rectangle(a, y0, b - a, ph)
            cr.fill()
            text(cr, (a + b) / 2, y0 + 2, "DFS (Radar-Erkennung)", p["warn"], 8, align="center", alpha=0.85)
        self.draw_y_grid(cr, x0, y0, pw, ph, p)
        # Kanalbeschriftung
        chans = self._channels()
        px_per_ch = pw * 20 / (hi - lo)
        step = 1 if px_per_ch >= 24 else (2 if px_per_ch >= 12 else 4)
        for i, ch in enumerate(chans):
            f = wifi.channel_to_freq(ch, self.band)
            x = self.x_of(f, x0, pw)
            _set(cr, p["text_muted"], 0.35)
            cr.move_to(round(x) + 0.5, y0 + ph)
            cr.line_to(round(x) + 0.5, y0 + ph + 4)
            cr.stroke()
            if i % step == 0:
                text(cr, x, y0 + ph + 6, str(ch), p["text_muted"], 8, align="center")
        nets = [r for r in records if r.net.band == self.band]
        self._shapes = []
        if not nets:
            text(cr, x0 + pw / 2, y0 + ph / 2, f"Keine Netze im {wifi.BANDS[self.band]}-Band",
                 p["text_muted"], 11, align="center", valign="middle")
            return
        nets.sort(key=lambda r: (r.net.bssid == selected, r.net.signal))
        has_sel = any(r.net.bssid == selected for r in nets)
        labels = []
        pending = []
        for r in nets:
            n = r.net
            a, b = n.span()
            xa, xb = self.x_of(a, x0, pw), self.x_of(b, x0, pw)
            top = self.y_of(n.signal, y0, ph)
            base = y0 + ph
            ramp = min((xb - xa) * 0.18, 14)
            color = theme.series(r.color)
            is_sel = n.bssid == selected
            dim = has_sel and not is_sel
            cr.new_path()
            cr.move_to(xa, base)
            cr.curve_to(xa + ramp * 0.6, base, xa + ramp * 0.4, top, xa + ramp, top)
            cr.line_to(xb - ramp, top)
            cr.curve_to(xb - ramp * 0.4, top, xb - ramp * 0.6, base, xb, base)
            cr.close_path()
            _set(cr, color, 0.08 if dim else (0.32 if is_sel else 0.18))
            cr.fill_preserve()
            _set(cr, color, 0.35 if dim else 1.0)
            cr.set_line_width(3 if is_sel else 1.6)
            cr.stroke()
            self._shapes.append((xa, xb, top, n.bssid))
            pending.append((n, (xa + xb) / 2, top, color, is_sel, dim))
        # Beschriftungen über den Kurven, stärkste und ausgewählte zuerst, ohne Überlappung
        for n, cx, top, color, is_sel, dim in sorted(pending, key=lambda e: (not e[4], e[2])):
            _lay, tw, th = _layout(cr, n.name, 8, is_sel)
            rect = (cx - tw / 2, top - th - 2, tw, th)
            if is_sel or not any(_overlap(rect, o) for o in labels):
                labels.append(rect)
                text(cr, cx, top - 2, n.name, color if not dim else p["text_muted"], 8, align="center",
                     valign="bottom", bold=is_sel, alpha=0.6 if dim else 1.0)

    def _on_click(self, _g, _n, x, y):
        if not self.on_select:
            return
        for xa, xb, top, bssid in reversed(self._shapes):
            if xa <= x <= xb and y >= top - 4:
                self.on_select(bssid)
                return


def _overlap(a, b):
    return not (a[0] + a[2] < b[0] or b[0] + b[2] < a[0] or a[1] + a[3] < b[1] or b[1] + b[3] < a[1])


# ------------------------------------------------------------------ Signalverlauf

class HistoryChart(_Chart):
    def __init__(self, source, minutes_fn, height=320, only=None, labels=True):
        super().__init__(source, height)
        self.minutes_fn = minutes_fn
        self.only = only               # nur diese BSSID (für Details und Verfolgen)
        self.labels = labels
        self.margin = (16, 178 if labels else 14, 24, 46)
        self.gap = 30                  # Sekunden ohne Messung → Linie unterbrechen

    def _draw(self, _area, cr, w, h):
        p = theme.palette()
        records, selected = self.source()
        x0, y0, pw, ph = self.plot_area(w, h)
        span = self.minutes_fn() * 60
        now = time.time()
        t0 = now - span
        x_of = lambda t: x0 + pw * (t - t0) / span  # noqa: E731
        self.draw_y_grid(cr, x0, y0, pw, ph, p)
        # Zeitachse
        step = 30 if span <= 180 else (60 if span <= 600 else (300 if span <= 1800 else 600))
        k = 0
        while k <= span:
            x = x_of(now - k)
            _set(cr, p["text_muted"], 0.12)
            cr.move_to(round(x) + 0.5, y0)
            cr.line_to(round(x) + 0.5, y0 + ph)
            cr.stroke()
            lab = "jetzt" if k == 0 else (f"−{k // 60} min" if k % 60 == 0 else f"−{k} s")
            text(cr, x, y0 + ph + 5, lab, p["text_muted"], 8, align="center" if k else "right")
            k += step
        if self.only:
            records = [r for r in records if r.net.bssid == self.only]
            selected = self.only
        has_sel = any(r.net.bssid == selected for r in records)
        order = sorted(records, key=lambda r: (r.net.bssid == selected, r.net.signal))
        cr.save()
        cr.rectangle(x0, y0 - 2, pw + 2, ph + 4)
        cr.clip()
        ends = []
        for r in order:
            pts = [(t, s) for t, s in r.history if t >= t0 - self.gap]
            if not pts:
                continue
            is_sel = r.net.bssid == selected
            color = theme.series(r.color)
            alpha = 1.0 if (is_sel or not has_sel) else 0.28
            _set(cr, color, alpha)
            cr.set_line_width(3 if is_sel else 1.6)
            cr.set_line_join(1)
            prev = None
            for t, s in pts:
                x, y = x_of(t), self.y_of(s, y0, ph)
                if prev is None or t - prev > self.gap:
                    cr.move_to(x, y)
                else:
                    cr.line_to(x, y)
                prev = t
            cr.stroke()
            if len(pts) == 1 or (self.only and len(pts) < 30):
                for t, s in pts[-1:] if len(pts) == 1 else pts:
                    cr.new_path()
                    cr.arc(x_of(t), self.y_of(s, y0, ph), 3.2 if is_sel else 2.2, 0, 2 * math.pi)
                    cr.fill()
            if now - pts[-1][0] < self.gap * 2:
                ends.append((self.y_of(pts[-1][1], y0, ph), r, is_sel, alpha))
        cr.restore()
        if not ends and not records:
            text(cr, x0 + pw / 2, y0 + ph / 2, "Noch keine Messwerte", p["text_muted"], 11, align="center", valign="middle")
        if not self.labels:
            return
        # Namen am rechten Rand: ausgewähltes Netz und die stärksten
        ends.sort(key=lambda e: (not e[2], -e[1].net.signal))
        shown = ends[:9]
        shown.sort(key=lambda e: e[0])
        last = -1e9
        for y, r, is_sel, alpha in shown:
            y = max(y, last + 13)
            last = y
            _set(cr, theme.series(r.color), alpha)
            cr.new_path()
            cr.arc(x0 + pw + 10, y, 3.5, 0, 2 * math.pi)
            cr.fill()
            name = r.net.name
            if len(name) > 17:
                name = name[:16] + "…"
            text(cr, x0 + pw + 18, y, f"{name}  {r.net.signal:.0f}".replace("-", "−"), p["text"] if alpha > 0.5 else p["text_muted"],
                 8, valign="middle", bold=is_sel)


# ------------------------------------------------------------------ Anzeige zum Verfolgen

class Gauge(Gtk.DrawingArea):
    START, END = math.radians(150), math.radians(390)
    LO, HI = -95, -30

    def __init__(self):
        super().__init__(hexpand=True, content_height=210)
        self.value = None
        self.set_draw_func(self._draw)

    def set_value(self, v):
        self.value = v
        self.queue_draw()

    def _ang(self, v):
        f = (max(self.LO, min(self.HI, v)) - self.LO) / (self.HI - self.LO)
        return self.START + f * (self.END - self.START)

    def _draw(self, _a, cr, w, h):
        p = theme.palette()
        cx, cy = w / 2, h * 0.56
        r = min(w / 2 - 44, h * 0.40)
        cr.set_line_cap(1)
        cr.new_path()
        cr.set_line_width(16)
        _set(cr, p["text_muted"], 0.18)
        cr.arc(cx, cy, r, self.START, self.END)
        cr.stroke()
        # Bereiche: schwach, mäßig, gut
        for a, b, col in ((-95, -80, p["red"]), (-80, -67, p["warn"]), (-67, -30, p["green"])):
            _set(cr, col, 0.30)
            cr.new_path()
            cr.set_line_width(4)
            cr.arc(cx, cy, r + 14, self._ang(a), self._ang(b))
            cr.stroke()
        for d in range(-90, -29, 10):
            a = self._ang(d)
            text(cr, cx + (r + 28) * math.cos(a), cy + (r + 28) * math.sin(a), str(d).replace("-", "−"), p["text_muted"], 8,
                 align="center", valign="middle")
        if self.value is None:
            return
        col = p["green"] if self.value >= -67 else (p["warn"] if self.value >= -80 else p["red"])
        _set(cr, col)
        cr.new_path()
        cr.set_line_width(16)
        cr.arc(cx, cy, r, self.START, self._ang(self.value))
        cr.stroke()
        text(cr, cx, cy - 4, f"{self.value:.0f}".replace("-", "−"), p["text_strong"], 30, align="center", valign="middle", bold=True)
        text(cr, cx, cy + 26, f"dBm · {wifi.quality_text(self.value)}", p["text_muted"], 10, align="center")
