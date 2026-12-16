#!/usr/bin/env python3
"""Selbsttest ohne Netz: prüft das Auslesen der API-Antworten und die Favoriten-Verwaltung.

Aufruf: python3 tools/selbsttest.py
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from abfahrten import api, disruptions  # noqa: E402
from abfahrten.config import Settings  # noqa: E402

LOCATIONS = [
    {"type": "stop", "id": "900100003", "name": "S+U Alexanderplatz",
     "products": {"suburban": True, "subway": True, "tram": True, "bus": True, "ferry": False,
                  "express": False, "regional": True}},
    {"type": "stop", "id": "900100003", "name": "doppelt"},
    {"type": "location", "id": None, "address": "Alexanderplatz 1"},
]
DEPARTURES = {"departures": [
    {"tripId": "b", "direction": "Hönow", "line": {"name": "U5", "product": "subway"},
     "when": "2026-12-16T22:40:00+01:00", "plannedWhen": "2026-12-16T22:38:00+01:00", "delay": 120,
     "platform": "2", "plannedPlatform": "1", "remarks": [
         {"type": "hint", "text": "Fahrradmitnahme möglich"},
         {"type": "warning", "summary": "Aufzug defekt", "text": "Der Aufzug zu Gleis 2 ist<br/>defekt &amp; gesperrt."}]},
    {"tripId": "a", "direction": "S+U Pankow", "line": {"name": "U2", "product": "subway"},
     "when": None, "plannedWhen": "2026-12-16T22:35:00+01:00", "delay": None, "cancelled": True,
     "platform": None, "plannedPlatform": "1", "remarks": []},
    {"tripId": "c", "direction": "Spandau", "line": {"name": "S3", "product": "suburban"},
     "when": "2026-12-16T22:36:00+01:00", "plannedWhen": "2026-12-16T22:36:00+01:00", "delay": 0},
]}

calls = []


def fake_get(path, params):
    calls.append((path, params))
    return LOCATIONS if path == "/locations" else DEPARTURES


api._get = fake_get
ok = True


def check(cond, msg):
    global ok
    print(("✓ " if cond else "✗ ") + msg)
    ok &= bool(cond)


stops = api.search_stops("alex")
check(len(stops) == 1 and stops[0].products == ["suburban", "subway", "tram", "bus", "regional"],
      "Suche: nur Haltestellen, keine Doppelten, Verkehrsmittel erkannt")
check(calls[-1][1]["addresses"] == "false" and calls[-1][1]["poi"] == "false", "Suche fragt nur Haltestellen ab")

deps = api.departures("900100003", 5, 120, {"subway"})
p = calls[-1][1]
check(p["subway"] == "true" and p["bus"] == "false" and p["duration"] == 120, "Filter nach Verkehrsmitteln wird übergeben")
check([d.line for d in deps] == ["U2", "S3", "U5"], "Abfahrten nach Zeit sortiert (Ausfall nach Planzeit)")
check(deps[0].cancelled and deps[0].when is None, "Ausfall erkannt")
check(deps[2].delay == 120 and deps[2].platform == "2" and deps[2].planned_platform == "1", "Verspätung und Gleiswechsel")
check(deps[2].remarks == ["Aufzug defekt"], "nur Warnungen als Hinweis, keine Allgemeinhinweise")
check(len(api.departures("x", 2, 60)) == 2, "Anzahl wird begrenzt")

check(deps[2].remark_details == [{"summary": "Aufzug defekt", "text": "Der Aufzug zu Gleis 2 ist\ndefekt & gesperrt."}],
      "Meldungstext ohne HTML")

d1 = api.Departure("U5", "subway", "Hönow", None, None, 0, None, None,
                   remark_details=[{"summary": "Bauarbeiten", "text": ""}])
d2 = api.Departure("S3", "suburban", "Erkner", None, None, 0, None, None,
                   remark_details=[{"summary": "Bauarbeiten", "text": "Lange Fassung"},
                                   {"summary": "Aufzug defekt", "text": ""}])
d3 = api.Departure("S3", "suburban", "Spandau", None, None, 0, None, None,
                   remark_details=[{"summary": "Bauarbeiten", "text": ""}])
dis = disruptions.collect([("Alexanderplatz", [d1, d2]), ("Ostkreuz", [d3]), ("Leer", [])])
check([d.summary for d in dis] == ["Bauarbeiten", "Aufzug defekt"], "Störungen zusammengefasst, meistbetroffene zuerst")
check(dis[0].lines == [("S3", "suburban"), ("U5", "subway")] and dis[0].stops == ["Alexanderplatz", "Ostkreuz"],
      "Linien und Haltestellen je Störung ohne Doppelte")
check(dis[0].text == "Lange Fassung", "ausführlicher Text wird übernommen")
check(disruptions.banner_title(1) == "1 Störung bei deinen Favoriten" and disruptions.collect([]) == [],
      "Hinweistext und leere Liste")

s = Settings()
for st in (api.Stop("1", "A"), api.Stop("2", "B"), api.Stop("3", "C")):
    s.add_favorite(st)
s.add_favorite(api.Stop("1", "A"))
check([f["id"] for f in s.favorites()] == ["1", "2", "3"], "Favoriten ohne Doppelte")
s.move_favorite("3", -1)
check([f["id"] for f in s.favorites()] == ["1", "3", "2"], "Favorit verschieben")
s.set_favorite_filter("3", {"bus", "tram"})
check(Settings().favorites()[1]["filter"] == ["bus", "tram"], "Filter wird gespeichert")
s.remove_favorite("1")
check([f["id"] for f in Settings().favorites()] == ["3", "2"], "Favorit entfernen")

print("\nAlles in Ordnung." if ok else "\nFEHLER gefunden.")
sys.exit(0 if ok else 1)
