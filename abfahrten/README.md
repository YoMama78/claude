# Abfahrten

GTK4/libadwaita-App für GNOME, die die **nächsten Abfahrten an Berliner Haltestellen** zeigt –
S-Bahn, U-Bahn, Tram, Bus, Fähre und Regionalverkehr, mit Echtzeitdaten. Deine **Favoriten**
stehen auf der Startseite, jeweils mit den nächsten fünf Abfahrten.

![Startseite mit vier Favoriten im Design Gruvbox](screenshots/start.png)

![Designs Hell, Dunkel und Gruvbox](screenshots/designs.png)

Stand: Version 1.1.0 (Beispieldaten aus dem Demo-Modus)

| Haltestelle | Suche |
|---|---|
| ![Alle Abfahrten einer Haltestelle](screenshots/haltestelle.png) | ![Suche nach Haltestellen](screenshots/suche.png) |

![Störungen bei den Favoriten](screenshots/stoerungen.png)

## Funktionen

- **Suche:** Haltestellennamen eintippen, Treffer erscheinen beim Tippen – mit den Verkehrsmitteln,
  die dort halten. Eingabe öffnet den ersten Treffer.
- **Haltestelle:** die nächsten 20 Abfahrten der kommenden 90 Minuten mit Linie (in den
  BVG-Linienfarben), Richtung, Gleis, Abfahrtszeit, „in X min“ und Verspätung (`+3` rot,
  `±0` grün = pünktlich laut Echtzeit). Ausfälle sind durchgestrichen und mit „fällt aus“ markiert,
  Gleiswechsel orange („Gleis 3 (statt 2)“), Störungsmeldungen mit Warnsymbol und Text.
- **Filter:** Verkehrsmittel per Knopf ein- und ausblenden, z. B. nur S-Bahn und Regionalzüge am
  Ostkreuz. Ist die Haltestelle ein Favorit, gilt der Filter auch für ihre Karte auf der Startseite.
- **Favoriten:** Stern in der Suche oder auf der Haltestellen-Seite (Strg+D). Auf der Startseite
  erscheint jede Haltestelle als Karte mit den nächsten fünf Abfahrten (Vorschau zwei Stunden,
  damit es auch nachts reicht). Über das Drei-Punkte-Menü lassen sich Karten nach vorne oder
  hinten schieben oder entfernen (mit „Rückgängig“).
- **Störungen:** Melden die nächsten Abfahrten deiner Favoriten Störungen oder Bauarbeiten,
  erscheint oben auf der Startseite ein Hinweis wie „3 Störungen bei deinen Favoriten“.
  „Anzeigen“ (oder Strg+I) listet jede Meldung einmal mit ausführlichem Text, betroffenen Linien
  und Haltestellen, die meistbetroffene zuerst. Eine Übersicht für das ganze Netz bietet die API
  nicht – die Meldungen stammen aus den Abfahrten der Favoriten und kosten keine zusätzlichen
  Anfragen. Dafür lädt die App je Favorit 15 Abfahrten, zeigt aber nur fünf.
- **Aktuell:** automatisch alle 30 Sekunden neu laden (Menü → Automatisch aktualisieren: 30 s,
  1 min, 2 min oder aus), dazwischen zählen die Minuten live herunter und abgefahrene Züge
  verschwinden. Minimiert lädt die App nichts nach.
- Designs **Hell**, **Dunkel** und **Gruvbox** (Menü → Design) – dieselben Paletten wie FritzInfo,
  die LED-Steuerung, Keep-Notizen und Konverter. Die App-Stile haben Vorrang vor einem eigenen
  `~/.config/gtk-4.0/gtk.css`.

### Tastenkürzel

| Taste | Wirkung |
|---|---|
| Strg+F | Haltestelle suchen |
| Eingabe | ersten Treffer öffnen |
| Strg+R / F5 | aktualisieren |
| Strg+D | Haltestelle zu den Favoriten / entfernen |
| Strg+I | Störungen bei den Favoriten |
| Esc / Alt+← | zurück zur Startseite |
| Strg+Q | beenden |

## Datenquelle

Die Daten kommen von [v6.bvg.transport.rest](https://v6.bvg.transport.rest/), einem freien
Dienst, der die Fahrplanauskunft der BVG als einfache Schnittstelle bereitstellt:

- kein Konto, kein API-Schlüssel
- höchstens **100 Anfragen pro Minute** – die App fragt die Favoriten deshalb nacheinander ab;
  bei acht Favoriten und 30 Sekunden sind das 16 Anfragen pro Minute
- Echtzeitdaten (Verspätungen, Ausfälle, Störungen), soweit die BVG sie liefert
- Störungsmeldungen nur an einzelnen Abfahrten bzw. Fahrten, keine Gesamtliste für das Netz

Der Dienst ist ein Community-Projekt ohne Verfügbarkeitsgarantie. Ist er nicht erreichbar,
zeigt die App eine Meldung an der Karte und versucht es beim nächsten Durchlauf wieder.

Gespeichert wird nur lokal: Favoriten, Filter, Design und Fenstergröße in
`~/.config/abfahrten/settings.json`.

## Installation

```bash
cd ~/Projects/abfahrten
./install.sh
```

Das Skript prüft, ob GTK4, libadwaita und PyGObject vorhanden sind, und installiert sie sonst
(Fedora: `dnf`, Ubuntu/Debian: `apt`). Weitere Pakete braucht die App nicht – sie nutzt nur die
Python-Standardbibliothek. Danach startest du sie über die Aktivitäten-Übersicht oder mit
`abfahrten`.

Entfernen: `./uninstall.sh` (mit `--alles` auch Favoriten und Einstellungen).

## Für Entwickler

```bash
python3 tools/selbsttest.py                      # Auswertung der API-Antworten und Favoriten (ohne Netz)
ABFAHRTEN_DEMO=1 python3 -m abfahrten            # Demo-Modus mit Beispieldaten, ohne Netz
HOME=/tmp/demo xvfb-run -a python3 tools/screenshot.py screenshots gruvbox start
```

```
abfahrten/
├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh
├── data/                Eintrag im Anwendungsmenü
├── screenshots/         Bilder für diese Seite (Demo-Modus)
├── tools/               selbsttest.py, screenshot.py
└── abfahrten/
    ├── api.py           Zugriff auf v6.bvg.transport.rest (urllib), Demo-Daten
    ├── config.py        Version, Einstellungen, Favoriten
    ├── window.py        Startseite, Suche, Haltestellen-Seite, Über-Dialog
    ├── disruptions.py   Störungen der Favoriten sammeln und zusammenfassen
    ├── widgets.py       Linienkästchen, Abfahrtszeile, Favoritenkarte
    ├── styles.py        App-CSS und Linienfarben
    └── theme.py         Designs Hell, Dunkel, Gruvbox
```

## Lizenz

GNU General Public License 3.0 – siehe [`LICENSE`](LICENSE).

Realisiert von Andreas Rohr mit Claude AI.
