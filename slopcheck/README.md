# SlopCheck

GTK4/libadwaita-App für GNOME, die in einem Bild nach **Hinweisen auf seine Herkunft** sucht: ob es selbst angibt, mit
KI erzeugt worden zu sein, oder ob eine vertrauenswürdige Signatur eine Kameraaufnahme belegt. Alles läuft auf deinem
Rechner, kein Bild wird hochgeladen.

![Ergebnis im Design Gruvbox](screenshots/ergebnis.png)

![Designs Hell, Dunkel und Gruvbox](screenshots/designs.png)

Stand: Version 1.0.0 (erfundene Testbilder)

## Was die App kann und was nicht

| Ergebnis | Bedeutung |
|---|---|
| **Hinweise auf KI** | Content Credentials oder Metadaten nennen KI bzw. einen Bildgenerator. |
| **Herkunft belegt** | Gültige Signatur eines Ausstellers von der C2PA-Vertrauensliste, die eine Kameraaufnahme nennt. |
| **Nicht feststellbar** | Alles andere. |

Ein Ergebnis „echt“ gibt es nicht. Das Ergebnis oben beruht nur auf Angaben in der Datei: Wurden sie entfernt, etwa
durch Weiterleiten, Screenshot oder Neuspeichern, bleibt es bei „Nicht feststellbar“. Metadaten ohne Signatur lassen sich außerdem
fälschen. Unsichtbare Wasserzeichen wie SynthID werden nicht geprüft.

- **Content Credentials (C2PA):** Signatur, Aussteller, erzeugendes Programm und Angaben zur KI-Nutzung, geprüft mit
  [c2patool](https://github.com/contentauth/c2pa-rs). Beim Prüfen wird nichts aus dem Netz nachgeladen.
- **Schätzung aus dem Bildinhalt:** Melden zwei Erkennungsmodelle beide mindestens 90 %, erscheint „Modell schätzt:
  eher KI“. Das Ergebnis oben ändert das nicht, und ohne diese Zeile ist nichts belegt. In einem eigenen Test mit 33
  echten und 30 KI-Bildern erschien die Zeile bei 11 KI-Bildern und bei 1 echten. Die Schwelle wurde an denselben
  Bildern gewählt, bei anderen dürfte es schlechter aussehen. HEIC-Bilder werden nicht geschätzt.
- **Metadaten:** Einstellungen von Stable Diffusion und ComfyUI in PNG-Dateien, die IPTC-Kennzeichnung „KI-erzeugt“,
  Generatornamen im Feld Programm, Kameraangaben.

## Installation

```bash
./install.sh
```

Holt fehlende Pakete (PyGObject, GTK4, libadwaita, exiftool), lädt c2patool (etwa 12 MB, mit Prüfsumme, nur x86_64) und
die offizielle C2PA-Vertrauensliste. Dazu kommen die Erkennungsmodelle (etwa 220 MB, fester Stand mit Prüfsumme) von
Hugging Face: [GPTTrace](https://huggingface.co/nakas/gpttrace-cf-vit-ft-v1) (CC BY-SA 4.0, nach
[Community Forensics](https://arxiv.org/abs/2411.04125)) und
[haywoodsloan als ONNX](https://huggingface.co/SoldadoXara/ai-image-detector-deploy-ONNX) (Apache 2.0), samt eigener
Python-Umgebung mit onnxruntime. Die Liste wird nur bei einem erneuten Lauf von `install.sh` aktualisiert.
Entfernen mit `./uninstall.sh` (`--alles` löscht auch die Einstellungen).

## Bedienung

Bild ins Fenster ziehen, mit **Strg+O** wählen oder im Dateimanager über „Öffnen mit“. Design (Hell, Dunkel, Gruvbox) im
Hauptmenü.

## Für Entwickler

```bash
python3 -m slopcheck [Bild]
python3 tools/selbsttest.py
```

C2PA-Fälle im Selbsttest brauchen c2patool (`SLOPCHECK_C2PATOOL`), „Herkunft belegt“ zusätzlich die Testzertifikate aus
dem c2patool-Archiv (`SLOPCHECK_C2PA_SAMPLES=<…>/c2patool/sample`).

## Lizenz

GPL 3.0, siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.
