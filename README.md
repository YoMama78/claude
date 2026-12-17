# Projekte

| Ordner | Inhalt |
|---|---|
| [`tuya-led/`](tuya-led/) | **LED-Steuerung**: GTK4/libadwaita-App für Linux zum Steuern von Tuya/Smart Life, TP-Link Tapo und Kasa, Philips WiZ, Ledvance, Xiaomi-Ventilatoren, Govee und Nanoleaf (Lichter, Steckdosen, Schalter, Ventilatoren, Kameras, Gruppen, mehrere Konten). Steuert lokal im Heimnetz, bei Tuya mit Cloud-Fallback. Alle Marken: [MARKEN.md](tuya-led/MARKEN.md). |
| [`opendeck-tuya/`](opendeck-tuya/) | **Tuya Schalter**: OpenDeck-Plugin für das Elgato Stream Deck. Schaltet Geräte und Gruppen der LED-Steuerung per Tastendruck. |
| [`fritzinfo/`](fritzinfo/) | **FritzInfo**: GTK4/libadwaita-App für Linux zum Auslesen der FRITZ!Box am Kabelanschluss – Verbindungsdaten, DOCSIS-Kanäle und Pegel, LAN- und WLAN-Geräte, Ereignisse und Onlinezähler. |
| [`keep-notizen/`](keep-notizen/) | **Keep-Notizen**: GTK4/libadwaita-App für Linux zum Ansehen, Bearbeiten und Anlegen von Google-Keep-Notizen und Checklisten – mit Labels, Farben, Archiv, Papierkorb und Offline-Kopie. |
| [`konverter/`](konverter/) | **Konverter**: GTK4/libadwaita-App für Linux zum Umwandeln von Bildern (PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO, PDF, ORF), Videos (MP4, WebM, MKV, MOV, AVI, GIF, Real Video) Audio (MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF, Real Audio) Dokumente (DOCX, DOC, ODT, PDF, Markdown, HTML, EPUB u. v. m.), Tabellen (XLSX, XLS, ODS, CSV) und Präsentationen (PPTX, PPT, ODP, PDF) – per Drag & Drop, stapelweise, mit ffmpeg, ImageMagick, Pandoc und LibreOffice. |
| [`abfahrten/`](abfahrten/) | **Abfahrten**: GTK4/libadwaita-App für Linux mit den nächsten Abfahrten an Berliner Haltestellen (S-Bahn, U-Bahn, Tram, Bus, Fähre, Regionalverkehr) in Echtzeit – Haltestellensuche, Favoriten mit den nächsten fünf Abfahrten auf der Startseite, Filter nach Verkehrsmitteln. Daten von v6.bvg.transport.rest. |
| [`wlan-scanner/`](wlan-scanner/) | **WLAN-Scanner**: GTK4/libadwaita-App für Linux nach dem Vorbild von Sparrow-wifi – alle Funknetze in Reichweite mit Signal in dBm, Kanal, Kanalbreite, Verschlüsselung, WLAN-Standard und Hersteller, Kanalbelegung für 2,4/5/6 GHz mit Kanalempfehlung, Signalverlauf, „Verfolgen“ einzelner Netze und Export als CSV/JSON. Scannt ohne Root über NetworkManager und iw. |
| [`webseite/`](webseite/) | **Andys Linux-Projekte**: statische Projektseite (nur HTML und CSS) für den Strato-Webspace mit allen Projekten, Impressum und Datenschutz – wird bei jeder Projektänderung mitgepflegt. |
| [`Mailnag/`](Mailnag/) | **Mailnag für GNOME 51**: Mail-Benachrichtigungs-Daemon und GNOME-Shell-Erweiterung, angepasst für aktuelles Python und GNOME 51 (gepatchte Quellen, Patches, Installationsanleitung). |
| [`gruvbox-themes/`](gruvbox-themes/) | **Gruvbox Green**: dunkle Themes in der Gruvbox-Palette mit grünem Akzent für Thunderbird (Theme und `userChrome.css`) und Chrome. |
| [`adwaita-thunderbird/`](adwaita-thunderbird/) | **Adwaita Accent**: Thunderbird-Theme im Stil von libadwaita mit automatischem Hell-/Dunkelmodus und der in GNOME gewählten Akzentfarbe (Theme und `userChrome.css`). |

## Projektstruktur

```
claude/
├── README.md            diese Übersicht
├── CLAUDE.md            Arbeitsregeln für Claude (Changelogs, Webseite, Markenliste, Designs, keine Zugangsdaten)
├── tests/andy-gtk.css   Andys GTK4-Theme zum Testen der Apps
├── .gitignore           hält Zugangsdaten, Logs und __pycache__ aus dem Repository
│
├── tuya-led/            LED-Steuerung (App)
│   ├── README.md, CHANGELOG.md, MARKEN.md
│   ├── install.sh, requirements.txt, diagnose.py
│   ├── data/            Eintrag im Anwendungsmenü
│   └── tuya_led/        Programm: Oberfläche, Unterbau, ein Modul je Hersteller
│
├── opendeck-tuya/       Stream-Deck-Plugin „Tuya Schalter“
│   ├── README.md, CHANGELOG.md, install.sh
│   └── io.github.tuyaled.switch.sdPlugin/   Plugin für OpenDeck
│
├── fritzinfo/           FritzInfo (FRITZ!Box-Monitor)
│   ├── README.md, CHANGELOG.md, install.sh
│   ├── screenshots/, tools/, data/
│   └── fritzinfo/       Programm: Client, Oberfläche, ein Modul je Reiter
│
├── keep-notizen/        Keep-Notizen (Google Keep)
│   ├── README.md, CHANGELOG.md, install.sh, uninstall.sh
│   ├── screenshots/, data/
│   └── keep_notizen/    Programm: Fenster, Editor, Anmeldung, Sync
│
├── konverter/           Konverter (Bilder, Video, Audio, Dokumente, Tabellen, Präsentationen)
│   ├── README.md, CHANGELOG.md, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/
│   └── konverter/       Programm: Fenster, Umwandlung, Formate
│
├── abfahrten/           Abfahrten (BVG-Abfahrtsmonitor)
│   ├── README.md, CHANGELOG.md, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/
│   └── abfahrten/       Programm: API, Fenster, Favoriten
│
├── wlan-scanner/        WLAN-Scanner (Funknetze, Kanäle, Signalverlauf)
│   ├── README.md, CHANGELOG.md, install.sh, uninstall.sh
│   ├── screenshots/, tools/, data/
│   └── wlanscanner/     Programm: Scanner, Parser, Fenster, Diagramme
│
├── webseite/            Projektseite „Andys Linux-Projekte“ (HTML/CSS, Bilder, Impressum)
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
    └── userChrome.css
```

Die Dateien im Detail stehen jeweils im Abschnitt „Projektstruktur“ der README im Ordner: [LED-Steuerung](tuya-led/README.md#projektstruktur), [OpenDeck-Plugin](opendeck-tuya/README.md#projektstruktur), [FritzInfo](fritzinfo/README.md#projektstruktur), [Keep-Notizen](keep-notizen/README.md#projektstruktur), [Konverter](konverter/README.md#projektstruktur).

Installation und Bedienung stehen jeweils im README des Ordners. Alle Änderungen stehen in den Changelogs: [LED-Steuerung](tuya-led/CHANGELOG.md) und [OpenDeck-Plugin](opendeck-tuya/CHANGELOG.md) und [FritzInfo](fritzinfo/CHANGELOG.md) und [Keep-Notizen](keep-notizen/CHANGELOG.md) und [Konverter](konverter/CHANGELOG.md).

Zugangsdaten und Local Keys liegen nur lokal unter `~/.config/tuya-led/` und gehören **nicht** ins Repository.
