"""Reiter „Verbrauch“: Onlinezähler und Datenvolumen der laufenden Verbindung."""

from gi.repository import Adw, GLib, Gtk

from ..util import fmt_bytes, fmt_online, fmt_rate
from ..widgets import (Page, BarChart, clear_box, group, info_row, label, legend,
                       stat_tile, table, tile_row, DOWN_COLOR, UP_COLOR)


def _gb_axis(v):
    return fmt_bytes(v) if v else "0"


class UsagePage(Page):
    def __init__(self):
        super().__init__(error_icon="fritz-usage-symbolic")
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        self.content.append(self.body)

        self.r_rx = info_row("Empfangen", "–", icon="go-down-symbolic")
        self.r_tx = info_row("Gesendet", "–", icon="go-up-symbolic")
        self.r_sum = info_row("Gesamt", "–")
        self.r_rate = info_row("Aktueller Durchsatz", "–")
        self.content.append(group(
            "Aktuelle Internetverbindung",
            description="Datenvolumen seit dem letzten Verbindungsaufbau, live aktualisiert",
            rows=[self.r_rx, self.r_tx, self.r_sum, self.r_rate]))
        self.content.append(label(
            "Die Werte stammen aus dem Onlinezähler der FRITZ!Box und können von den "
            "Abrechnungsdaten deines Anbieters abweichen.", css=("caption", "dim-label"), wrap=True))

    def update(self, usage):
        self._error_shown = False
        clear_box(self.body)
        periods = usage.get("periods") or []
        if not periods:
            self.body.append(label(
                "Der Onlinezähler lieferte keine Daten. Ist er unter Internet › Online-Monitor › "
                "Onlinezähler aktiviert?", css="dim-label", wrap=True))
            self.show_content()
            return
        by_key = {p["key"]: p for p in periods}
        tiles = []
        for key, cap in (("Today", "Heute"), ("ThisMonth", "Aktueller Monat"),
                         ("LastMonth", "Vormonat")):
            p = by_key.get(key)
            if p:
                tiles.append(stat_tile(cap, fmt_bytes(p["rx"] + p["tx"]), icon="fritz-usage-symbolic"))
        if tiles:
            self.body.append(tile_row(tiles, 1, 3))

        chart = BarChart(height=220, value_fmt=fmt_bytes, axis_fmt=_gb_axis)
        chart.set_data([p["label"] for p in periods],
                       [("Empfangen", [p["rx"] for p in periods], DOWN_COLOR),
                        ("Gesendet", [p["tx"] for p in periods], UP_COLOR)])
        g = group("Onlinezähler", suffix=legend([("Empfangen", DOWN_COLOR), ("Gesendet", UP_COLOR)]))
        card = Gtk.Box(css_classes=["card"])
        inner = Gtk.Box(margin_top=10, margin_bottom=8, margin_start=6, margin_end=12, hexpand=True)
        inner.append(chart)
        card.append(inner)
        g.add(card)
        g.add(Gtk.Box(height_request=12))

        has_online = any(p.get("online") not in (None, "") for p in periods)
        has_conn = any(p.get("connections") is not None for p in periods)
        cols = [("Zeitraum", 0.0), ("Empfangen", 1.0), ("Gesendet", 1.0), ("Gesamt", 1.0)]
        if has_online:
            cols.append(("Onlinezeit", 1.0))
        if has_conn:
            cols.append(("Verbindungen", 1.0))
        rows = []
        for p in periods:
            r = [p["label"], fmt_bytes(p["rx"]), fmt_bytes(p["tx"]), (fmt_bytes(p["rx"] + p["tx"]), "heading")]
            if has_online:
                r.append(fmt_online(p.get("online")))
            if has_conn:
                r.append("–" if p.get("connections") is None else str(p["connections"]))
            rows.append(r)
        g.add(table(cols, rows))
        self.body.append(g)
        self.show_content()

    def show_error(self, err):
        """Fehler des Onlinezählers nur im oberen Bereich zeigen – das Live-Datenvolumen
        der laufenden Verbindung kommt über TR-064 und bleibt sichtbar."""
        if self.loaded and self.body.get_first_child() and not getattr(self, "_error_shown", False):
            super().show_error(err)
            return
        clear_box(self.body)
        self._error_shown = True
        st = Adw.StatusPage(icon_name="fritz-usage-symbolic", title="Onlinezähler nicht verfügbar",
                            description=GLib.markup_escape_text(str(err)))
        st.add_css_class("compact")
        btn = Gtk.Button(label="Erneut versuchen", halign=Gtk.Align.CENTER)
        btn.add_css_class("pill")
        btn.add_css_class("suggested-action")
        btn.connect("clicked", lambda *_: self.on_retry and self.on_retry())
        st.set_child(btn)
        self.body.append(st)
        self.show_content()

    def push_rates(self, r):
        rx, tx = r.get("rx_total"), r.get("tx_total")
        _set(self.r_rx, fmt_bytes(rx))
        _set(self.r_tx, fmt_bytes(tx))
        _set(self.r_sum, fmt_bytes((rx or 0) + (tx or 0)))
        _set(self.r_rate, f"↓ {fmt_rate(r.get('rx_rate'))}   ↑ {fmt_rate(r.get('tx_rate'))}")


def _set(row, text):
    row.value_label.set_label(text)
