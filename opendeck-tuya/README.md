# Tuya Schalter – Plugin für OpenDeck

Schaltet Tuya-/Smart-Life-, TP-Link-Tapo-, Philips-WiZ-, Ledvance-, Xiaomi-, Govee- und Nanoleaf-Geräte per Stream-Deck-Taste ein und aus: Lampen, Steckdosen, einzelne Steckdosen einer Leiste, Schalter – und ganze **Gruppen** aus der LED-Steuerung.

- Nutzt die Geräte und **alle Konten** der App **LED-Steuerung** (mehrere Tuya-Konten, Tapo, WiZ, Ledvance, Xiaomi, Govee, Nanoleaf). Du musst also nichts doppelt einrichten.
- Benötigt LED-Steuerung **ab Version 2.1** (für Gruppen).
- Schaltet lokal im Heimnetz. Wenn ein Gerät dort nicht erreichbar ist, nimmt das Plugin automatisch die Tuya-Cloud.
- Die Taste zeigt den echten Zustand (grün = an, grau = aus). Er wird alle 15 Sekunden aktualisiert, ändert sich also auch, wenn du per App oder Schalter schaltest.

## Voraussetzungen

- **OpenDeck nativ** (RPM oder AppImage), nicht die Flatpak-Version
- **LED-Steuerung** ist installiert, und die Geräte wurden dort einmal mit ↻ gesucht

## Installation

```bash
cd opendeck-tuya
./install.sh
```

Funktioniert unter Fedora sowie Ubuntu/Debian (websocket-client kommt per dnf bzw. apt). Danach OpenDeck neu starten.

## Benutzung

1. In OpenDeck die Aktion **Tuya → Gerät ein/aus** auf eine Taste ziehen.
2. Rechts im Einstellungsbereich:
   - **Gerät / Gruppe**: auswählen, nach Gruppen, Lichtern, Steckdosen, Ventilatoren und weiteren Geräten sortiert. Eine Gruppe schaltet alle ihre Geräte gemeinsam. Die Taste leuchtet, sobald mindestens eines an ist.
   - **Kanal** (nur bei Steckdosenleisten und Mehrfachschaltern): alle oder eine einzelne Steckdose
   - **Aktion**: Umschalten, nur einschalten oder nur ausschalten. Die beiden letzten sind praktisch für Multi-Actions wie „Feierabend: alles aus“.
   - **Titel**: Gerätename auf der Taste anzeigen oder einen eigenen Titel setzen
3. Neue Geräte zuerst in der LED-Steuerung mit ↻ suchen, dann hier **Geräteliste neu laden** klicken.

## Projektstruktur

```
opendeck-tuya/
├── README.md                          diese Anleitung
├── CHANGELOG.md                       alle Änderungen, neueste oben
├── LICENSE                            GNU GPL 3.0
├── install.sh                         Installation (Fedora, Ubuntu, Debian)
└── io.github.tuyaled.switch.sdPlugin/ das Plugin, wie OpenDeck es lädt
    ├── manifest.json                  Name, Version, Aktion „Gerät ein/aus“
    ├── tuya-switch                    Startskript – nimmt dasselbe Python wie die LED-Steuerung
    ├── plugin.py                      Verbindung zu OpenDeck, Tastendruck, Zustand alle 15 s
    ├── pi/index.html                  Einstellungsbereich rechts (Gerät, Kanal, Aktion, Titel)
    └── imgs/                          Symbole für Taste, Kategorie und Plugin (an/aus, @2x)
```

Das Plugin enthält selbst keine Gerätesteuerung. Es lädt die Module der LED-Steuerung aus `~/.local/share/tuya-led/` und liest deren Konten und Geräte aus `~/.config/tuya-led/`. Installiert wird es nach `~/.config/opendeck/plugins/io.github.tuyaled.switch.sdPlugin/`.

## Fehlersuche

- Ein **Warndreieck** auf der Taste heißt: Das Gerät war weder lokal noch über die Cloud erreichbar.
- Log des Plugins: `~/.config/opendeck/plugins/io.github.tuyaled.switch.sdPlugin/plugin.log`
- Log von OpenDeck: `~/.local/share/opendeck/logs/`

## Lizenz

GNU General Public License 3.0 (GPL 3.0), siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.
