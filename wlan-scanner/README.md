# WLAN-Scanner

GTK4/libadwaita-App für GNOME, die **alle Funknetze in Reichweite** zeigt – mit Signalstärke in dBm,
Kanal, Kanalbreite, Verschlüsselung, WLAN-Standard und Hersteller. Dazu die **Kanalbelegung** im
2,4-, 5- und 6-GHz-Band, ein **Signalverlauf** über die letzten Minuten und eine Anzeige zum
**Verfolgen** einzelner Netze. Vorbild war [Sparrow-wifi](https://github.com/ghostop14/sparrow-wifi).

![Netzliste mit Details im Design Gruvbox](screenshots/netzwerke.png)

![Designs Hell, Dunkel und Gruvbox](screenshots/designs.png)

Stand: Version 1.1.0 (erfundene Netze aus dem Demo-Modus)

| Kanäle | Signalverlauf | Verfolgen |
|---|---|---|
| ![Kanalbelegung und Kanalempfehlung](screenshots/kanaele.png) | ![Signalverlauf aller Netze](screenshots/verlauf.png) | ![Ein Netz verfolgen](screenshots/verfolgen.png) |

## Funktionen

- **Netzliste:** Name (SSID, verborgene Netze kursiv), BSSID, Hersteller, Band, Kanal, Kanalbreite,
  Signal als Balken und in dBm, Sicherheit, WLAN-Standard (Wi-Fi 4 bis 7, 6E), verbundene Geräte,
  zuletzt und zuerst gesehen. Jede Spalte lässt sich sortieren, verschieben und in der Breite
  ändern – Breiten und Reihenfolge merkt sich die App (Menü → Spalten zurücksetzen stellt den
  Ausgangszustand wieder her). Das Netz, mit dem du verbunden bist, trägt ein WLAN-Symbol; offene, WEP- und reine
  WPA/TKIP-Netze stehen rot da. Netze, die über eine Minute nicht mehr gesehen wurden, werden blass.
- **Details** zum ausgewählten Netz: Signal mit Qualität und kleinem Verlauf, Frequenz und
  Mittenkanal bei 40/80/160 MHz, DFS-Kennzeichnung, Max. Datenrate, Land, Minimum/Maximum/
  Durchschnitt, Anmeldung (PSK, SAE, 802.1X), Verschlüsselung (CCMP, TKIP, GCMP), geschützte
  Management-Frames, WPS mit Gerätename (z. B. „FRITZ!Box 7590 (AVM)“), Anzahl verbundener
  Geräte und Kanalauslastung (wenn der Router „BSS Load“ sendet), Beacon-Intervall. Werte lassen
  sich markieren und kopieren, die BSSID per Knopf.
- **Kanäle:** Belegung je Band wie ein Spektrum – jedes Netz als Fläche über seiner vollen
  Kanalbreite, Höhe = Signalstärke, der DFS-Bereich im 5-GHz-Band ist markiert. Ein Klick auf eine
  Fläche wählt das Netz aus. Darüber drei Karten: dein verbundenes Netz mit der Zahl fremder Netze
  auf demselben Kanal, der am wenigsten gestörte Kanal im 2,4-GHz-Band (1, 6 oder 11) und der
  beste 80-MHz-Bereich im 5-GHz-Band (36–144, bei fast gleicher Störung lieber ohne DFS). Netze
  deines eigenen Routers (gleiche SSID oder gleiche BSSID bis aufs letzte Byte) zählen dabei nicht
  als Störer.
- **Signalverlauf:** alle Netze als Linien über 2, 5, 10 oder 30 Minuten, das ausgewählte
  hervorgehoben, Namen und aktueller Wert am rechten Rand.
- **Verfolgen** (Strg+T oder Doppelklick): große Anzeige mit dBm, Qualität, Tendenz („wird
  stärker“) und Verlauf der letzten zwei Minuten – zum Finden des besten Platzes für Router oder
  Repeater oder eines unbekannten Senders.
- **Suche und Filter:** Suche über Name, BSSID, Hersteller, Gerätename, Sicherheit und Kanal;
  Bänder 2,4 / 5 / 6 GHz einzeln ein- und ausblenden. Die Filter gelten auch für die Diagramme.
- **Scan-Intervall** 5, 10, 30 oder 60 Sekunden, anhalten mit Strg+P. **Schnellscan** (Tacho-Knopf
  oben rechts): nach einmaliger Freigabe mit deinem Passwort löst ein kleiner Root-Helfer alle
  2 Sekunden einen Scan aus – praktisch beim Verfolgen. Er endet, sobald du ihn ausschaltest oder
  die App schließt.
- **Speichern** als CSV (Semikolon, öffnet direkt in LibreOffice/Excel) oder JSON (mit allen
  Messwerten des Verlaufs).
- Designs **Hell**, **Dunkel** und **Gruvbox** (Menü → Design) – dieselben Paletten wie FritzInfo,
  die LED-Steuerung, Keep-Notizen, Konverter und Abfahrten. Die App-Stile haben Vorrang vor einem
  eigenen `~/.config/gtk-4.0/gtk.css`.

### Tastenkürzel

| Taste | Wirkung |
|---|---|
| Strg+R / F5 | jetzt scannen |
| Strg+P | scannen anhalten / fortsetzen |
| Strg+F | suchen |
| Strg+1 / 2 / 3 | Netzwerke / Kanäle / Signalverlauf |
| Strg+T / Doppelklick | ausgewähltes Netz verfolgen |
| Strg+E | als CSV speichern |
| Strg+L | Liste leeren |
| Strg+Q | beenden |

## So wird gescannt

Ohne Root-Rechte, mit zwei Quellen, deren Ergebnisse die App je BSSID zusammenführt:

| Quelle | liefert |
|---|---|
| **NetworkManager** (`nmcli device wifi list --rescan yes`) | stößt den Scan an, Sicherheit, Max. Datenrate, Kanalbreite (bei neueren NetworkManager-Versionen), verbundenes Netz |
| **iw** (`iw dev <wlan> scan dump`) | liest den Scan-Speicher des Kernels: echte dBm, Kanalbreite und Mitte (HT/VHT/HE), WLAN-Standard, BSS Load, Land, Beacon-Intervall, PMF, WPS-Gerätename |

Fehlt `iw`, rechnet die App die Prozentwerte von NetworkManager in dBm um (−100 dBm = 0 %,
−40 dBm = 100 %) und markiert sie mit „≈“; WLAN-Standard und Auslastung fehlen dann.
NetworkManager lässt nicht beliebig oft neu scannen – für schnellere Messwerte gibt es den
Schnellscan (`pkexec /bin/sh -c 'iw dev <wlan> scan trigger'` in einer Schleife).

Den Hersteller ermittelt die App aus den ersten drei Bytes der BSSID mit der IEEE-Liste
(`/usr/share/hwdata/oui.txt` aus `hwdata` bzw. `/usr/share/ieee-data/oui.txt`). Viele Router
verwenden für Gäste- oder Zusatznetze „lokale“ Adressen – dort steht „Lokale Adresse“, und der
WPS-Gerätename verrät oft mehr.

Nicht übernommen aus Sparrow-wifi: Bluetooth, GPS/Karten, Spektrumanalysatoren (HackRF, Ubertooth)
und der Fernzugriff über einen Agenten.

Gespeichert wird nur lokal: Design, Intervall, Filter, Spaltenbreiten und -reihenfolge sowie
Fenstergröße in
`~/.config/wlan-scanner/settings.json`. Scans landen nur auf der Platte, wenn du sie speicherst.

## Installation

```bash
cd ~/Projects/wlan-scanner
./install.sh
```

Das Skript prüft GTK4, libadwaita und PyGObject sowie `iw` und die Herstellerliste und installiert
Fehlendes nach (Fedora: `dnf install iw hwdata`, Ubuntu/Debian: `apt install iw ieee-data`).
NetworkManager ist auf Fedora und Ubuntu ohnehin dabei. Danach startest du die App über die
Aktivitäten-Übersicht oder mit `wlan-scanner`.

Entfernen: `./uninstall.sh` (mit `--alles` auch die Einstellungen).

## Für Entwickler

```bash
python3 tools/selbsttest.py                         # Parser für nmcli/iw, Kanäle, Sammlung, CSV (ohne WLAN)
WLANSCANNER_DEMO=1 python3 -m wlanscanner           # Demo-Modus mit erfundenen Netzen
HOME=/tmp/demo xvfb-run -a python3 tools/screenshot.py screenshots gruvbox netzwerke
python3 tools/designs.py hell.png dunkel.png gruvbox.png screenshots/designs.png
```

```
wlan-scanner/
├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh
├── data/                Eintrag im Anwendungsmenü
├── screenshots/         Bilder für diese Seite (Demo-Modus)
├── tools/               selbsttest.py, screenshot.py, designs.py
└── wlanscanner/
    ├── wifi.py          Netz-Datensatz, Parser für nmcli und iw, Kanäle, Sicherheit, Hersteller
    ├── scanner.py       Scans im Hintergrund, Schnellscan, Sammlung mit Verlauf, Demo-Daten
    ├── window.py        Hauptfenster: Tabelle, Details, Kanalempfehlung, Über-Dialog
    ├── charts.py        Kanalbelegung, Signalverlauf, Anzeige zum Verfolgen (Cairo)
    ├── hunt.py          Dialog „Verfolgen“
    ├── export.py        CSV-Export
    ├── widgets.py       Farbpunkt und Signalbalken
    ├── config.py        Version, Einstellungen
    ├── styles.py        App-CSS
    └── theme.py         Designs Hell, Dunkel, Gruvbox und Netzfarben
```

## Lizenz

GNU General Public License 3.0 – siehe [`LICENSE`](LICENSE).

Realisiert von Andreas Rohr mit Claude AI.
