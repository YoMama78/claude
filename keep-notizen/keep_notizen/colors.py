"""Keep-Farben und das dazu passende CSS (hell/dunkel)."""

import gkeepapi
from gi.repository import Adw, Gdk, Gtk

from . import theme

ColorValue = gkeepapi.node.ColorValue

# Name und Farbe je Design – angelehnt an die Keep-Farben, für Gruvbox aus der Gruvbox-Palette
COLORS = {
    ColorValue.White: ("Standard", None, None, None),
    ColorValue.Red: ("Rot", "#faafa8", "#77172e", "#fb4934"),
    ColorValue.Orange: ("Orange", "#f39f76", "#692b17", "#fe8019"),
    ColorValue.Yellow: ("Gelb", "#fff8b8", "#7c4a03", "#fabd2f"),
    ColorValue.Green: ("Grün", "#e2f6d3", "#264d3b", "#b8bb26"),
    ColorValue.Teal: ("Türkis", "#b4ddd3", "#0c625d", "#8ec07c"),
    ColorValue.Blue: ("Blau", "#d4e4ed", "#256377", "#83a598"),
    ColorValue.DarkBlue: ("Dunkelblau", "#aeccdc", "#284255", "#458588"),
    ColorValue.Purple: ("Lila", "#d3bfdb", "#472e5b", "#b16286"),
    ColorValue.Pink: ("Rosa", "#f6e2dd", "#6c394f", "#d3869b"),
    ColorValue.Brown: ("Braun", "#e9e3d4", "#4b443a", "#d65d0e"),
    ColorValue.Gray: ("Grau", "#efeff1", "#3c3f43", "#928374"),
}
_IDX = {"light": 1, "dark": 2, "gruvbox": 3}
GRUVBOX_BG = "#282828"


def _mix(fg, bg, a):
    f = [int(fg[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(bg[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x * a + y * (1 - a)):02x}" for x, y in zip(f, b))


def note_hex(color, theme_name):
    """Hintergrundfarbe einer Notiz im gewählten Design (None = Standard)."""
    entry = COLORS.get(color)
    if not entry:
        return None
    val = entry[_IDX.get(theme_name, 3)]
    if val and theme_name == "gruvbox":
        val = _mix(val, GRUVBOX_BG, 0.32)  # gedämpft, damit hellbeige Schrift gut lesbar bleibt
    return val


def css_class(color) -> str:
    try:
        return "keep-" + color.value.lower()
    except AttributeError:
        return "keep-default"


BASE_CSS = """
.note-title { font-size: 1.45em; font-weight: 700; background: none; min-height: 40px; outline: none; box-shadow: none; }
.note-body { background: none; font-size: 1.05em; }
.note-body text { background: none; }
.note-editor { transition: background-color 200ms; }
.checklist { background: none; }
.checklist > row { padding: 0; min-height: 0; }
.checklist > row:hover { background: alpha(currentColor, 0.04); }
.note-editor check:not(:checked) { background-color: alpha(currentColor, 0.06); background-image: none;
                                    border: 2px solid alpha(currentColor, 0.55); box-shadow: none; }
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
.swatch-grid flowboxchild { padding: 0; background: none; }
button.swatch { min-width: 30px; min-height: 30px; border-radius: 999px; padding: 0;
                border: 2px solid alpha(currentColor, 0.25); }
button.swatch.selected { border: 3px solid @accent_color; }
box.color-dot { min-width: 16px; min-height: 16px; border-radius: 999px;
                border: 1px solid alpha(currentColor, 0.4); }
"""


def _palette_css(theme_name: str) -> str:
    out = []
    for color in COLORS:
        cls = css_class(color)
        hexv = note_hex(color, theme_name)
        if hexv is None:
            out.append(f".note-card.{cls} {{ background-color: @card_bg_color; }}")
            out.append(
                f"button.swatch.{cls}, box.color-dot.{cls} "
                "{ background-color: @window_bg_color; background-image: none; }"
            )
            continue
        out.append(f".note-editor.{cls} {{ background-color: {hexv}; }}")
        out.append(f".note-card.{cls} {{ background-color: {hexv}; border-color: transparent; }}")
        out.append(
            f"button.swatch.{cls}, button.swatch.{cls}:hover, box.color-dot.{cls} "
            f"{{ background-color: {hexv}; background-image: none; box-shadow: none; }}"
        )
    return "\n".join(out)


class StyleLoader:
    """Lädt Design und Notizfarben.

    Alles läuft mit USER-Priorität (+1/+2), damit ein eigenes ~/.config/gtk-4.0/gtk.css
    die Notizfarben nicht überdeckt – genau das ließ die Farbauswahl leer erscheinen.
    """

    def __init__(self, theme_name):
        display = Gdk.Display.get_default()
        self.theme_css = Gtk.CssProvider()
        self.base = Gtk.CssProvider()
        self.palette = Gtk.CssProvider()
        _load(self.base, BASE_CSS)
        for i, prov in enumerate((self.theme_css, self.base, self.palette)):
            Gtk.StyleContext.add_provider_for_display(
                display, prov, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1 + i
            )
        self.apply(theme_name)

    def apply(self, theme_name):
        name = theme.set_theme(theme_name)
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if theme.is_dark() else Adw.ColorScheme.FORCE_LIGHT
        )
        _load(self.theme_css, theme.css())
        _load(self.palette, _palette_css(name))
        return name


def _load(provider, css):
    try:
        provider.load_from_string(css)  # GTK ≥ 4.12
    except AttributeError:
        provider.load_from_data(css.encode())
