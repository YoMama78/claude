"""Wiederverwendbare Widgets: Seitengerüst, Infozeilen, Tabellen, Diagramme."""

import math
from collections import deque

from gi.repository import Adw, Gtk, Pango, PangoCairo

from . import theme
from .util import fmt_bits

# Farben sind Schlüssel der aktiven Palette (theme.py), damit ein Designwechsel wirkt.
DOWN_COLOR = "down"
UP_COLOR = "up"
QUALITY_RGB = {"success": "green", "warning": "warn", "error": "red", None: "neutral"}


def label(text="", css=(), xalign=0.0, wrap=False, selectable=False, ellipsize=False):
    lbl = Gtk.Label(label=str(text), xalign=xalign)
    lbl.set_wrap(wrap)
    if wrap:
        lbl.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
    if ellipsize:
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
    if selectable:
        lbl.set_selectable(True)
        lbl.set_can_focus(False)
    for c in ([css] if isinstance(css, str) or css is None else css):
        if c:
            lbl.add_css_class(c)
    return lbl


def plain_row(cls, title):
    """Zeile ohne Pango-Markup (Gerätenamen können „&“ oder „<“ enthalten)."""
    row = cls()
    row.set_use_markup(False)
    row.set_title(str(title))
    return row


def info_row(title, value, subtitle=None, css=None, icon=None):
    row = plain_row(Adw.ActionRow, title)
    if subtitle:
        row.set_subtitle(subtitle)
    if icon:
        row.add_prefix(Gtk.Image.new_from_icon_name(icon))
    val = label(value if value not in (None, "") else "–", css=css, xalign=1.0,
                wrap=True, selectable=True)
    val.set_justify(Gtk.Justification.RIGHT)
    val.set_natural_wrap_mode(Gtk.NaturalWrapMode.NONE)
    val.set_max_width_chars(42)
    row.add_suffix(val)
    row.value_label = val
    return row


def group(title=None, description=None, rows=(), suffix=None):
    g = Adw.PreferencesGroup()
    if title:
        g.set_title(title)
    if description:
        g.set_description(description)
    if suffix is not None:
        g.set_header_suffix(suffix)
    for r in rows:
        g.add(r)
    return g


def GLib_escape(text):
    from gi.repository import GLib
    return GLib.markup_escape_text(str(text))


def clear_box(box):
    child = box.get_first_child()
    while child:
        nxt = child.get_next_sibling()
        box.remove(child)
        child = nxt


class Page(Gtk.Box):
    """Seitengerüst mit Lade-, Fehler- und Inhaltszustand."""

    def __init__(self, error_icon="dialog-warning-symbolic", max_width=1100):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.loaded = False
        self.on_retry = None

        self.banner = Adw.Banner()
        self.banner.set_button_label("Erneut versuchen")
        self.banner.connect("button-clicked", lambda *_: self.on_retry and self.on_retry())
        self.append(self.banner)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vexpand=True)
        self.append(self.stack)

        spinner = Gtk.Spinner(spinning=True, width_request=32, height_request=32,
                              halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
        self.stack.add_named(spinner, "loading")

        self.error_page = Adw.StatusPage(icon_name=error_icon, title="Daten nicht verfügbar")
        btn = Gtk.Button(label="Erneut versuchen", halign=Gtk.Align.CENTER)
        btn.add_css_class("pill")
        btn.add_css_class("suggested-action")
        btn.connect("clicked", lambda *_: self.on_retry and self.on_retry())
        self.error_page.set_child(btn)
        self.stack.add_named(self.error_page, "error")

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24,
                               margin_top=18, margin_bottom=24, margin_start=12, margin_end=12)
        clamp = Adw.Clamp(maximum_size=max_width, tightening_threshold=700, child=self.content)
        self.scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=clamp)
        self.stack.add_named(self.scroller, "content")

    def set_loading(self):
        if not self.loaded:
            self.stack.set_visible_child_name("loading")

    def show_content(self):
        self.loaded = True
        self.banner.set_revealed(False)
        self.stack.set_visible_child_name("content")

    def show_error(self, err):
        msg = str(err) or err.__class__.__name__
        if self.loaded:
            self.banner.set_title(GLib_escape(f"Aktualisierung fehlgeschlagen: {msg}"))
            self.banner.set_revealed(True)
        else:
            self.error_page.set_description(GLib_escape(msg))
            self.stack.set_visible_child_name("error")

    def reset(self):
        self.loaded = False
        self.banner.set_revealed(False)
        self.stack.set_visible_child_name("loading")


def status_card(icon, title, subtitle, css):
    box = Gtk.Box(spacing=18, css_classes=["card"])
    inner = Gtk.Box(spacing=18, margin_top=18, margin_bottom=18, margin_start=18, margin_end=18)
    box.append(inner)
    img = Gtk.Image.new_from_icon_name(icon)
    img.set_pixel_size(48)
    if css:
        img.add_css_class(css)
    inner.append(img)
    texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
    texts.append(label(title, css="title-2", wrap=True))
    if subtitle:
        texts.append(label(subtitle, css="dim-label", wrap=True, selectable=True))
    inner.append(texts)
    return box


def stat_tile(caption, value, css=None, icon=None):
    """Kleine Kennzahl-Kachel."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, css_classes=["card"],
                  hexpand=True)
    inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4,
                    margin_top=12, margin_bottom=12, margin_start=14, margin_end=14)
    box.append(inner)
    head = Gtk.Box(spacing=6)
    if icon:
        img = Gtk.Image.new_from_icon_name(icon)
        img.add_css_class("dim-label")
        head.append(img)
    head.append(label(caption, css=("caption-heading", "dim-label"), ellipsize=True))
    inner.append(head)
    val = label(value, css=("title-3", "numeric") + ((css,) if css else ()), wrap=True)
    inner.append(val)
    box.value_label = val
    return box


def tile_row(tiles, min_per_line=2, max_per_line=4):
    flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                       min_children_per_line=min_per_line, max_children_per_line=max_per_line,
                       column_spacing=12, row_spacing=12)
    for t in tiles:
        flow.append(t)
    for child in list(_children(flow)):
        child.set_focusable(False)
    return flow


def _children(w):
    c = w.get_first_child()
    while c:
        yield c
        c = c.get_next_sibling()


def table(columns, rows):
    """columns: [(Titel, xalign)], rows: [[(Text, css) | Text]] -> Karten-Widget."""
    grid = Gtk.Grid(column_spacing=22, row_spacing=7, margin_top=12, margin_bottom=12,
                    margin_start=14, margin_end=14)
    for c, (title, xalign) in enumerate(columns):
        grid.attach(label(title, css=("caption-heading", "dim-label"), xalign=xalign), c, 0, 1, 1)
    sep = Gtk.Separator(margin_top=2, margin_bottom=2)
    grid.attach(sep, 0, 1, len(columns), 1)
    for r, row in enumerate(rows, start=2):
        for c, cell in enumerate(row):
            text, css = (cell if isinstance(cell, tuple) else (cell, None))
            grid.attach(label("–" if text in (None, "") else text,
                              css=("numeric", css), xalign=columns[c][1], selectable=True),
                        c, r, 1, 1)
    sw = Gtk.ScrolledWindow(vscrollbar_policy=Gtk.PolicyType.NEVER,
                            hscrollbar_policy=Gtk.PolicyType.AUTOMATIC,
                            propagate_natural_height=True, child=grid)
    card = Gtk.Box(css_classes=["card"])
    sw.set_hexpand(True)
    card.append(sw)
    return card


# ----------------------------------------------------------------- Diagramme
def nice_max(v):
    if v <= 0:
        return 1
    exp = 10 ** math.floor(math.log10(v))
    for m in (1, 2, 2.5, 5, 10):
        if v <= m * exp:
            return m * exp
    return 10 * exp


def nice_scale(vmin, vmax, ticks=4):
    if vmax <= vmin:
        vmax = vmin + 1
    raw = (vmax - vmin) / ticks
    exp = 10 ** math.floor(math.log10(raw))
    step = next(m * exp for m in (1, 2, 2.5, 5, 10) if m * exp >= raw)
    lo = math.floor(vmin / step) * step
    hi = math.ceil(vmax / step) * step
    while (hi - lo) / step > ticks + 1:
        step = next(m * exp for m in (2, 2.5, 5, 10, 20) if m * exp > step)
        lo = math.floor(vmin / step) * step
        hi = math.ceil(vmax / step) * step
    return lo, hi, step


def _fg(widget):
    try:
        c = widget.get_color()
        return c.red, c.green, c.blue
    except AttributeError:
        return (0.5, 0.5, 0.5)


def _text(widget, cr, text, x, y, align=0.0, valign=0.0, alpha=0.7, size=None, bold=False):
    layout = widget.create_pango_layout(text)
    if size or bold:
        desc = widget.get_pango_context().get_font_description().copy()
        if size:
            desc.set_size(int(size * Pango.SCALE))
        if bold:
            desc.set_weight(Pango.Weight.BOLD)
        layout.set_font_description(desc)
    w, h = layout.get_pixel_size()
    r, g, b = _fg(widget)
    cr.set_source_rgba(r, g, b, alpha)
    cr.move_to(x - w * align, y - h * valign)
    PangoCairo.show_layout(cr, layout)
    return w, h


class RateGraph(Gtk.DrawingArea):
    """Live-Durchsatz (Download als Fläche, Upload als Linie)."""

    def __init__(self, capacity=150, height=170):
        super().__init__(content_height=height, hexpand=True)
        self.capacity = capacity
        self.rx = deque(maxlen=capacity)
        self.tx = deque(maxlen=capacity)
        self.set_draw_func(self._draw)

    def push(self, rx_bits, tx_bits):
        self.rx.append(rx_bits)
        self.tx.append(tx_bits)
        self.queue_draw()

    def _draw(self, area, cr, w, h):
        left, right, top, bottom = 74, 10, 10, 8
        pw, ph = max(w - left - right, 10), max(h - top - bottom, 10)
        peak = max(list(self.rx) + list(self.tx) + [1e6])
        top_val = nice_max(peak * 1.1)
        fr, fg, fb = _fg(self)
        cr.set_line_width(1)
        for i in range(5):
            y = top + ph - ph * i / 4
            cr.set_source_rgba(fr, fg, fb, 0.12)
            cr.move_to(left, y + 0.5)
            cr.line_to(left + pw, y + 0.5)
            cr.stroke()
            _text(self, cr, fmt_bits(top_val * i / 4) if i else "0", left - 8, y,
                  align=1.0, valign=0.5, alpha=0.55, size=8)
        step = pw / (self.capacity - 1)

        def path(values):
            n = len(values)
            for i, v in enumerate(values):
                x = left + pw - (n - 1 - i) * step
                y = top + ph - ph * min(v / top_val, 1)
                (cr.move_to if i == 0 else cr.line_to)(x, y)
            return n

        if len(self.rx) > 1:
            n = path(self.rx)
            cr.line_to(left + pw, top + ph)
            cr.line_to(left + pw - (n - 1) * step, top + ph)
            cr.close_path()
            cr.set_source_rgba(*theme.rgb(DOWN_COLOR), 0.22)
            cr.fill()
            path(self.rx)
            cr.set_source_rgb(*theme.rgb(DOWN_COLOR))
            cr.set_line_width(2)
            cr.stroke()
        if len(self.tx) > 1:
            path(self.tx)
            cr.set_source_rgb(*theme.rgb(UP_COLOR))
            cr.set_line_width(2)
            cr.stroke()
        if len(self.rx) <= 1:
            _text(self, cr, "Messung läuft …", left + pw / 2, top + ph / 2,
                  align=0.5, valign=0.5, alpha=0.5)


class BarChart(Gtk.DrawingArea):
    """Einfaches Balkendiagramm (gruppiert, auch mit negativen Werten)."""

    def __init__(self, height=200, value_fmt=str, axis_fmt=None, show_values=True):
        super().__init__(content_height=height, hexpand=True)
        self.labels, self.series, self.bar_colors = [], [], None
        self.value_fmt = value_fmt
        self.axis_fmt = axis_fmt or value_fmt
        self.show_values = show_values
        self.refs = []  # Hilfslinien: (Wert, Farbe)
        self.vrange = None  # Mindestbereich der Achse (lo, hi)
        self.set_draw_func(self._draw)

    def set_data(self, labels, series, bar_colors=None, refs=(), vrange=None):
        """series: [(Name, [Werte], (r,g,b))]; bar_colors: Farben je Balken (1 Serie)."""
        self.labels, self.series, self.bar_colors = list(labels), list(series), bar_colors
        self.refs = list(refs)
        self.vrange = vrange
        self.queue_draw()

    def _draw(self, area, cr, w, h):
        if not self.labels or not self.series:
            return
        left, right, top, bottom = 64, 8, 22 if self.show_values else 10, 24
        pw, ph = max(w - left - right, 10), max(h - top - bottom, 10)
        vals = [v for _, s, _ in self.series for v in s if v is not None]
        vals += [r for r, _ in self.refs]
        vals += list(self.vrange) if self.vrange else [0]
        lo, hi, step = nice_scale(min(vals), max(vals))
        span = hi - lo
        base = 0 if lo <= 0 <= hi else (lo if lo > 0 else hi)

        def ypos(v):
            return top + ph - (v - lo) / span * ph

        fr, fg, fb = _fg(self)
        cr.set_line_width(1)
        v = lo
        while v <= hi + step / 2:
            y = ypos(v)
            cr.set_source_rgba(fr, fg, fb, 0.12)
            cr.move_to(left, y + 0.5)
            cr.line_to(left + pw, y + 0.5)
            cr.stroke()
            _text(self, cr, self.axis_fmt(v), left - 8, y, align=1.0, valign=0.5,
                  alpha=0.55, size=8)
            v += step
        if lo < 0 < hi:
            cr.set_source_rgba(fr, fg, fb, 0.45)
            cr.move_to(left, ypos(0) + 0.5)
            cr.line_to(left + pw, ypos(0) + 0.5)
            cr.stroke()
        for ref, col in self.refs:
            cr.set_source_rgba(*theme.rgb(col), 0.8)
            cr.set_dash([4, 4])
            cr.move_to(left, ypos(ref) + 0.5)
            cr.line_to(left + pw, ypos(ref) + 0.5)
            cr.stroke()
            cr.set_dash([])

        n = len(self.labels)
        ns = len(self.series)
        slot = pw / n
        gap = slot * (0.22 if n < 12 else 0.18)
        bw = min((slot - gap) / ns, 56)
        gap = slot - bw * ns
        every = max(1, math.ceil(n / max(pw / 28, 1)))
        for i, lab in enumerate(self.labels):
            x0 = left + i * slot + gap / 2
            for s, (_, values, color) in enumerate(self.series):
                v = values[i]
                if v is None:
                    continue
                col = self.bar_colors[i] if (self.bar_colors and ns == 1) else color
                y1, y0 = ypos(max(v, base)), ypos(min(v, base))
                x = x0 + s * bw
                r = min(3, bw / 3)
                _round_rect(cr, x, y1, max(bw - 1, 1), max(y0 - y1, 1), r)
                cr.set_source_rgb(*theme.rgb(col))
                cr.fill()
                if self.show_values and n <= 8:
                    _text(self, cr, self.value_fmt(v), x + bw / 2, y1 - 2, align=0.5,
                          valign=1.0, alpha=0.75, size=8)
            if i % every == 0:
                _text(self, cr, str(lab), left + i * slot + slot / 2, top + ph + 6,
                      align=0.5, alpha=0.6, size=8)


def _round_rect(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    cr.close_path()


def legend(items):
    box = Gtk.Box(spacing=14)
    for name, rgb in items:
        dot = Gtk.DrawingArea(content_width=10, content_height=10, valign=Gtk.Align.CENTER)

        def draw(_a, cr, w, h, rgb=rgb):
            cr.arc(w / 2, h / 2, min(w, h) / 2, 0, 2 * math.pi)
            cr.set_source_rgb(*theme.rgb(rgb))
            cr.fill()

        dot.set_draw_func(draw)
        item = Gtk.Box(spacing=6)
        item.append(dot)
        item.append(label(name, css="caption"))
        box.append(item)
    return box


class LineChart(Gtk.DrawingArea):
    """Liniendiagramm für Verläufe (Werte chronologisch, neuester rechts)."""

    def __init__(self, height=170, axis_fmt=str, fill=True):
        super().__init__(content_height=height, hexpand=True)
        self.series, self.refs, self.vrange = [], [], None
        self.axis_fmt = axis_fmt
        self.fill = fill
        self.set_draw_func(self._draw)

    def set_data(self, series, refs=(), vrange=None):
        """series: [(Name, [Werte], (r,g,b))]"""
        self.series, self.refs, self.vrange = list(series), list(refs), vrange
        self.queue_draw()

    def _draw(self, area, cr, w, h):
        vals = [v for _, s, _ in self.series for v in s if v is not None]
        if not vals:
            _text(self, cr, "Keine Werte", w / 2, h / 2, align=0.5, valign=0.5, alpha=0.5)
            return
        left, right, top, bottom = 64, 10, 10, 8
        pw, ph = max(w - left - right, 10), max(h - top - bottom, 10)
        extra = [r for r, _ in self.refs] + (list(self.vrange) if self.vrange else [])
        lo, hi, step = nice_scale(min(vals + extra), max(vals + extra))
        span = hi - lo or 1

        def ypos(v):
            return top + ph - (v - lo) / span * ph

        fr, fg, fb = _fg(self)
        cr.set_line_width(1)
        v = lo
        while v <= hi + step / 2:
            cr.set_source_rgba(fr, fg, fb, 0.12)
            cr.move_to(left, ypos(v) + 0.5)
            cr.line_to(left + pw, ypos(v) + 0.5)
            cr.stroke()
            _text(self, cr, self.axis_fmt(v), left - 8, ypos(v), align=1.0, valign=0.5,
                  alpha=0.55, size=8)
            v += step
        for ref, col in self.refs:
            cr.set_source_rgba(*theme.rgb(col), 0.8)
            cr.set_dash([4, 4])
            cr.move_to(left, ypos(ref) + 0.5)
            cr.line_to(left + pw, ypos(ref) + 0.5)
            cr.stroke()
            cr.set_dash([])
        n = max(len(s) for _, s, _ in self.series)
        stepx = pw / max(n - 1, 1)
        for _name, values, col in self.series:
            pts = [(left + i * stepx, ypos(v)) for i, v in enumerate(values) if v is not None]
            if len(pts) < 2:
                continue
            if self.fill:
                cr.move_to(pts[0][0], top + ph)
                for x, y in pts:
                    cr.line_to(x, y)
                cr.line_to(pts[-1][0], top + ph)
                cr.close_path()
                cr.set_source_rgba(*theme.rgb(col), 0.18)
                cr.fill()
            cr.move_to(*pts[0])
            for x, y in pts[1:]:
                cr.line_to(x, y)
            cr.set_source_rgb(*theme.rgb(col))
            cr.set_line_width(2)
            cr.stroke()


def chart_card(chart):
    card = Gtk.Box(css_classes=["card"])
    inner = Gtk.Box(margin_top=10, margin_bottom=8, margin_start=6, margin_end=12, hexpand=True)
    inner.append(chart)
    card.append(inner)
    return card


def level_row(title, fraction, text, subtitle=None, css=None):
    """Zeile mit Füllstandsbalken (0…1)."""
    row = plain_row(Adw.ActionRow, title)
    if subtitle:
        row.set_subtitle(subtitle)
    box = Gtk.Box(spacing=12, valign=Gtk.Align.CENTER)
    bar = Gtk.LevelBar(min_value=0, max_value=1, value=max(0.0, min(fraction or 0, 1)),
                       width_request=160, valign=Gtk.Align.CENTER)
    bar.remove_offset_value("low")
    bar.remove_offset_value("high")
    bar.remove_offset_value("full")
    if css in ("warning", "error"):
        bar.add_css_class(css)
    box.append(bar)
    box.append(label(text, css=("numeric", css), xalign=1.0))
    row.add_suffix(box)
    return row
