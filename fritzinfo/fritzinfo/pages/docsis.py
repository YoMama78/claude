"""Reiter „DOCSIS“: Kanäle, Pegel, Signalqualität und Fehlerzähler."""

from gi.repository import Gtk

from ..util import (de_num, q_ds_power, q_us_power, q_mse, q_mer, q_errors, worst,
                    QUALITY_TEXT)
from ..widgets import (Page, BarChart, clear_box, group, legend, stat_tile, table,
                       tile_row, label, QUALITY_RGB)


def _n(v, digits=1):
    return "–" if v is None else de_num(v, digits)


def _int(v):
    return "–" if v is None else f"{v:,}".replace(",", ".")


def _freq(c):
    f = c.get("freq")
    if f in (None, ""):
        return "–"
    fm = c.get("freq_mhz")
    if isinstance(f, str) and "-" in f:
        return f.replace(".", ",").replace(" - ", "–") + " MHz"
    return f"{de_num(fm, 1 if (fm < 100 or fm % 1) else 0)} MHz" if fm is not None else str(f)


DS_COLUMNS = [
    # Schlüssel, Titel, Ausrichtung, Formatierung, Bewertung
    ("id", "Kanal", 0.0, str, None),
    ("freq", "Frequenz", 1.0, None, None),
    ("modulation", "Modulation", 0.0, str, None),
    ("power", "Pegel (dBmV)", 1.0, _n, q_ds_power),
    ("mse", "MSE (dB)", 1.0, _n, q_mse),
    ("mer", "MER (dB)", 1.0, _n, q_mer),
    ("latency", "Latenz (ms)", 1.0, lambda v: _n(v, 2), None),
    ("plc", "PLC", 1.0, str, None),
    ("fft", "FFT", 0.0, str, None),
    ("corr", "Korr. Fehler", 1.0, _int, None),
    ("noncorr", "Nicht korr. Fehler", 1.0, _int, q_errors),
]
US_COLUMNS = [
    ("id", "Kanal", 0.0, str, None),
    ("freq", "Frequenz", 1.0, None, None),
    ("modulation", "Modulation", 0.0, str, None),
    ("multiplex", "Multiplex", 0.0, str, None),
    ("fft", "FFT", 0.0, str, None),
    ("power", "Pegel (dBmV)", 1.0, _n, q_us_power),
]


def channel_table(channels, columns):
    cols = [c for c in columns
            if c[0] in ("id", "freq") or any(ch.get(c[0]) not in (None, "") for ch in channels)]
    rows = []
    for ch in channels:
        row = []
        for key, _t, _a, fmt, qual in cols:
            if key == "freq":
                row.append(_freq(ch))
                continue
            v = ch.get(key)
            text = "–" if v in (None, "") else (fmt(v) if fmt else str(v))
            row.append((text, qual(v) if (qual and v is not None) else None))
        rows.append(row)
    return table([(t, a) for _k, t, a, _f, _q in cols], rows)


class DocsisPage(Page):
    def __init__(self):
        super().__init__(error_icon="fritz-docsis-symbolic", max_width=1250)
        self.on_quality = None

    def update(self, d):
        clear_box(self.content)
        ds, us = d["ds"], d["us"]
        if not ds and not us:
            self.content.append(label(
                "Die FRITZ!Box hat keine DOCSIS-Kanaldaten geliefert. Das ist normal, wenn "
                "es kein Kabelmodell ist oder das Modem gerade synchronisiert.",
                css="dim-label", wrap=True))
            self.show_content()
            return

        dsp = [c["power"] for c in ds if c.get("power") is not None]
        usp = [c["power"] for c in us if c.get("power") is not None]
        corr = sum(c.get("corr") or 0 for c in ds)
        nonc = sum(c.get("noncorr") or 0 for c in ds)
        snr = [q_mse(c["mse"]) for c in ds if c.get("mse") is not None]
        snr += [q_mer(c["mer"]) for c in ds if c.get("mer") is not None]
        q_dsp = worst(*(q_ds_power(p) for p in dsp))
        q_usp = worst(*(q_us_power(p) for p in usp))
        overall = worst(q_dsp, q_usp, q_errors(nonc), *snr)
        if self.on_quality:
            self.on_quality(overall)

        tiles = [
            stat_tile("Gesamtbewertung", QUALITY_TEXT.get(overall, "–"), css=overall),
            stat_tile("Downstream-Kanäle", str(len(ds)), icon="go-down-symbolic"),
            stat_tile("Upstream-Kanäle", str(len(us)), icon="go-up-symbolic"),
            stat_tile("Downstream-Pegel",
                      f"{_n(min(dsp))} … {_n(max(dsp))} dBmV" if dsp else "–", css=q_dsp),
            stat_tile("Upstream-Pegel",
                      f"{_n(min(usp))} … {_n(max(usp))} dBmV" if usp else "–", css=q_usp),
            stat_tile("Korrigierbare Fehler", _int(corr)),
            stat_tile("Nicht korrigierbare Fehler", _int(nonc), css=q_errors(nonc)),
            stat_tile("Signal-Rausch-Abstand", QUALITY_TEXT.get(worst(*snr), "–") if snr else "–",
                      css=worst(*snr) if snr else None),
        ]
        overview = group("Übersicht")
        overview.add(tile_row(tiles, 2, 4))
        self.content.append(overview)

        leg = legend([("Gut", QUALITY_RGB["success"]), ("Grenzwertig", QUALITY_RGB["warning"]),
                      ("Außerhalb", QUALITY_RGB["error"])])
        if dsp:
            chs = [c for c in ds if c.get("power") is not None]
            chart = BarChart(height=210, value_fmt=lambda v: _n(v),
                             axis_fmt=lambda v: f"{_n(v, 0)}", show_values=False)
            chart.set_data([c.get("id") for c in chs],
                           [("Pegel", [c["power"] for c in chs], (0.5, 0.5, 0.5))],
                           bar_colors=[QUALITY_RGB[q_ds_power(c["power"])] for c in chs],
                           refs=[(-7, QUALITY_RGB["warning"]), (15, QUALITY_RGB["warning"])],
                           vrange=(-10, 20))
            self.content.append(self._chart_group(
                "Downstream-Pegel je Kanal (dBmV)", "Richtwert etwa −7 bis +15 dBmV", chart, leg))
        if usp:
            chs = [c for c in us if c.get("power") is not None]
            chart = BarChart(height=170, value_fmt=lambda v: _n(v),
                             axis_fmt=lambda v: f"{_n(v, 0)}", show_values=True)
            chart.set_data([c.get("id") for c in chs],
                           [("Pegel", [c["power"] for c in chs], (0.5, 0.5, 0.5))],
                           bar_colors=[QUALITY_RGB[q_us_power(c["power"])] for c in chs],
                           refs=[(35, QUALITY_RGB["warning"]), (51, QUALITY_RGB["warning"])],
                           vrange=(30, 55))
            self.content.append(self._chart_group(
                "Upstream-Pegel je Kanal (dBmV)", "Richtwert etwa 35 bis 51 dBmV", chart, None))

        for chans, cols, title in (
            ([c for c in ds if c["version"] == "3.0"], DS_COLUMNS, "Downstream DOCSIS 3.0"),
            ([c for c in ds if c["version"] == "3.1"], DS_COLUMNS, "Downstream DOCSIS 3.1 (OFDM)"),
            ([c for c in us if c["version"] == "3.0"], US_COLUMNS, "Upstream DOCSIS 3.0"),
            ([c for c in us if c["version"] == "3.1"], US_COLUMNS, "Upstream DOCSIS 3.1 (OFDMA)"),
        ):
            if chans:
                g = group(f"{title} – {len(chans)} " + ("Kanal" if len(chans) == 1 else "Kanäle"))
                g.add(channel_table(chans, cols))
                self.content.append(g)

        self.content.append(label(
            "Farben zeigen übliche Richtwerte für Kabelanschlüsse (Downstream-Pegel −7 … +15 dBmV, "
            "Upstream-Pegel 35 … 51 dBmV, MSE ≤ −33 dB, MER ≥ 35 dB). Sie dienen der Orientierung; "
            "verbindlich sind die Messungen deines Netzbetreibers. Fehlerzähler laufen seit der "
            "letzten Synchronisierung auf.", css=("caption", "dim-label"), wrap=True))
        self.show_content()

    @staticmethod
    def _chart_group(title, desc, chart, leg):
        g = group(title, description=desc, suffix=leg)
        card = Gtk.Box(css_classes=["card"])
        inner = Gtk.Box(margin_top=10, margin_bottom=8, margin_start=6, margin_end=12, hexpand=True)
        inner.append(chart)
        card.append(inner)
        g.add(card)
        return g
