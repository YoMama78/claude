# Changelog – Konverter

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

## [Unveröffentlicht]

### Geändert
- Screenshots in der README mit der aktuellen Version neu aufgenommen; an der App selbst ändert sich nichts.

## [1.4.1] – 2026-12-15

### Geändert
- Über-Dialog überarbeitet: Entwickler „Andreas Rohr“, Lizenz GPL 3.0, kein Copyright-Vermerk mehr, Knopf „Quellcode auf GitHub“ unter Details, ausführlicher Beschreibungstext unter Details und der Hinweis, dass die App mit Claude AI realisiert wurde (Details und Credits).
- Lizenzdatei `LICENSE` mit dem Text der GNU GPL 3.0 hinzugefügt; README mit Abschnitt „Lizenz“.

## [1.4.0] – 2026-12-15

### Neu
- **PDF → Dokument** im Reiter Dokumente (vierte Art neben Texten, Tabellen und Präsentationen): Word (DOCX) und ODT als bearbeitbarer Text mit Überschriften, Listen und Tabellen, „ODT – Layout wie Original“ über LibreOffice, Markdown, reiner Text und durchsuchbare PDF.
- **Texterkennung für Scans** mit ocrmypdf und Tesseract: „Automatisch“ erkennt PDFs ohne Text und schaltet die Erkennung vor; „Bei jeder PDF“ erfasst auch einzelne gescannte Seiten in sonst normalen PDFs. Sprache Deutsch, Englisch oder beides.
- Überschriften (über die Schriftgröße), Absätze mit zusammengefügter Silbentrennung, Aufzählungen und Tabellen werden aus den Wortpositionen der PDF wiederhergestellt; Seitenzahlen am unteren Rand fallen weg.
- Kontextmenü: PDFs bieten die Dokument-Ziele und „Seiten als PNG/JPG/WebP“ bzw. „TIFF (mehrseitig)“.
- Werkzeuge-Dialog zeigt ocrmypdf mit den installierten Tesseract-Sprachen; Installationsskript installiert ocrmypdf, die deutsche und englische Sprachdatei und den PDF-Import von LibreOffice.

### Geändert
- PDFs, die nicht in den gerade offenen Reiter passen, landen jetzt im Reiter Dokumente statt Bilder.

## [1.3.0] – 2026-12-15

### Neu
- **Kontextmenü in Nautilus:** Rechtsklick auf Dateien → „Umwandeln in“ → Zielformat. Das Menü zeigt nur Formate, die zur Auswahl passen und auf dem Rechner funktionieren; bei Videos zusätzlich „Nur Ton: MP3/M4A/FLAC/WAV/Opus“, bei mehreren Bildern „Eine PDF aus allen Bildern“. „Im Konverter öffnen …“ öffnet die App mit der Auswahl.
- Umwandeln ohne Fenster: `konverter --ziel bild:webp DATEI…` (auch im Terminal). Es gelten die in der App gespeicherten Einstellungen; Start und Ergebnis erscheinen als Benachrichtigung mit dem Knopf „Im Ordner zeigen“, der die neuen Dateien in Nautilus markiert.
- Installationsskript installiert nautilus-python und richtet die Erweiterung ein; `uninstall.sh` entfernt sie wieder.

### Geändert
- Die App merkt sich beim Start in `~/.cache/konverter/formate.json`, welche Zielformate gehen – daraus baut die Nautilus-Erweiterung ihr Menü, ohne selbst Programme abzufragen.

## [1.2.2] – 2026-12-15

### Behoben
- PDF über typst schlug fehl („font: font“ – Error producing PDF): Pandocs typst-Vorlage schreibt ohne Schriftangabe eine leere Schriftliste, die neuere typst-Versionen ablehnen. Die App gibt jetzt Libertinus Serif vor (steckt in typst selbst, ist also immer vorhanden).
- PDF über typst aus Word-Dateien mit Bildern schlug fehl: typst liest absolute Pfade relativ zu seinem Projektordner und fand die herausgelösten Bilder nicht. Die App ruft typst jetzt selbst mit `--root /` auf und holt alle Bilder – auch die aus Markdown und HTML – vorher in ihren Arbeitsordner.
- Sprache für typst wird als „de“ plus Region „DE“ übergeben statt „de-DE“, das typst ebenfalls abgelehnt hätte.

### Geändert
- Fehlermeldungen zeigen die eigentliche „error:“-Zeile des Programms statt der letzten Ausgabezeilen.

## [1.2.1] – 2026-12-15

### Behoben
- Mit LibreOffice als Flatpak schlugen Umwandlungen fehl, wenn die Datei in einem Ordner lag, den das Flatpak nicht sieht (z. B. `/tmp`). Die App kopiert die Datei jetzt vorher in ihren Arbeitsordner `~/.cache/konverter` und gibt bei Fehlern einen Hinweis zur Flatpak-Freigabe.
- `tools/selbsttest.py` brach mit Flatpak-LibreOffice ab: Die Testdateien liegen jetzt unter `~/.cache/konverter/selbsttest-…` statt in `/tmp`, die DOC-Testdatei entsteht über die App-Engine, und ein Fehler dabei bricht den Test nicht mehr ab. Der Test zeigt außerdem die Versionen von Pandoc und LibreOffice an.

## [1.2.0] – 2026-12-15

### Neu
- Reiter Dokumente kann jetzt auch **Tabellen** (Excel XLSX/XLS/XLSB, ODS, CSV, TSV, Numbers) und **Präsentationen** (PowerPoint PPTX/PPT/PPS, ODP, Keynote) umwandeln – über LibreOffice im Hintergrund.
- Getrennte Zielformate für Texte, Tabellen und Präsentationen; gemischte Listen werden in einem Lauf passend umgewandelt.
- Tabellen → XLSX, XLS, ODS, CSV, PDF, HTML; CSV wahlweise mit jedem Tabellenblatt als eigener Datei oder nur dem ersten Blatt.
- Präsentationen → PPTX, PPT, ODP, PDF oder PNG-Bild je Folie.
- Texte: neues Ziel Word 97–2003 (DOC); alte und fremde Formate wie DOC, DOTX, WordPerfect, Works und Pages werden gelesen.
- Schalter „Layout mit LibreOffice erhalten“: Word-, ODT- und RTF-Dateien behalten beim Umwandeln nach DOCX, ODT, DOC, RTF und PDF Layout, Kopfzeilen und Seitenumbrüche. Ausgeschaltet übernimmt Pandoc mit der Formatvorlage.
- Deutsche CSV-Dateien mit Semikolon werden erkannt, Zahlen wie 1.200,50 richtig gelesen.
- Ohne eigenes PDF-Programm für Pandoc entstehen PDFs aus Texten über LibreOffice.
- Werkzeuge-Dialog zeigt LibreOffice und getrennt, welche Texte, Tabellen und Präsentationen lesbar sind; Installationsskript installiert LibreOffice, falls es fehlt.

### Geändert
- LibreOffice läuft mit eigenen Profilen in `~/.cache/konverter/`, damit mehrere Umwandlungen gleichzeitig gehen und ein geöffnetes LibreOffice nicht stört. `uninstall.sh --alles` entfernt sie mit.
- Abbrechen beendet jetzt auch Kindprozesse (z. B. `soffice.bin`); ein hängendes LibreOffice wird nach 10 Minuten beendet.

## [1.1.0] – 2026-12-15

### Neu
- Reiter **Dokumente** auf Basis von Pandoc: Word (DOCX), ODT, PDF, HTML, EPUB, Markdown, RTF, reiner Text, LaTeX, Typst, reStructuredText, AsciiDoc, Org, MediaWiki und PowerPoint schreiben; liest u. a. DOCX, ODT, RTF, EPUB, Markdown, TXT, HTML, LaTeX, Org, Jupyter und CSV – je nachdem, was die installierte Pandoc-Version kann.
- Einstellungen für Dokumente: Inhaltsverzeichnis, nummerierte Überschriften, eigene Formatvorlage für Word/ODT/PowerPoint, PDF-Programm (typst, WeasyPrint, LaTeX, wkhtmltopdf oder automatisch) und Papierformat.
- Bilder aus Word, ODT und EPUB landen beim Umwandeln in Textformate in einem Ordner `name-medien` neben dem Ergebnis; in PDFs und HTML-Dateien werden Bilder eingebettet.
- Dialog „Werkzeuge und Formate“ zeigt Pandoc, die gefundenen PDF-Programme und alle lesbaren Dokument-Endungen.
- Tastenkürzel Alt+4 für den neuen Reiter; „Öffnen mit“ kennt jetzt auch Dokumente.
- Installationsskript installiert Pandoc und typst bzw. WeasyPrint mit.

### Geändert
- Kürzere Beschriftung bei „Maximale Größe“, damit die Auswahl nicht abgeschnitten wird.

## [1.0.0] – 2026-12-15

### Neu
- Erste Version: Bilder, Videos und Audiodateien umwandeln, in drei Reitern mit eigenen Einstellungen.
- Bilder: PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO und PDF schreiben; zusätzlich SVG und Kamera-RAW (u. a. ORF) lesen. Qualität, maximale Größe, Metadaten entfernen, mehrere Bilder zu einer PDF, PDFs seitenweise zu Bildern.
- Video: MP4, WebM, MKV, MOV, AVI, GIF und Real Video schreiben; Qualität, Auflösung, Ton entfernen, GIF-Bildrate; Tonspur als Audiodatei herauslösen.
- Audio: MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF und Real Audio schreiben; Bitrate, Abtastrate, Kanäle.
- Fortschritt je Datei, mehrere Umwandlungen gleichzeitig, Abbrechen; vorhandene Dateien werden nie überschrieben.
- Speichern neben dem Original oder in einem gewählten Ordner; Ergebnis öffnen oder im Ordner zeigen.
- Dialog „Werkzeuge und Formate“ zeigt, welche Programme installiert sind und welche Formate gehen, mit Befehlen zum Nachinstallieren.
- Drag & Drop (auch Ordner), „Öffnen mit“ im Dateimanager, Aufruf mit Dateien im Terminal.
- Designs Hell, Dunkel und Gruvbox (Standard) wie in FritzInfo, der LED-Steuerung und Keep-Notizen; App-Stile mit Vorrang vor einem eigenen `gtk.css`.
- `tools/selbsttest.py` prüft alle Umwandlungen ohne Oberfläche.
