"""„Verfolgen“: ein einzelnes Netz anpeilen – große Anzeige, Tendenz und kurzer Verlauf."""

from gi.repository import Adw, Gtk

from . import wifi
from .charts import Gauge, HistoryChart


class HuntDialog(Adw.Dialog):
    def __init__(self, win, bssid):
        super().__init__(title="Verfolgen", content_width=560, content_height=720)
        self.win = win
        self.bssid = bssid
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin_start=18, margin_end=18,
                      margin_top=6, margin_bottom=18)
        self.name = Gtk.Label(css_classes=["title-2"], wrap=True, justify=Gtk.Justification.CENTER)
        self.sub = Gtk.Label(css_classes=["dim-label"])
        box.append(self.name)
        box.append(self.sub)
        self.gauge = Gauge()
        box.append(self.gauge)
        self.trend = Gtk.Label(css_classes=["title-4"])
        box.append(self.trend)
        self.stats = Gtk.Label(css_classes=["dim-label", "hunt-stats"])
        box.append(self.stats)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card", "chart-card"])
        self.chart = HistoryChart(lambda: (list(win.store.records.values()), bssid), lambda: 2, height=150,
                                  only=bssid, labels=False)
        card.append(self.chart)
        box.append(card)
        self.fast_hint = Gtk.Box(spacing=8, halign=Gtk.Align.CENTER)
        self.fast_hint.append(Gtk.Label(label="Schnellere Messwerte:", css_classes=["dim-label"]))
        self.fast_hint.append(Gtk.Button(label="Schnellscan einschalten", action_name="win.fast", css_classes=["pill"]))
        box.append(self.fast_hint)
        tip = Gtk.Label(label="Mit dem Laptop langsam durch die Räume gehen: Je näher du dem Sender kommst, "
                              "desto weiter wandert die Anzeige nach rechts.",
                        wrap=True, justify=Gtk.Justification.CENTER, css_classes=["dim-label", "caption"])
        box.append(tip)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, propagate_natural_height=True)
        sc.set_child(box)
        tv.set_content(sc)
        self.set_child(tv)
        self.refresh()

    def refresh(self):
        rec = self.win.store.records.get(self.bssid)
        if rec is None:
            self.name.set_label("Netz nicht mehr in der Liste")
            self.gauge.set_value(None)
            return
        n = rec.net
        self.name.set_label(n.name)
        self.sub.set_label(f"{n.bssid.upper()} · Kanal {n.channel} · {wifi.BANDS.get(n.band, '')}")
        gone = rec.age() > 30
        self.gauge.set_value(None if gone else n.signal)
        vals = [s for _t, s in list(rec.history)[-6:]]
        if gone:
            self.trend.set_label("Kein Signal mehr empfangen")
        elif len(vals) >= 3:
            prev = sum(vals[:-1]) / (len(vals) - 1)
            d = vals[-1] - prev
            self.trend.set_label("↑ wird stärker" if d >= 2 else ("↓ wird schwächer" if d <= -2 else "→ gleichbleibend"))
        else:
            self.trend.set_label("Messe …")
        self.stats.set_label(f"Min {rec.min:.0f}  ·  Max {rec.max:.0f}  ·  Ø {rec.avg:.0f} dBm  ·  {rec.count} Messungen"
                             .replace("-", "−"))
        self.fast_hint.set_visible(not self.win.root.running and self.win.fast_action.get_enabled())
        self.chart.queue_draw()

    def tick(self):
        self.chart.queue_draw()

    def redraw(self):
        self.gauge.queue_draw()
        self.chart.queue_draw()

