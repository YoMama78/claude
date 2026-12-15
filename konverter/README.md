# Konverter

GTK4/libadwaita-App für GNOME, mit der du **Bilder, Videos, Audiodateien, Dokumente, Tabellen und Präsentationen** in andere Formate
umwandelst – einzeln oder stapelweise, per Drag & Drop oder über „Öffnen mit“.

![Bilder umwandeln im Design Gruvbox](screenshots/bilder.png)

![Designs Hell, Dunkel und Gruvbox](screenshots/designs.png)

Stand: Version 1.4.0 (Testdateien)

| Video | Audio |
|---|---|
| ![Video](screenshots/video.png) | ![Audio](screenshots/audio.png) |
| **Dokumente** | **Werkzeuge und Formate** |
| ![Dokumente](screenshots/dokumente.png) | ![Werkzeuge](screenshots/werkzeuge.png) |

## Formate

| Reiter | Lesen | Schreiben |
|---|---|---|
| **Bilder** | PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO, PDF, SVG, Kamera-RAW (ORF, DNG, CR2, CR3, NEF, ARW, RW2, RAF, PEF, SRW) | PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO, PDF |
| **Video** | MP4, WebM, MKV, MOV, AVI, GIF, Real Video (RM, RMVB), MPG, TS, FLV, WMV, 3GP, OGV, VOB | MP4, WebM, MKV, MOV, AVI, GIF, Real Video – und **nur den Ton** als MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF oder Real Audio |
| **Audio** | MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF, Real Audio (RA, RM), WMA, APE, MKA, AC3, AMR, WV | MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF, Real Audio |
| **Dokumente – Texte** | Word (DOCX, DOC, DOTX, DOCM), ODT, RTF, WordPerfect, Works, Apple Pages, EPUB, Markdown, reiner Text, HTML, LaTeX, reStructuredText, Org, Typst, Textile, MediaWiki, DokuWiki, DocBook, Jupyter, FB2, OPML, man | Word (DOCX), Word 97–2003 (DOC), ODT, PDF, HTML, EPUB, Markdown (GitHub), RTF, reiner Text, LaTeX, Typst, reStructuredText, AsciiDoc, Org, MediaWiki, PowerPoint (aus Überschriften) |
| **Dokumente – Tabellen** | Excel (XLSX, XLSM, XLSB, XLS), ODS, CSV, TSV, Apple Numbers | Excel (XLSX), Excel 97–2003 (XLS), ODS, CSV, PDF, HTML |
| **Dokumente – PDF** | PDF mit Text und gescannte PDFs (Texterkennung) | Word (DOCX), ODT, ODT mit Layout wie Original, Markdown, reiner Text, durchsuchbare PDF |
| **Dokumente – Präsentationen** | PowerPoint (PPTX, PPT, PPS, PPSX), ODP, Apple Keynote | PowerPoint (PPTX), PowerPoint 97–2003 (PPT), ODP, PDF, PNG je Folie |

Welche Formate auf deinem Rechner gehen, zeigt **Menü → Werkzeuge und Formate**. Fehlt etwas,
steht das Zielformat in den Einstellungen gelb mit Hinweis, welches Paket nötig ist.

## Funktionen

- Vier Reiter **Bilder**, **Video**, **Audio** und **Dokumente** – Dateien landen automatisch im
  passenden Reiter, auch ganze Ordner. „Umwandeln“ bearbeitet alle Reiter mit ihren jeweiligen
  Einstellungen.
- **Bilder:** Qualität, maximale Größe (nur verkleinern), Metadaten entfernen; Fotos werden
  automatisch richtig gedreht. Mehrere Bilder lassen sich zu **einer PDF** zusammenfassen,
  PDFs werden seitenweise zu Bildern (Auflösung in dpi einstellbar). Animierte GIFs bleiben als
  WebP/GIF animiert. ICO enthält alle passenden Symbolgrößen von 16 bis 256 px.
- **Video:** Qualität (Hoch/Mittel/Klein), Auflösung bis 360p, Ton entfernen, GIF mit wählbarer
  Bildrate und eigener Farbpalette (sauberer als Standard-GIFs), Tonspur herauslösen.
- **Audio:** Bitrate, Abtastrate, Mono/Stereo.
- **Dokumente:** Texte, Tabellen und Präsentationen in einem Reiter – jede Art hat ihr eigenes
  Zielformat (z. B. Texte → PDF, Tabellen → XLSX, Präsentationen → PDF gleichzeitig).
  Office-Dateien wandelt **LibreOffice** im Hintergrund um, ohne Fenster und ohne dein
  geöffnetes LibreOffice zu stören. Dabei bleiben Layout, Kopf- und Fußzeilen und
  Seitenumbrüche erhalten (abschaltbar, dann übernimmt Pandoc mit deiner Formatvorlage).
  Tabellen nach CSV: jedes Blatt als eigene Datei (`name-Blatt.csv`) oder nur das erste.
  Deutsche CSV-Dateien mit Semikolon werden erkannt, Zahlen wie `1.200,50` richtig gelesen.
  Präsentationen lassen sich auch als PNG-Bild je Folie ausgeben.
- **PDF → Dokument:** Word und ODT als bearbeitbarer Text – Überschriften (an der Schriftgröße
  erkannt), Absätze, Aufzählungen und Tabellen werden wiederhergestellt, Silbentrennung am
  Zeilenende zusammengefügt, Seitenzahlen weggelassen. „ODT – Layout wie Original“ sieht dagegen
  genau aus wie die PDF (LibreOffice setzt den Text in Rahmen, gut zum Ansehen, mühsam zum
  Weiterschreiben). **Scans** erkennt die App selbst und schaltet die Texterkennung (ocrmypdf mit
  Tesseract, Deutsch und Englisch) vor; „Durchsuchbare PDF“ legt nur die Textschicht über den
  Scan, damit du darin suchen und kopieren kannst. Einfache Briefe, Angebote und Berichte gelingen
  gut; mehrspaltige Layouts, Formulare und verschachtelte Tabellen brauchen Nacharbeit.
  Für Texte: Inhaltsverzeichnis, nummerierte Überschriften, eigene **Formatvorlage** für
  Word, ODT und PowerPoint (Schriften und Absatzformate aus einer Datei von dir), PDF mit
  wählbarem PDF-Programm und Papierformat (A4, A5, US Letter). Bilder in Markdown, HTML und
  Co. werden mitgenommen; wandelst du Word, ODT oder EPUB in ein Textformat um, landen die
  Bilder in einem Ordner `name-medien` neben dem Ergebnis. Welche Endungen deine
  Pandoc-Version lesen kann, zeigt der Dialog „Werkzeuge und Formate“.
- Fortschrittsanzeige je Datei, mehrere Umwandlungen gleichzeitig, jederzeit abbrechen.
- Speichern neben der Originaldatei oder in einem Ordner deiner Wahl. Vorhandene Dateien werden
  **nie überschrieben** – es entsteht dann `name-1.webp` usw.
- Nach dem Lauf: Zeile anklicken öffnet das Ergebnis, das Ordnersymbol zeigt es im Dateimanager.
  Ist das Fenster im Hintergrund, kommt eine Benachrichtigung.
- Designs **Hell**, **Dunkel** und **Gruvbox** (Menü → Design) – dieselben Paletten wie FritzInfo,
  die LED-Steuerung und Keep-Notizen. Die App-Stile haben Vorrang vor einem eigenen
  `~/.config/gtk-4.0/gtk.css`.
- Schmale Fenster werden unterstützt (Einstellungen klappen ein, Reiter wandern nach unten).

## Kontextmenü in Nautilus

Rechtsklick auf eine oder mehrere Dateien → **Umwandeln in** → Zielformat. Die Umwandlung läuft
im Hintergrund ohne Fenster; eine Benachrichtigung meldet den Start und das Ergebnis, ein Klick auf
**Im Ordner zeigen** markiert die neuen Dateien in Nautilus.

- Das Menü zeigt nur Ziele, die zur Auswahl passen und auf deinem Rechner funktionieren
  (z. B. kein HEIC, wenn der Encoder fehlt). Das Ausgangsformat selbst fehlt in der Liste.
- Videos: zusätzlich **Nur Ton: MP3, M4A, FLAC, WAV, Opus**.
- Mehrere Bilder: zusätzlich **Eine PDF aus allen Bildern**.
- PDFs: Word, ODT, Markdown, Text, durchsuchbare PDF und **Seiten als PNG/JPG/WebP**.
- Gemischte Auswahl (z. B. Fotos und Videos): nur **Im Konverter öffnen …**, das die App mit allen
  Dateien öffnet.
- Es gelten die Einstellungen aus der App: Qualität, Größe, Speicherort, LibreOffice-Layout usw.
- Ordner, Netzlaufwerke (smb://, sftp://) und unbekannte Dateien bekommen keinen Eintrag.

Voraussetzung ist **nautilus-python** (Fedora: `nautilus-python`, Ubuntu/Debian: `python3-nautilus`);
das Installationsskript installiert es mit. Danach Nautilus einmal neu starten: `nautilus -q`.

Dasselbe geht im Terminal:

```bash
konverter --ziel bild:webp *.jpg
konverter --ziel bild:pdf --zusammen scan-1.jpg scan-2.jpg
konverter --ziel video:audio:mp3 konzert.mkv
konverter --ziel dokument:pdf angebot.docx
konverter --ziel dokument:sheet:xlsx umsatz.csv
konverter --ziel dokument:slides:png vortrag.pptx
konverter --ziel dokument:pdf:docx angebot.pdf
konverter --ziel dokument:pdf:ocr scan.pdf
```

## Installation

```bash
cd ~/Projects/konverter
./install.sh
```

Das Skript installiert GTK4, libadwaita und PyGObject sowie die Umwandlungsprogramme
inklusive Pandoc, typst (bzw. WeasyPrint) für PDFs und – falls noch nicht vorhanden –
LibreOffice Writer, Calc und Impress
(Fedora: `dnf`, Ubuntu/Debian: `apt`). Ein schon vorhandenes ffmpeg – etwa aus RPM Fusion –
bleibt unangetastet. Danach startest du die App über die Aktivitäten-Übersicht, mit
`konverter` oder im Dateimanager über **Öffnen mit → Konverter**.

Entfernen: `./uninstall.sh` (mit `--alles` auch die Einstellungen).

### Woher kommt was?

| Aufgabe | Programm | Fedora-Paket |
|---|---|---|
| Video und Audio | ffmpeg | `ffmpeg-free` oder `ffmpeg` aus RPM Fusion |
| Bilder | ImageMagick | `ImageMagick`, `ImageMagick-heic` |
| PDF-Seiten in Bilder | pdftoppm | `poppler-utils` |
| HEIC/AVIF, falls ImageMagick es nicht kann | heif-enc, heif-dec | `libheif-tools` |
| JPEG XL, falls ImageMagick es nicht kann | cjxl, djxl | `libjxl-utils` |
| Kamera-RAW, falls ImageMagick es nicht lesen kann | darktable-cli oder rawtherapee-cli | `darktable` oder `rawtherapee` |
| Dokumente | Pandoc | `pandoc` |
| PDF → Text, Markdown, Word, ODT | pdftotext (poppler) + Pandoc | `poppler-utils`, `pandoc` |
| Texterkennung für Scans | ocrmypdf + Tesseract | `ocrmypdf`, `tesseract-langpack-deu`, `tesseract-langpack-eng` |
| PDF mit Layout wie Original | LibreOffice-PDF-Import | `libreoffice-pdfimport` |
| Tabellen, Präsentationen, Office-Layouts, DOC | LibreOffice (auch als Flatpak) | `libreoffice-writer`, `libreoffice-calc`, `libreoffice-impress` |

**LibreOffice als Flatpak:** geht auch. Ein natives LibreOffice hat Vorrang, sonst nimmt die App
`org.libreoffice.LibreOffice` aus Flathub. Sie kopiert jede Datei vorher nach `~/.cache/konverter`,
damit das Flatpak sie sieht. Dafür braucht es Zugriff auf deinen Persönlichen Ordner – prüfen mit
`flatpak info --show-permissions org.libreoffice.LibreOffice` (bei `filesystems` muss `host` oder
`home` stehen), sonst freigeben mit
`flatpak override --user --filesystem=home org.libreoffice.LibreOffice`.
Jede Umwandlung startet das Flatpak neu, große Stapel dauern daher etwas länger.
| PDF aus Dokumenten | typst, WeasyPrint, LaTeX (xelatex, lualatex, pdflatex, tectonic) oder wkhtmltopdf | `typst` oder `weasyprint` |

**PDF aus Dokumenten:** „Automatisch“ nimmt das erste vorhandene Programm in der Reihenfolge
typst → WeasyPrint → xelatex → lualatex → tectonic → pdflatex → wkhtmltopdf. typst und
WeasyPrint sind klein und schnell. typst setzt in Libertinus Serif, einer Schrift, die typst selbst
mitbringt. LaTeX liefert den schönsten Textsatz, braucht aber viel Platz
(Fedora: `texlive-scheme-basic` plus `texlive-collection-latexrecommended`).

**Tipp für Fedora:** `ffmpeg-free` hat aus Patentgründen kein x264. Die App nimmt dann
automatisch OpenH264 bzw. MPEG-4. Für die beste H.264-Qualität und volle Unterstützung von
RealMedia-Dateien ffmpeg aus RPM Fusion nehmen:

```bash
sudo dnf swap ffmpeg-free ffmpeg --allowerasing
```

HEIC **schreiben** braucht einen HEVC-Encoder (RPM Fusion: `libheif-freeworld`);
HEIC **lesen** geht mit Fedoras eigenem libheif.

### Hinweise zu Real Video und Real Audio

ffmpeg kann RealMedia gut lesen, beim Schreiben aber nur die alten Varianten:
**RealVideo 2.0** mit AC-3-Ton und **RealAudio 1.0** (14,4 kbit/s, 8 kHz Mono, Telefonqualität).
Für alte Player reicht das; für alles andere ist MP4 bzw. MP3 die bessere Wahl.

## Test ohne Oberfläche

```bash
python3 tools/selbsttest.py
```

Erzeugt Testdateien unter `~/.cache/konverter/selbsttest-…`, wandelt sie in alle Zielformate um und meldet je Format OK, FEHLT
(Werkzeug nicht installiert) oder FEHLER – praktisch, um nach einem Systemupdate zu prüfen,
ob noch alles geht.

## Projektstruktur

```
konverter/
├── README.md, CHANGELOG.md, LICENSE
├── install.sh, uninstall.sh
├── data/                     Menüeintrag (.desktop) mit „Öffnen mit“-Dateitypen
├── nautilus/                 Erweiterung fürs Kontextmenü „Umwandeln in“
├── screenshots/              Bilder für diese README
├── tools/
│   ├── selbsttest.py         alle Umwandlungen ohne Oberfläche prüfen (auch jedes PDF-Programm)
│   └── screenshot.py         Screenshots mit Testdateien aufnehmen
└── konverter/                Programm
    ├── main.py               App, Design-Aktion, „Öffnen mit“
    ├── cli.py                Umwandeln ohne Fenster (Kontextmenü, Terminal) mit Benachrichtigungen
    ├── window.py             Fenster, Dateiliste, Einstellungen, Dialoge
    ├── pdftext.py            PDF-Text → Markdown (Überschriften, Absätze, Listen, Tabellen)
    ├── engine.py             Umwandlung über ffmpeg, ImageMagick, Pandoc, LibreOffice, poppler, libheif, libjxl
    ├── formats.py            bekannte Endungen und Zielformate
    ├── config.py             Version und gespeicherte Einstellungen
    ├── theme.py, styles.py   Designs Hell, Dunkel, Gruvbox und App-Stile
    └── icons/                App-Symbol
```

Einstellungen liegen in `~/.config/konverter/settings.json`. LibreOffice arbeitet mit eigenen
Profilen in `~/.cache/konverter/` – so laufen mehrere Umwandlungen gleichzeitig, auch wenn du
LibreOffice gerade offen hast.

## Lizenz

GNU General Public License 3.0 (GPL 3.0), siehe [LICENSE](LICENSE). Realisiert von Andreas Rohr mit Claude AI.
