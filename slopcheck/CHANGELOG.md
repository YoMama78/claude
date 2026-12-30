# Changelog – SlopCheck

Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.0.0] – 2026-12-30

### Neu
- Prüft Bilder auf Content Credentials (C2PA) und auf Spuren von KI-Generatoren in den Metadaten.
- Zwei Erkennungsmodelle schätzen anhand des Bildinhalts; nur wenn beide mindestens 90 % melden, erscheint
  „Modell schätzt: eher KI“. Das Ergebnis selbst ändert sich dadurch nicht.
- Drei Ergebnisse: „Hinweise auf KI“, „Herkunft belegt“, „Nicht feststellbar“, jeweils mit den Fundstellen.
- Alles lokal; Designs Hell, Dunkel und Gruvbox.
