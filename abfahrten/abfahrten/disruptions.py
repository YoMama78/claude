"""Störungsübersicht: sammelt die Meldungen aus den Abfahrten der Favoriten und fasst gleiche zusammen.

Die API hat keine netzweite Störungsliste – Meldungen hängen nur an einzelnen Abfahrten.
Deshalb kostet diese Übersicht keine zusätzlichen Anfragen.
"""

from dataclasses import dataclass, field

from .api import PRODUCTS


@dataclass
class Disruption:
    summary: str
    text: str = ""
    lines: list = field(default_factory=list)   # [(linie, verkehrsmittel)] in Netzreihenfolge
    stops: list = field(default_factory=list)   # Haltestellennamen in Favoritenreihenfolge


def _line_key(item):
    name, product = item
    order = list(PRODUCTS).index(product) if product in PRODUCTS else len(PRODUCTS)
    digits = "".join(c for c in name if c.isdigit())
    return (order, int(digits) if digits else 0, name)


def collect(results):
    """results: [(haltestellenname, [Departure, …]), …] → [Disruption, …], wichtigste zuerst."""
    by_summary = {}
    for stop_name, deps in results:
        for dep in deps or []:
            for r in dep.remark_details:
                d = by_summary.get(r["summary"])
                if d is None:
                    d = by_summary[r["summary"]] = Disruption(r["summary"], r.get("text", ""))
                elif not d.text and r.get("text"):
                    d.text = r["text"]
                line = (dep.line, dep.product)
                if line not in d.lines:
                    d.lines.append(line)
                if stop_name not in d.stops:
                    d.stops.append(stop_name)
    out = list(by_summary.values())
    for d in out:
        d.lines.sort(key=_line_key)
    # betrifft mehr Haltestellen/Linien → weiter oben
    out.sort(key=lambda d: (-len(d.stops), -len(d.lines), d.summary))
    return out


def banner_title(count):
    if count == 1:
        return "1 Störung bei deinen Favoriten"
    return f"{count} Störungen bei deinen Favoriten"
