# Bildwerkstatt

GTK4/libadwaita-App für GNOME, mit der du Bilder **vergrößerst, verkleinerst, zuschneidest, drehst und spiegelst** und ihren
**Hintergrund entfernst oder unscharf stellst**. Alles läuft auf deinem Rechner, kein Bild wird hochgeladen.

![Zuschneiden im Design Gruvbox](screenshots/zuschneiden.png)

![Hintergrund entfernt](screenshots/freigestellt.png)

![Hintergrund unscharf gestellt](screenshots/unscharf.png)

![Designs Hell, Dunkel und Gruvbox](screenshots/designs.png)

Stand: Version 1.3.1 (Beispielfoto: Rachel Michetti, CC0, aus scikit-image)

## Funktionen

- **Zuschneiden:** Rahmen im Bild aufziehen, an Griffen und Kanten anpassen, verschieben oder pixelgenau eingeben;
  Esc entfernt den Rahmen. Feste Seitenverhältnisse: Original, Quadrat, 5:4, 4:3, 3:2 und 16:9, im Quer- oder Hochformat.
- **Größe ändern:** Breite oder Höhe in Pixeln oder Prozent eingeben oder einen der Knöpfe 25 %, 50 %, 75 %, 150 %,
  200 % und 300 % drücken; das Seitenverhältnis bleibt erhalten (bis 100 Megapixel). Beim
  Vergrößern kommen keine neuen Details dazu, das Bild wird weicher.
- **Hochskalieren mit KI:** Die Knöpfe „2-fach“ und „4-fach“ vergrößern mit Real-ESRGAN und schärfen dabei. Kanten,
  Schrift und Blätter werden klarer, JPEG-Klötzchen verschwinden; Gesichter wirken oft etwas glatt. Rechnet auf der
  Grafikkarte (Vulkan), für Bilder bis 6 Megapixel.
- **Drehen:** in Schritten von 90° nach links oder rechts. Handyfotos liegen beim Öffnen gleich richtig.
- **Spiegeln:** waagerecht oder senkrecht.
- **Hintergrund entfernen:** Das KI-Modell IS-Net erkennt das Motiv, alles andere wird transparent. Am besten klappt
  das bei einem klaren Motiv; feine Haare und Glas gelingen nicht immer.
- **Hintergrund unscharf stellen:** Dasselbe Modell erkennt das Motiv, der Rest wird weichgezeichnet wie bei einem
  Porträtfoto. Der Regler „Unschärfe“ (1 bis 10) legt die Stärke fest; das Motiv bleibt Pixel für Pixel unverändert.
- **Rückgängig** für die letzten 10 Schritte und eine Warnung, bevor ungespeicherte Änderungen verloren gehen.
- **Lesen:** PNG, JPG, WebP, TIFF, GIF, BMP und weitere (bei Animationen das erste Bild). **Schreiben:** PNG, JPG,
  WebP, TIFF. AVIF geht, wenn das installierte Pillow es kann. HEIC und Kamera-RAW wandelt der
  [Konverter](../konverter/) vorher um.
- Speichern schlägt einen neuen Namen vor (`name-bearbeitet`). Aufnahmedaten und Farbprofil bleiben erhalten, das
  eingebettete Vorschaubild nicht, weil es sonst weiter das unbeschnittene Foto zeigen würde.

| Taste | Wirkung |
|---|---|
| Strg+O / Strg+S | Öffnen / Speichern unter |
| Strg+Z | Rückgängig |
| Strg+R / Strg+Umschalt+R | Nach rechts / links drehen |
| Strg+Eingabe | Zuschneiden |

## Installation

```bash
./install.sh
```

Das Skript richtet auch das Freistellen ein: Es lädt einmalig das Modell (etwa 180 MB) und legt eine eigene
Python-Umgebung an (noch einmal etwa 180 MB), beides unter `~/.local/share/bildwerkstatt/`. Dafür braucht es ein Python,
für das es `onnxruntime` gibt. Unter Fedora mit Python 3.15 ist das zum Beispiel `python3.12`
(`sudo dnf install python3.12`), das Skript findet es selbst. Ohne diesen Teil funktioniert alles andere trotzdem.

Für das Hochskalieren lädt es einmalig [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) als fertiges Programm
(etwa 45 MB, davon bleiben das Programm und das Foto-Modell mit etwa 43 MB). Es braucht Vulkan, unter Fedora das Paket
`vulkan-loader`; ohne Grafikkarte rechnet es über den Prozessor, dann aber deutlich langsamer.

Entfernen: `./uninstall.sh`, mit `--alles` auch die Einstellungen.

## Für Entwickler

| Datei | Inhalt |
|---|---|
| `bildwerkstatt/image.py` | Bildfunktionen ohne Oberfläche (Pillow) |
| `bildwerkstatt/cutout.py` | Freistellen, läuft als eigener Prozess in der eigenen Umgebung |
| `bildwerkstatt/canvas.py` | Bildfläche mit Zuschneiderahmen |
| `bildwerkstatt/window.py` | Fenster und Werkzeuge |
| `tools/selbsttest.py` | Tests der Bildfunktionen |
| `tools/screenshot.py` | Screenshots mit dem Beispielfoto |

## Lizenz

GNU GPL 3.0, siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.

Das Modell IS-Net (Projekt [DIS](https://github.com/xuebinqin/DIS), Apache-Lizenz 2.0) gehört nicht zu diesem
Repository; `install.sh` lädt die ONNX-Fassung aus dem Projekt [rembg](https://github.com/danielgatis/rembg).

Auch Real-ESRGAN gehört nicht zu diesem Repository: das Programm
[Real-ESRGAN-ncnn-vulkan](https://github.com/xinntao/Real-ESRGAN-ncnn-vulkan) steht unter MIT-Lizenz, das Modell
[Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) unter BSD-Lizenz. `install.sh` lädt das offizielle Linux-Paket
der Version 0.2.5.0.
