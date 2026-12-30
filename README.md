# Projekte

| Ordner | Inhalt |
|---|---|
| [`tuya-led/`](tuya-led/) | **LED-Steuerung**: GTK4/libadwaita-App für Linux zum Steuern von Tuya/Smart Life, TP-Link Tapo und Kasa, Philips WiZ, Ledvance, Xiaomi-Ventilatoren, Govee und Nanoleaf (Lichter, Steckdosen, Schalter, Ventilatoren, Kameras, Gruppen, mehrere Konten). Steuert lokal im Heimnetz, bei Tuya mit Cloud-Fallback. Alle Marken: [MARKEN.md](tuya-led/MARKEN.md). |
| [`opendeck-tuya/`](opendeck-tuya/) | **Tuya Schalter**: OpenDeck-Plugin für das Elgato Stream Deck. Schaltet Geräte und Gruppen der LED-Steuerung per Tastendruck. |
| [`fritzinfo/`](fritzinfo/) | **FritzInfo**: GTK4/libadwaita-App für Linux zum Auslesen der FRITZ!Box am Kabelanschluss – Verbindungsdaten, DOCSIS-Kanäle und Pegel, LAN- und WLAN-Geräte, Ereignisse und Onlinezähler. |
| [`rustyfritz/`](rustyfritz/) | **RustyFritz**: FritzInfo komplett in Rust neu geschrieben (gtk4-rs, libadwaita) – gleiche Reiter und Daten, ein einziges Programm ohne Python. Übernimmt beim ersten Start die Zugangsdaten von FritzInfo, mit Diagnose im Terminal (`rustyfritz --check`). |
| [`keep-notizen/`](keep-notizen/) | **Keep-Notizen**: GTK4/libadwaita-App für Linux zum Ansehen, Bearbeiten und Anlegen von Google-Keep-Notizen und Checklisten – mit Labels, Farben, Archiv, Papierkorb und Offline-Kopie. |
| [`konverter/`](konverter/) | **Konverter**: GTK4/libadwaita-App für Linux zum Umwandeln von Bildern (PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO, PDF, ORF), Videos (MP4, WebM, MKV, MOV, AVI, GIF, Real Video) Audio (MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF, Real Audio) Dokumente (DOCX, DOC, ODT, PDF, Markdown, HTML, EPUB u. v. m.), Tabellen (XLSX, XLS, ODS, CSV) und Präsentationen (PPTX, PPT, ODP, PDF) – per Drag & Drop, stapelweise, mit ffmpeg, ImageMagick, Pandoc und LibreOffice. |
| [`abfahrten/`](abfahrten/) | **Abfahrten**: GTK4/libadwaita-App für Linux mit den nächsten Abfahrten an Berliner Haltestellen (S-Bahn, U-Bahn, Tram, Bus, Fähre, Regionalverkehr) in Echtzeit – Haltestellensuche, Favoriten mit den nächsten fünf Abfahrten auf der Startseite, Filter nach Verkehrsmitteln. Daten von v6.bvg.transport.rest. |
| [`wlan-scanner/`](wlan-scanner/) | **WLAN-Scanner**: GTK4/libadwaita-App für Linux nach dem Vorbild von Sparrow-wifi – alle Funknetze in Reichweite mit Signal in dBm, Kanal, Kanalbreite, Verschlüsselung, WLAN-Standard und Hersteller, Kanalbelegung für 2,4/5/6 GHz mit Kanalempfehlung, Signalverlauf, „Verfolgen“ einzelner Netze und Export als CSV/JSON. Scannt ohne Root über NetworkManager und iw. |
| [`slopcheck/`](slopcheck/) | **SlopCheck**: GTK4/libadwaita-App für Linux, die Bilder auf Content Credentials (C2PA) und Spuren von KI-Generatoren prüft – lokal, ohne Upload. |
| [`bildwerkstatt/`](bildwerkstatt/) | **Bildwerkstatt**: GTK4/libadwaita-App für Linux zum Zuschneiden, Drehen, Spiegeln, Vergrößern und Verkleinern von Bildern und zum Entfernen des Hintergrunds – mit lokalem KI-Modell, ohne Upload. |
| [`claude-limits/`](claude-limits/) | **Claude-Limits**: GNOME-Shell-Erweiterung (GNOME 51), die das Restkontingent des 5-Stunden- und 7-Tage-Limits von Claude in der oberen Leiste anzeigt. |
| [`webseite/`](webseite/) | **Andys Linux-Projekte**: statische Projektseite (nur HTML und CSS) für den Strato-Webspace mit allen Projekten, Impressum und Datenschutz – wird bei jeder Projektänderung mitgepflegt. |
| [`Mailnag/`](Mailnag/) | **Mailnag für GNOME 51**: Mail-Benachrichtigungs-Daemon und GNOME-Shell-Erweiterung, angepasst für aktuelles Python und GNOME 51 (gepatchte Quellen, Patches, Installationsanleitung). |
| [`gruvbox-themes/`](gruvbox-themes/) | **Gruvbox Green**: dunkle Themes in der Gruvbox-Palette mit grünem Akzent für Thunderbird (Theme und `userChrome.css`) und Chrome. |
| [`adwaita-thunderbird/`](adwaita-thunderbird/) | **Adwaita Accent**: Thunderbird-Theme im Stil von libadwaita mit automatischem Hell-/Dunkelmodus und der in GNOME gewählten Akzentfarbe (Theme und `userChrome.css`). |

## Projektstruktur

```
claude/
├── README.md            diese Übersicht
├── CLAUDE.md            Arbeitsregeln für Claude (Changelogs, Webseite, Markenliste, Designs, Über-Dialog, keine Zugangsdaten)
├── STAND.md             aktueller Stand: fertig, offen, nächster Schritt
├── WAS-FUNKTIONIERT.md  bleibende Lehren aus der Arbeit
├── skills/              Anleitungen für wiederkehrende Aufgaben (Links nach .claude/skills/)
├── .claude/skills/      Originale der Anleitungen
├── tests/andy-gtk.css   Andys GTK4-Theme zum Testen der Apps
├── .gitignore           hält Zugangsdaten, Logs und __pycache__ aus dem Repository
│
├── tuya-led/            LED-Steuerung (App)
│   ├── README.md, CHANGELOG.md, MARKEN.md, LICENSE
│   ├── install.sh, requirements.txt, diagnose.py
│   ├── screenshots/, data/   Bilder für die README, Eintrag im Anwendungsmenü
│   └── tuya_led/        Programm: Oberfläche, Unterbau, ein Modul je Hersteller
│
├── claude-limits/       GNOME-Erweiterung für das Claude-Restkontingent
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, test.js
│   └── extension.js, limits.js, stylesheet.css, metadata.json, icons/, screenshots/
│
├── opendeck-tuya/       Stream-Deck-Plugin „Tuya Schalter“
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh
│   └── io.github.tuyaled.switch.sdPlugin/   Plugin für OpenDeck
│
├── fritzinfo/           FritzInfo (FRITZ!Box-Monitor)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, fritzinfo-launcher
│   ├── screenshots/, tools/, data/
│   └── fritzinfo/       Programm: Client, Oberfläche, ein Modul je Reiter
│
├── rustyfritz/          RustyFritz (FritzInfo in Rust)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, Cargo.toml, Cargo.lock
│   ├── screenshots/, tools/, data/
│   └── src/             Programm: Client, Parser, Oberfläche, ein Modul je Reiter
│
├── keep-notizen/        Keep-Notizen (Google Keep)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh, requirements.txt
│   ├── screenshots/, data/
│   └── keep_notizen/    Programm: Fenster, Editor, Anmeldung, Sync
│
├── konverter/           Konverter (Bilder, Video, Audio, Dokumente, Tabellen, Präsentationen)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/, nautilus/   nautilus/ = Kontextmenü im Dateimanager
│   └── konverter/       Programm: Fenster, Umwandlung, Formate
│
├── abfahrten/           Abfahrten (BVG-Abfahrtsmonitor)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/
│   └── abfahrten/       Programm: API, Fenster, Favoriten
│
├── wlan-scanner/        WLAN-Scanner (Funknetze, Kanäle, Signalverlauf)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/
│   └── wlanscanner/     Programm: Scanner, Parser, Fenster, Diagramme
│
├── slopcheck/         SlopCheck (Herkunft von Bildern prüfen)
├── bildwerkstatt/       Bildwerkstatt (Bilder bearbeiten und freistellen)
│   ├── README.md, CHANGELOG.md, LICENSE, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/
│   └── bildwerkstatt/   Programm: Fenster, Bildfläche, Bildfunktionen
│
├── webseite/            Projektseite „Andys Linux-Projekte“
│   ├── README.md, CHANGELOG.md, style.css
│   ├── index.html, apps.html, tools.html
│   ├── favicon.ico, favicon.svg, apple-touch-icon.png
│   ├── fonts/           lokale Schriften
│   └── img/             Screenshots je Projekt, App-Icons
│                        (Impressum und Datenschutz liegen nur im privaten Repo webseite-privat)
│
├── Mailnag/             Mailnag für GNOME 51
│   ├── README.md, INSTALLATION.md
│   ├── mailnag/, mailnag-gnome-shell/       gepatchte Quellen
│   └── patches/
│
├── gruvbox-themes/      Gruvbox Green (Thunderbird und Chrome)
│   ├── README.md, CHANGELOG.md
│   ├── thunderbird/     Theme (.xpi) und userChrome.css
│   └── chrome/          Theme (.zip)
│
└── adwaita-thunderbird/ Adwaita Accent (Thunderbird)
    ├── README.md, CHANGELOG.md
    ├── manifest.json, adwaita-accent-thunderbird.xpi
    └── userChrome.css, userContent.css
```

## Details, Installation und Änderungen

Installation und Bedienung stehen jeweils in der README des Ordners, alle Änderungen in den Changelogs:

| Projekt | Dateien im Detail | Changelog |
|---|---|---|
| LED-Steuerung | [Projektstruktur](tuya-led/README.md#projektstruktur) | [CHANGELOG](tuya-led/CHANGELOG.md) |
| Tuya Schalter (OpenDeck-Plugin) | [Projektstruktur](opendeck-tuya/README.md#projektstruktur) | [CHANGELOG](opendeck-tuya/CHANGELOG.md) |
| FritzInfo | [Projektstruktur](fritzinfo/README.md#projektstruktur) | [CHANGELOG](fritzinfo/CHANGELOG.md) |
| RustyFritz | [Projektstruktur](rustyfritz/README.md#projektstruktur) | [CHANGELOG](rustyfritz/CHANGELOG.md) |
| Keep-Notizen | [Projektstruktur](keep-notizen/README.md#projektstruktur) | [CHANGELOG](keep-notizen/CHANGELOG.md) |
| Konverter | [Projektstruktur](konverter/README.md#projektstruktur) | [CHANGELOG](konverter/CHANGELOG.md) |
| Abfahrten | [Für Entwickler](abfahrten/README.md#für-entwickler) | [CHANGELOG](abfahrten/CHANGELOG.md) |
| WLAN-Scanner | [Für Entwickler](wlan-scanner/README.md#für-entwickler) | [CHANGELOG](wlan-scanner/CHANGELOG.md) |
| SlopCheck | [Für Entwickler](slopcheck/README.md#für-entwickler) | [CHANGELOG](slopcheck/CHANGELOG.md) |
| Bildwerkstatt | [Für Entwickler](bildwerkstatt/README.md#für-entwickler) | [CHANGELOG](bildwerkstatt/CHANGELOG.md) |
| Claude-Limits | [README](claude-limits/README.md) | [CHANGELOG](claude-limits/CHANGELOG.md) |
| Andys Linux-Projekte (Webseite) | [Dateien](webseite/README.md#dateien) | [CHANGELOG](webseite/CHANGELOG.md) |
| Mailnag für GNOME 51 | [Was geändert wurde](Mailnag/README.md#was-geändert-wurde), [Installation](Mailnag/INSTALLATION.md) | – (Stand in der README) |
| Gruvbox Green | [Projektstruktur](gruvbox-themes/README.md#projektstruktur) | [CHANGELOG](gruvbox-themes/CHANGELOG.md) |
| Adwaita Accent | [Projektstruktur](adwaita-thunderbird/README.md#projektstruktur) | [CHANGELOG](adwaita-thunderbird/CHANGELOG.md) |

Die eigenen Apps stehen unter der GNU GPL 3.0 (jeweils `LICENSE` im Ordner); Mailnag behält Autoren und
Lizenz des Originalprojekts.

## Zugangsdaten

Zugangsdaten gehören **nicht** ins Repository – dieses Repository ist öffentlich. Sie liegen nur lokal:

- **LED-Steuerung:** Kennwörter, Secrets, Tokens und Local Keys im GNOME-Schlüsselbund, die übrigen Konto- und Gerätedaten in `~/.config/tuya-led/`
- **FritzInfo:** FRITZ!Box-Passwort im GNOME-Schlüsselbund, übrige Einstellungen in `~/.config/fritzinfo/`
- **RustyFritz:** FRITZ!Box-Passwort im GNOME-Schlüsselbund, übrige Einstellungen in `~/.config/rustyfritz/`
- **Keep-Notizen:** Master-Token im GNOME-Schlüsselbund (ohne Schlüsselbund in `~/.config/keep-notizen/`)
- **Webseite:** Impressum und Datenschutz mit Anschrift und Telefon nur im privaten Repository `webseite-privat`

Konverter, Abfahrten, WLAN-Scanner, SlopCheck und Bildwerkstatt speichern nur Einstellungen (`~/.config/<app>/settings.json`).
