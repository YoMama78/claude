# Changelog – Bildwerkstatt

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [1.3.1] – 2026-12-24

### Geändert
- Neues App-Icon: Das Foto sitzt jetzt zwischen Zuschneidemarken, dazu ein orangefarbener Funke für das Hochskalieren mit KI.

## [1.3.0] – 2026-12-23

### Neu
- Hintergrund unscharf stellen: Der neue Knopf „Unscharf stellen“ im Abschnitt „Hintergrund“ lässt das Motiv scharf und zeichnet alles andere weich, wie bei einem Porträtfoto. Wie stark, legt der Regler „Unschärfe“ von 1 bis 10 fest; die Wirkung wächst mit der Bildgröße mit. Um das Motiv herum entsteht kein farbiger Schein, weil nur der Hintergrund verwischt wird. Das Ergebnis bleibt ohne Transparenz und lässt sich deshalb auch als JPG speichern.
- Wer mehrere Stärken ausprobiert (Rückgängig, Regler verschieben, noch einmal), wartet nur beim ersten Mal auf die Motiverkennung; die App merkt sich das Ergebnis für das Bild.

### Geändert
- Der Abschnitt „Hintergrund“ hat jetzt die Knöpfe „Entfernen“ und „Unscharf stellen“ nebeneinander und darüber den Regler.
- Das Fenster ist beim Start etwas höher (1100 statt 1040 Pixel), damit alle Werkzeuge weiter ohne Scrollen sichtbar sind.

## [1.2.0] – 2026-12-22

### Neu
- Hochskalieren mit KI: Im Abschnitt „Größe“ vergrößern die Knöpfe „2-fach“ und „4-fach“ das Bild mit Real-ESRGAN und schärfen es dabei. Kanten, Schrift und Blätter werden klarer, JPEG-Klötzchen verschwinden. Gesichter wirken dabei oft etwas glatt. Es rechnet auf der Grafikkarte (Vulkan) und funktioniert für Bilder bis 6 Megapixel. Transparenz bleibt erhalten.
- `install.sh` richtet das Hochskalieren mit ein (einmalig etwa 45 MB Download, davon bleiben etwa 43 MB). `uninstall.sh` entfernt es wieder.

### Geändert
- Das Fenster ist beim Start etwas höher (1040 statt 990 Pixel), damit alle Werkzeuge weiter ohne Scrollen sichtbar sind.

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
