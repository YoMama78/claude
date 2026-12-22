# Changelog – Bildwerkstatt

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.1.0] – 2026-12-22

### Neu
- Größe in Prozent ändern: Knöpfe für 25 %, 50 %, 75 %, 150 %, 200 % und 300 % sowie Felder für Breite und Höhe in Prozent. Pixel- und Prozentwerte rechnen sich gegenseitig um, das Seitenverhältnis bleibt erhalten.

### Geändert
- Breite und Höhe stehen jetzt nebeneinander, eine Zeile für Pixel und eine für Prozent. Das Fenster ist beim Start etwas höher, damit alle Werkzeuge ohne Scrollen sichtbar bleiben.

## [1.0.1] – 2026-12-21

### Behoben
- Freigestellte Motive sind jetzt wirklich ganz deckend. Bisher blieb das Motiv überall ganz leicht durchscheinend (Deckkraft 254 statt 255), weil die Maske beim Umrechnen abgerundet statt gerundet wurde.

## [1.0.0] – 2026-12-21

### Neu
- Bilder zuschneiden (mit der Maus oder pixelgenau), vergrößern, verkleinern, um 90° drehen und spiegeln.
- Feste Seitenverhältnisse beim Zuschneiden: Original, Quadrat, 5:4, 4:3, 3:2 und 16:9, im Quer- oder Hochformat.
- Hintergrund entfernen mit einem KI-Modell, das auf dem eigenen Rechner läuft.
- Rückgängig für die letzten 10 Schritte und Warnung vor dem Verwerfen ungespeicherter Änderungen.
- Speichern als PNG, JPG, WebP und TIFF, dazu AVIF, wenn das installierte Pillow es kann.
- Designs Hell, Dunkel und Gruvbox.
