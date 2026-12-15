# Changelog – Konverter

Alle Änderungen an der App. Format nach [Keep a Changelog](https://keepachangelog.com/de/1.1.0/).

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
