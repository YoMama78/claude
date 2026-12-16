# Changelog – Abfahrten

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.1.0] – 2026-12-16

### Neu
- Störungsübersicht: Melden die nächsten Abfahrten deiner Favoriten Störungen oder Bauarbeiten, erscheint oben auf der Startseite ein Hinweis wie „3 Störungen bei deinen Favoriten“. „Anzeigen“ (oder Menü → Störungen bei Favoriten, Strg+I) listet jede Meldung einmal – mit ausführlichem Text, betroffenen Linien und Haltestellen. Die API hat keine netzweite Störungsliste; die Meldungen kommen aus den Abfahrten, die ohnehin geladen werden, und kosten keine zusätzlichen Anfragen.

### Geändert
- Für Favoriten werden je Haltestelle 15 statt 5 Abfahrten geladen (angezeigt bleiben 5), damit mehr Störungsmeldungen erfasst werden – bei gleicher Zahl an Anfragen.
- Meldungstexte der BVG werden von HTML-Resten (Zeilenumbrüche, Links, `&amp;`) befreit.

## [1.0.1] – 2026-12-16

### Behoben
- Filterknöpfe auf der Haltestellen-Seite: Die Kästchen für U-Bahn, Tram, Bus und RE ragten mit ihren eckigen Ecken über den runden Rand des Knopfs. In den Filterknöpfen sind sie jetzt rund wie der Knopf selbst (eigene CSS-Regel mit höherer Priorität als die Linienform).

## [1.0.0] – 2026-12-16

### Neu
- Erste Version: nächste Abfahrten an Berliner Haltestellen über v6.bvg.transport.rest (ohne Anmeldung).
- Haltestellensuche beim Tippen, mit den Verkehrsmitteln je Haltestelle; Eingabe öffnet den ersten Treffer.
- Haltestellen-Seite mit den nächsten 20 Abfahrten: Linie in BVG-Farben, Richtung, Gleis, Uhrzeit, „in X min“, Verspätung, Ausfälle, Gleiswechsel und Störungsmeldungen.
- Filter nach Verkehrsmitteln; bei Favoriten gilt er auch für die Karte auf der Startseite.
- Favoriten als Karten auf der Startseite mit je fünf Abfahrten, verschieben und entfernen (mit Rückgängig).
- Automatisches Aktualisieren (30 s, 1 min, 2 min oder aus); Minuten zählen dazwischen live herunter. Favoriten werden nacheinander abgefragt, um das Limit von 100 Anfragen pro Minute zu schonen.
- Designs Hell, Dunkel und Gruvbox, robuste App-Stile gegen ein eigenes `gtk.css`, Über-Dialog, Tastenkürzel.
- Demo-Modus (`ABFAHRTEN_DEMO=1`) und Selbsttest ohne Netz.
