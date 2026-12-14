"""Keep-Farben und das dazu passende CSS (hell/dunkel)."""

import gkeepapi
from gi.repository import Adw, Gdk, Gtk

ColorValue = gkeepapi.node.ColorValue

# (Name, helles Design, dunkles Design) – angelehnt an die Keep-Farben
COLORS = {
    ColorValue.White: ("Standard", None, None),
    ColorValue.Red: ("Rot", "#faafa8", "#77172e"),
    ColorValue.Orange: ("Orange", "#f39f76", "#692b17"),
    ColorValue.Yellow: ("Gelb", "#fff8b8", "#7c4a03"),
    ColorValue.Green: ("Grün", "#e2f6d3", "#264d3b"),
    ColorValue.Teal: ("Türkis", "#b4ddd3", "#0c625d"),
    ColorValue.Blue: ("Blau", "#d4e4ed", "#256377"),
    ColorValue.DarkBlue: ("Dunkelblau", "#aeccdc", "#284255"),
    ColorValue.Purple: ("Lila", "#d3bfdb", "#472e5b"),
    ColorValue.Pink: ("Rosa", "#f6e2dd", "#6c394f"),
    ColorValue.Brown: ("Braun", "#e9e3d4", "#4b443a"),
    ColorValue.Gray: ("Grau", "#efeff1", "#3c3f43"),
}


def css_class(color) -> str:
    try:
        return "keep-" + color.value.lower()
    except AttributeError:
        return "keep-default"


def swatch_hex(color, dark: bool):
    _, light, darkc = COLORS.get(color, (None, None, None))
    return darkc if dark else light


BASE_CSS = """
.note-title { font-size: 1.45em; font-weight: 700; background: none; min-height: 40px; outline: none; box-shadow: none; }
.note-body { background: none; font-size: 1.05em; }
.note-body text { background: none; }
.note-editor { transition: background-color 200ms; }
.checklist { background: none; }
.checklist > row { padding: 0; min-height: 0; }
.checklist > row:hover { background: alpha(currentColor, 0.04); }
.item-entry { background: none; min-height: 34px; outline: none; box-shadow: none; }
.item-done { text-decoration-line: line-through; opacity: 0.55; }
.item-remove { opacity: 0.35; min-width: 24px; min-height: 24px; }
.check-item:hover .item-remove { opacity: 0.9; }
.done-expander { margin-top: 12px; }
.note-card { border-radius: 12px; padding: 10px 12px; border: 1px solid alpha(currentColor, 0.12); }
.note-list > row { padding: 4px 6px; background: none; }
.note-list > row:selected { background: none; }
.note-list > row:selected .note-card { box-shadow: inset 0 0 0 2px @accent_color; }
.card-title { font-weight: 700; }
.card-preview { opacity: 0.75; }
.swatch { min-width: 28px; min-height: 28px; border-radius: 999px; padding: 0;
          border: 2px solid alpha(currentColor, 0.2); }
.swatch.selected { border: 3px solid @accent_color; }
.swatch-default { background: @window_bg_color; }
.color-dot { min-width: 14px; min-height: 14px; border-radius: 999px;
             border: 1px solid alpha(currentColor, 0.35); }
"""


def _palette_css(dark: bool) -> str:
    out = []
    for color, (_n, light, darkc) in COLORS.items():
        cls = css_class(color)
        hexv = darkc if dark else light
        if hexv is None:
            out.append(f".note-card.{cls} {{ background-color: alpha(@card_bg_color, 1); }}")
            out.append(f".color-dot.{cls} {{ background: @window_bg_color; }}")
            continue
        out.append(f".note-editor.{cls} {{ background-color: {hexv}; }}")
        out.append(f".note-card.{cls} {{ background-color: {hexv}; border-color: transparent; }}")
        out.append(f".swatch.{cls}, .color-dot.{cls} {{ background: {hexv}; }}")
    return "\n".join(out)


class StyleLoader:
    def __init__(self):
        display = Gdk.Display.get_default()
        self.base = Gtk.CssProvider()
        _load(self.base, BASE_CSS)
        Gtk.StyleContext.add_provider_for_display(
            display, self.base, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
        )
        self.palette = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            display, self.palette, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1
        )
        self.manager = Adw.StyleManager.get_default()
        self.manager.connect("notify::dark", lambda *_: self.update())
        self.update()

    @property
    def dark(self):
        return self.manager.get_dark()

    def update(self):
        _load(self.palette, _palette_css(self.dark))


def _load(provider, css):
    try:
        provider.load_from_string(css)  # GTK ≥ 4.12
    except AttributeError:
        provider.load_from_data(css, -1)
