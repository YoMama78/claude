"""Reiter „System“: Temperatur, Prozessor, Arbeitsspeicher und Speicher der FRITZ!Box."""

from gi.repository import Gtk

from ..util import de_num, fmt_bytes, GOOD, WARN, BAD
from ..widgets import (Page, LineChart, chart_card, clear_box, group, label,
                       legend, level_row, stat_tile, tile_row, UP_COLOR)

TEMP_COLOR = (0.93, 0.45, 0.20)
CPU_COLOR = (0.56, 0.35, 0.85)
CACHE_COLOR = (0.55, 0.55, 0.6)


def q_temp(t):
    if t is None:
        return None
    return GOOD if t < 75 else (WARN if t < 90 else BAD)


def q_load(p):
    if p is None:
        return None
    return GOOD if p < 70 else (WARN if p < 90 else BAD)


def _pct(v):
    return "–" if v is None else f"{de_num(v, 0)} %"


def _chrono(values):
    """Die Box liefert den neuesten Wert zuerst – für Diagramme umdrehen."""
    return list(reversed(values))


def _span(n, interval):
    if not n or not interval:
        return None
    secs = n * interval
    if secs >= 3600:
        h = round(secs / 3600)
        return f"etwa {h} Stunde" + ("" if h == 1 else "n")
    m = round(secs / 60)
    return f"etwa {m} Minute" + ("" if m == 1 else "n")


class SystemPage(Page):
    def __init__(self):
        super().__init__(error_icon="fritz-system-symbolic")

    def update(self, d):
        clear_box(self.content)
        temp, cpu, freq = d.get("temp") or [], d.get("cpu") or [], d.get("freq") or []
        used, cache, free = d.get("ram_used") or [], d.get("ram_cache") or [], d.get("ram_free") or []
        span = _span(max(len(temp), len(cpu)), d.get("interval"))
        hint = "Verlauf, neuester Wert rechts" + (f" ({span})" if span else "")

        t_now = temp[0] if temp else None
        c_now = cpu[0] if cpu else None
        ram_now = None
        if used:
            total = used[0] + (cache[0] if cache else 0) + (free[0] if free else 0)
            ram_now = used[0] / total * 100 if total else None
        tiles = [
            stat_tile("CPU-Temperatur", f"{de_num(t_now, 0)} °C" if t_now is not None else "–",
                      css=q_temp(t_now), icon="fritz-system-symbolic"),
            stat_tile("Höchste Temperatur", f"{de_num(max(temp), 0)} °C" if temp else "–",
                      css=q_temp(max(temp)) if temp else None),
            stat_tile("CPU-Auslastung", _pct(c_now), css=q_load(c_now)),
            stat_tile("Arbeitsspeicher belegt", _pct(ram_now)),
        ]
        ov = group("Übersicht")
        ov.add(tile_row(tiles, 2, 4))
        self.content.append(ov)

        if temp:
            ch = LineChart(axis_fmt=lambda v: f"{de_num(v, 0)} °C")
            ch.set_data([("Temperatur", _chrono(temp), TEMP_COLOR)], vrange=(30, 80))
            g = group("CPU-Temperatur", description=hint)
            g.add(chart_card(ch))
            self.content.append(g)

        if cpu:
            ch = LineChart(axis_fmt=lambda v: f"{de_num(v, 0)} %")
            ch.set_data([("Auslastung", _chrono(cpu), CPU_COLOR)], vrange=(0, 100))
            desc = hint + (f" · Takt aktuell {de_num(freq[0], 0)} MHz" if freq and freq[0] else "")
            g = group("CPU-Auslastung", description=desc)
            g.add(chart_card(ch))
            self.content.append(g)

        if used or free:
            g = group("Arbeitsspeicher", description="Anteile am gesamten Arbeitsspeicher",
                      suffix=legend([("Belegt", UP_COLOR), ("Cache", CACHE_COLOR)]))
            u, c, f = (used[0] if used else 0), (cache[0] if cache else 0), (free[0] if free else 0)
            total = (u + c + f) or 100
            for title, val, sub in (("Fest belegt", u, "von Programmen genutzt"),
                                    ("Cache", c, "kann bei Bedarf freigegeben werden"),
                                    ("Frei", f, None)):
                g.add(level_row(title, val / total, _pct(val / total * 100), subtitle=sub))
            if len(used) > 1:
                ch = LineChart(axis_fmt=lambda v: f"{de_num(v, 0)} %", fill=False)
                ch.set_data([("Belegt", _chrono(used), UP_COLOR),
                             ("Cache", _chrono(cache), CACHE_COLOR)], vrange=(0, 100))
                g.add(Gtk.Box(height_request=12))
                g.add(chart_card(ch))
            self.content.append(g)

        g = group("Speicher (NAS)", description="Interner Speicher und angeschlossene USB-Speicher")
        storage = d.get("storage") or []
        if storage:
            for s in storage:
                frac = (s["used"] / s["total"]) if s.get("total") and s.get("used") is not None else 0
                css = BAD if frac > 0.95 else (WARN if frac > 0.85 else None)
                g.add(level_row(s["name"], frac,
                                f"{fmt_bytes(s.get('free'))} frei von {fmt_bytes(s.get('total'))}",
                                subtitle=s.get("type") or None, css=css))
        else:
            g.add(label("Kein Speicher gefunden. Ist „Speicher (NAS)“ aktiv und hat der Benutzer das "
                        "Recht „Zugang zu NAS-Inhalten“? Unter Menü › Rohdaten anzeigen steht, was die "
                        "Box geantwortet hat.",
                        css=("dim-label", "caption"), wrap=True))
        self.content.append(g)

        self.content.append(label(
            "Die Werte stammen aus der Energie- und Systemübersicht der FRITZ!Box (query.lua, "
            "nicht offiziell dokumentiert). Temperaturen bis etwa 75 °C sind für FRITZ!Boxen normal.",
            css=("caption", "dim-label"), wrap=True))
        self.show_content()
