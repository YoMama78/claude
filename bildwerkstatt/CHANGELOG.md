# Changelog – Bildwerkstatt

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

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
