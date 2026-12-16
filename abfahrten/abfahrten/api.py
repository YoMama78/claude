"""Zugriff auf die BVG-API https://v6.bvg.transport.rest/ (ohne API-Schlüssel, max. 100 Anfragen/Minute).

Nur Standardbibliothek (urllib), damit keine Zusatzpakete nötig sind.
Mit der Umgebungsvariable ABFAHRTEN_DEMO=1 liefert das Modul Beispieldaten (für Tests und Screenshots).
"""

import html
import json
import os
import re
import random
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from .config import APP_NAME, VERSION

BASE_URL = "https://v6.bvg.transport.rest"
TIMEOUT = 12

# Reihenfolge = Reihenfolge der Filterknöpfe
PRODUCTS = {
    "suburban": "S-Bahn",
    "subway": "U-Bahn",
    "tram": "Tram",
    "bus": "Bus",
    "ferry": "Fähre",
    "express": "Fernverkehr",
    "regional": "Regionalverkehr",
}


class ApiError(Exception):
    """Fehler mit verständlicher Meldung für die Oberfläche."""


@dataclass
class Stop:
    id: str
    name: str
    products: list = field(default_factory=list)   # z. B. ["suburban", "bus"]

    def to_dict(self):
        return {"id": self.id, "name": self.name, "products": list(self.products)}

    @classmethod
    def from_dict(cls, d):
        return cls(str(d["id"]), d.get("name", "?"), list(d.get("products", [])))


@dataclass
class Departure:
    line: str
    product: str
    direction: str
    when: datetime | None          # Echtzeit (None, wenn ausgefallen)
    planned: datetime | None       # Fahrplan
    delay: int | None              # Sekunden, None = keine Echtzeitdaten
    platform: str | None
    planned_platform: str | None
    cancelled: bool = False
    remarks: list = field(default_factory=list)    # Warnungen/Störungen (Kurztext)
    remark_details: list = field(default_factory=list)  # [{"summary", "text"}] für die Störungsübersicht
    trip_id: str = ""

    @property
    def time(self):
        return self.when or self.planned


def _ua():
    return f"{APP_NAME}/{VERSION} (Linux-App; github.com/YoMama78/claude)"


def _get(path, params):
    url = f"{BASE_URL}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": _ua(), "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise ApiError("Zu viele Anfragen – die API erlaubt 100 pro Minute. Bitte kurz warten.") from e
        if e.code == 404:
            raise ApiError("Haltestelle nicht gefunden.") from e
        if e.code >= 500:
            raise ApiError(f"Der BVG-Dienst antwortet gerade nicht (Fehler {e.code}).") from e
        raise ApiError(f"Anfrage abgelehnt (Fehler {e.code}).") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ApiError("Keine Verbindung zu v6.bvg.transport.rest – Internet prüfen.") from e
    except ValueError as e:
        raise ApiError("Unerwartete Antwort vom BVG-Dienst.") from e


def _dt(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _products(d):
    return [k for k in PRODUCTS if (d or {}).get(k)]


def clean_text(value):
    """Meldungstexte der BVG enthalten teils HTML (Links, Zeilenumbrüche) – in reinen Text umwandeln."""
    if not value:
        return ""
    value = re.sub(r"(?i)<br\s*/?>", "\n", str(value))
    value = re.sub(r"<[^>]+>", "", value)
    value = html.unescape(value)
    value = re.sub(r"[ \t]+", " ", value)
    return re.sub(r"\n\s*\n+", "\n\n", value).strip()


def search_stops(query, limit=12):
    """Haltestellen zum Suchbegriff (nur Haltestellen, keine Adressen oder Orte)."""
    query = query.strip()
    if not query:
        return []
    if demo_enabled():
        return _demo_search(query)
    data = _get("/locations", {
        "query": query, "results": limit, "stops": "true", "addresses": "false",
        "poi": "false", "fuzzy": "true", "language": "de", "pretty": "false",
    })
    out, seen = [], set()
    for item in data if isinstance(data, list) else []:
        if item.get("type") not in ("stop", "station") or not item.get("id"):
            continue
        if item["id"] in seen:
            continue
        seen.add(item["id"])
        out.append(Stop(str(item["id"]), item.get("name", "?"), _products(item.get("products"))))
    return out


def departures(stop_id, results=5, duration=60, products=None):
    """Nächste Abfahrten. products: Menge erlaubter Verkehrsmittel (None = alle)."""
    if demo_enabled():
        return _demo_departures(stop_id, results, products)
    params = {"results": results, "duration": duration, "remarks": "true",
              "language": "de", "pretty": "false"}
    if products is not None:
        for key in PRODUCTS:
            params[key] = "true" if key in products else "false"
    data = _get(f"/stops/{urllib.parse.quote(str(stop_id))}/departures", params)
    raw = data.get("departures", []) if isinstance(data, dict) else data
    out = []
    for d in raw or []:
        line = d.get("line") or {}
        remarks, details = [], []
        for r in d.get("remarks") or []:
            if r.get("type") not in ("warning", "status"):
                continue
            summary, text = clean_text(r.get("summary")), clean_text(r.get("text"))
            short = summary or text
            if short and short not in remarks:
                remarks.append(short)
                details.append({"summary": short, "text": text if text != short else ""})
        out.append(Departure(
            line=line.get("name") or "?",
            product=line.get("product") or "",
            direction=d.get("direction") or "",
            when=_dt(d.get("when")),
            planned=_dt(d.get("plannedWhen")),
            delay=d.get("delay"),
            platform=d.get("platform"),
            planned_platform=d.get("plannedPlatform"),
            cancelled=bool(d.get("cancelled")),
            remarks=remarks,
            remark_details=details,
            trip_id=d.get("tripId") or "",
        ))
    out.sort(key=lambda x: x.time or datetime.max.replace(tzinfo=timezone.utc))
    return out[:results]


# ---------------------------------------------------------------- Demo-Daten

def demo_enabled():
    return os.environ.get("ABFAHRTEN_DEMO") == "1"


_DEMO_STOPS = [
    Stop("900100003", "S+U Alexanderplatz", ["suburban", "subway", "tram", "bus", "regional"]),
    Stop("900100001", "S+U Friedrichstr.", ["suburban", "subway", "tram", "bus", "regional"]),
    Stop("900003201", "S+U Berlin Hauptbahnhof", ["suburban", "subway", "tram", "bus", "express", "regional"]),
    Stop("900056102", "U Nollendorfplatz", ["subway", "bus"]),
    Stop("900023201", "U Zoologischer Garten", ["suburban", "subway", "bus", "regional"]),
    Stop("900120003", "S Ostkreuz", ["suburban", "bus", "regional"]),
    Stop("900180001", "S Friedrichshagen", ["suburban", "tram", "bus"]),
    Stop("900183520", "Müggelsee/Seebad Friedrichshagen", ["tram", "bus", "ferry"]),
    Stop("900054105", "U Viktoria-Luise-Platz", ["subway", "bus"]),
    Stop("900110001", "S+U Schönhauser Allee", ["suburban", "subway", "tram", "bus"]),
]

_DEMO_LINES = {
    "900100003": [("U2", "subway", "S+U Pankow"), ("U5", "subway", "Hönow"), ("S5", "suburban", "Strausberg Nord"),
                  ("M4", "tram", "Hohenschönhausen, Zingster Str."), ("S7", "suburban", "Potsdam Hauptbahnhof"),
                  ("U8", "subway", "Wittenau"), ("100", "bus", "S+U Zoologischer Garten"),
                  ("RE1", "regional", "Frankfurt (Oder)"), ("S3", "suburban", "Erkner"), ("M48", "bus", "Busseallee")],
    "900056102": [("U4", "subway", "Innsbrucker Platz"), ("U2", "subway", "Ruhleben"), ("U1", "subway", "Uhlandstr."),
                  ("U3", "subway", "Krumme Lanke"), ("M19", "bus", "Grunewald, Roseneck"), ("187", "bus", "Turmstr.")],
    "900120003": [("S3", "suburban", "Spandau"), ("S41", "suburban", "Ringbahn S41"), ("S42", "suburban", "Ringbahn S42"),
                  ("S9", "suburban", "Flughafen BER"), ("S5", "suburban", "Westkreuz"), ("RE7", "regional", "Dessau Hbf"),
                  ("347", "bus", "Tunnelstr."), ("S8", "suburban", "Wildau")],
    "900180001": [("S3", "suburban", "Erkner"), ("60", "tram", "Johannisthal, Haeckelstr."),
                  ("61", "tram", "Rahnsdorf/Waldschänke"), ("161", "bus", "Erkner"), ("S3", "suburban", "Spandau")],
    "900183520": [("F23", "ferry", "Müggelhort"), ("60", "tram", "Altes Wasserwerk"), ("161", "bus", "S Friedrichshagen")],
}


_DEMO_REMARKS = {
    "U2": [{"summary": "Bauarbeiten: Zwischen Gleisdreieck und Wittenbergplatz eingeschränkter Verkehr.",
            "text": "Wegen Bauarbeiten fährt die U2 zwischen Gleisdreieck und Wittenbergplatz nur alle 10 Minuten "
                    "und nur auf einem Gleis. Bitte planen Sie mehr Zeit ein."}],
    "S5": [{"summary": "S5: Ersatzverkehr mit Bussen zwischen Ostkreuz und Lichtenberg",
            "text": "Wegen Bauarbeiten am Gleis fahren zwischen Ostkreuz und Lichtenberg Busse statt Bahnen. "
                    "Die Ersatzhaltestellen sind vor Ort ausgeschildert."}],
    "M4": [{"summary": "Verspätungen wegen hohen Verkehrsaufkommens", "text": ""}],
}


def _demo_search(query):
    q = query.lower()
    hits = [s for s in _DEMO_STOPS if q in s.name.lower()]
    return hits or [s for s in _DEMO_STOPS if any(w in s.name.lower() for w in q.split())]


def _demo_departures(stop_id, results, products):
    rnd = random.Random(f"{stop_id}-{results}")
    lines = _DEMO_LINES.get(stop_id) or _DEMO_LINES["900100003"]
    if products is not None:
        lines = [x for x in lines if x[1] in products] or []
    now = datetime.now().astimezone().replace(second=0, microsecond=0)
    out, t = [], 0
    for i in range(results):
        if not lines:
            break
        name, prod, direction = lines[i % len(lines)]
        t += rnd.choice((1, 2, 2, 3, 4, 5))
        planned = now + timedelta(minutes=t)
        delay = rnd.choice((0, 0, 0, 60, 120, 0, 300, None))
        cancelled = (stop_id == "900100003" and i == 4) or (stop_id == "900120003" and i == 6)
        details = [dict(r) for r in _DEMO_REMARKS.get(name, [])]
        remarks = [r["summary"] for r in details]
        plat = None if prod in ("bus", "tram", "ferry") else str(rnd.choice((1, 2, 3, 4)))
        out.append(Departure(
            line=name, product=prod, direction=direction,
            when=None if cancelled else (planned + timedelta(seconds=delay or 0)),
            planned=planned, delay=None if cancelled else delay,
            platform=None if cancelled else plat, planned_platform=plat,
            cancelled=cancelled, remarks=remarks, remark_details=details, trip_id=f"demo-{stop_id}-{i}",
        ))
    out.sort(key=lambda x: x.time)
    return out
