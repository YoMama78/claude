"""Welche Dateien die App kennt und in welche Formate sie umwandeln kann."""

from pathlib import Path

IMAGE, VIDEO, AUDIO, DOC = "image", "video", "audio", "document"

# Kamera-RAW-Formate: ORF (Olympus/OM System) und die übrigen gängigen gleich mit
RAW_EXT = {"orf", "dng", "cr2", "cr3", "nef", "arw", "rw2", "raf", "pef", "srw"}

INPUT_EXT = {
    IMAGE: {"png", "jpg", "jpeg", "jpe", "jfif", "webp", "avif", "heic", "heif", "jxl", "gif",
            "tif", "tiff", "bmp", "ico", "pdf", "svg"} | RAW_EXT,
    VIDEO: {"mp4", "m4v", "webm", "mkv", "mov", "avi", "gif", "rm", "rmvb", "rv", "mpg", "mpeg",
            "ts", "m2ts", "mts", "flv", "wmv", "3gp", "ogv", "vob"},
    AUDIO: {"mp3", "m4a", "m4b", "aac", "wav", "flac", "ogg", "oga", "opus", "aif", "aiff", "aifc",
            "ra", "ram", "rm", "wma", "ape", "alac", "mka", "ac3", "amr", "wv"},
}

# Dokumente über Pandoc: Endung → Pandoc-Leser. Was die installierte Pandoc-Version nicht
# lesen kann (z. B. pptx/xlsx erst in neueren Versionen), filtert die Engine heraus.
DOC_READERS = {
    "md": "markdown", "markdown": "markdown", "mkd": "markdown", "txt": "markdown",
    "docx": "docx", "odt": "odt", "rtf": "rtf", "epub": "epub",
    "html": "html", "htm": "html", "xhtml": "html",
    "tex": "latex", "latex": "latex", "rst": "rst", "org": "org", "typ": "typst",
    "textile": "textile", "wiki": "mediawiki", "mediawiki": "mediawiki", "dokuwiki": "dokuwiki",
    "adoc": "asciidoc", "asciidoc": "asciidoc", "dbk": "docbook", "ipynb": "ipynb",
    "fb2": "fb2", "opml": "opml", "man": "man",
}

# Office-Dateien, die LibreOffice im Hintergrund umwandelt
OFFICE_TEXT_EXT = {"doc", "docx", "docm", "dot", "dotx", "dotm", "odt", "ott", "fodt", "rtf",
                   "wpd", "wps", "pages", "sxw"}
SHEET_EXT = {"xlsx", "xlsm", "xlsb", "xls", "xlt", "xltx", "ods", "ots", "fods", "csv", "tsv",
             "numbers", "sxc"}
SLIDE_EXT = {"pptx", "pptm", "ppt", "pps", "ppsx", "pot", "potx", "odp", "otp", "fodp", "key", "sxi"}

TEXT, SHEET, SLIDES, PDF = "text", "sheet", "slides", "pdf"
SHEET_PREFIX, SLIDE_PREFIX, PDF_PREFIX = "sheet:", "slides:", "pdf:"

# PDF steht in zwei Reitern: Bilder (Seiten als Bilder) und Dokumente (Text, Word, ODT, OCR)
INPUT_EXT[DOC] = set(DOC_READERS) | OFFICE_TEXT_EXT | SHEET_EXT | SLIDE_EXT | {"pdf"}


def doc_category(path_or_ext) -> str:
    e = str(path_or_ext).lower()
    e = ext_of(e) if "." in e else e
    if e in SHEET_EXT:
        return SHEET
    if e in SLIDE_EXT:
        return SLIDES
    if e == "pdf":
        return PDF
    return TEXT

# Zielformate: Schlüssel → (Anzeigename, Dateiendung, Beschreibung)
IMAGE_TARGETS = {
    "png": ("PNG", "png", "Verlustfrei, mit Transparenz"),
    "jpg": ("JPG", "jpg", "Fotos, überall lesbar"),
    "webp": ("WebP", "webp", "Klein, fürs Web"),
    "avif": ("AVIF", "avif", "Sehr klein, modern"),
    "heic": ("HEIC", "heic", "Apple-Fotoformat"),
    "jxl": ("JPEG XL", "jxl", "Modern, auch verlustfrei"),
    "gif": ("GIF", "gif", "256 Farben, Animationen"),
    "tiff": ("TIFF", "tiff", "Druck und Archiv, mehrseitig"),
    "bmp": ("BMP", "bmp", "Unkomprimiert"),
    "ico": ("ICO", "ico", "Symbol, 16–256 px"),
    "pdf": ("PDF", "pdf", "Dokument, mehrere Bilder zusammen"),
}

VIDEO_TARGETS = {
    "mp4": ("MP4", "mp4", "H.264 + AAC, läuft überall"),
    "webm": ("WebM", "webm", "VP9 + Opus, fürs Web"),
    "mkv": ("MKV", "mkv", "H.264 + AAC im Matroska-Container"),
    "mov": ("MOV", "mov", "H.264 + AAC, QuickTime"),
    "avi": ("AVI", "avi", "MPEG-4 (Xvid) + MP3, für alte Geräte"),
    "gif": ("GIF", "gif", "Animiertes Bild ohne Ton"),
    "rm": ("Real Video", "rm", "RealVideo 2.0 + AC-3 (historisches Format)"),
}

AUDIO_TARGETS = {
    "mp3": ("MP3", "mp3", "Verlustbehaftet, überall lesbar"),
    "m4a": ("M4A", "m4a", "AAC im MP4-Container (Apple)"),
    "aac": ("AAC", "aac", "Reiner AAC-Datenstrom (ADTS)"),
    "wav": ("WAV", "wav", "Unkomprimiert (PCM 16 Bit)"),
    "flac": ("FLAC", "flac", "Verlustfrei komprimiert"),
    "ogg": ("OGG", "ogg", "Ogg Vorbis"),
    "opus": ("Opus", "opus", "Sehr effizient, modern"),
    "aiff": ("AIFF", "aiff", "Unkomprimiert (Apple)"),
    "ra": ("Real Audio", "ra", "RealAudio 1.0 – 8 kHz Mono, Telefonqualität"),
}

# Schlüssel → (Anzeigename, Endung, Beschreibung, Pandoc-Schreiber)
DOC_TARGETS = {
    "docx": ("Word (DOCX)", "docx", "Microsoft Word, LibreOffice", "docx"),
    "odt": ("OpenDocument (ODT)", "odt", "LibreOffice Writer", "odt"),
    "pdf": ("PDF", "pdf", "Zum Lesen und Drucken", "pdf"),
    "html": ("HTML", "html", "Webseite in einer Datei", "html5"),
    "epub": ("EPUB", "epub", "E-Book", "epub3"),
    "md": ("Markdown", "md", "GitHub-Markdown", "gfm"),
    "rtf": ("RTF", "rtf", "Rich Text, für alte Textprogramme", "rtf"),
    "txt": ("Reiner Text", "txt", "Ohne Formatierung", "plain"),
    "tex": ("LaTeX", "tex", "Für den Textsatz", "latex"),
    "typ": ("Typst", "typ", "Moderner Textsatz", "typst"),
    "rst": ("reStructuredText", "rst", "Python-Dokumentation", "rst"),
    "adoc": ("AsciiDoc", "adoc", "Technische Dokumentation", "asciidoc"),
    "org": ("Org", "org", "Emacs Org-Mode", "org"),
    "wiki": ("MediaWiki", "wiki", "Wikipedia-Syntax", "mediawiki"),
    "pptx": ("PowerPoint (PPTX)", "pptx", "Folien – jede Überschrift wird eine Folie", "pptx"),
    "doc": ("Word 97–2003 (DOC)", "doc", "Für sehr alte Office-Versionen (über LibreOffice)", None),
}

# Tabellen und Präsentationen: (Anzeigename, Endung, Beschreibung, LibreOffice-Filter)
SHEET_TARGETS = {
    "xlsx": ("Excel (XLSX)", "xlsx", "Microsoft Excel", "xlsx:Calc MS Excel 2007 XML"),
    "ods": ("OpenDocument (ODS)", "ods", "LibreOffice Calc", "ods"),
    "xls": ("Excel 97–2003 (XLS)", "xls", "Für sehr alte Office-Versionen", "xls:MS Excel 97"),
    "csv": ("CSV", "csv", "Text mit Kommas, UTF-8", None),
    "pdf": ("PDF", "pdf", "Zum Lesen und Drucken", "pdf:calc_pdf_Export"),
    "html": ("HTML", "html", "Webseite", "html:HTML (StarCalc)"),
}
# PDF → Dokument: (Anzeigename, Endung, Beschreibung)
PDF_TARGETS = {
    "docx": ("Word (DOCX)", "docx", "Bearbeitbar, mit Tabellen"),
    "odt": ("OpenDocument (ODT)", "odt", "Bearbeitbar, mit Tabellen"),
    "odt-layout": ("ODT – Layout wie Original", "odt", "Text in Rahmen (LibreOffice)"),
    "md": ("Markdown", "md", "Mit Überschriften und Tabellen"),
    "txt": ("Reiner Text", "txt", "Text in der Anordnung der Seite"),
    "ocr": ("Durchsuchbare PDF", "pdf", "Texterkennung für Scans"),
}

SLIDE_TARGETS = {
    "pptx": ("PowerPoint (PPTX)", "pptx", "Microsoft PowerPoint", "pptx:Impress MS PowerPoint 2007 XML"),
    "odp": ("OpenDocument (ODP)", "odp", "LibreOffice Impress", "odp"),
    "ppt": ("PowerPoint 97–2003 (PPT)", "ppt", "Für sehr alte Office-Versionen", "ppt:MS PowerPoint 97"),
    "pdf": ("PDF", "pdf", "Zum Zeigen und Drucken", "pdf:impress_pdf_Export"),
    "png": ("PNG je Folie", "png", "Jede Folie als eigenes Bild", None),
}

LOSSLESS_AUDIO = {"wav", "flac", "aiff"}

# Im Reiter Video zusätzlich: nur die Tonspur herauslösen
VIDEO_AUDIO_PREFIX = "audio:"

TARGETS = {IMAGE: IMAGE_TARGETS, VIDEO: VIDEO_TARGETS, AUDIO: AUDIO_TARGETS, DOC: DOC_TARGETS}
KINDS = (IMAGE, VIDEO, AUDIO, DOC)

TITLES = {IMAGE: "Bilder", VIDEO: "Video", AUDIO: "Audio", DOC: "Dokumente"}
ICONS = {IMAGE: "image-x-generic-symbolic", VIDEO: "video-x-generic-symbolic",
         AUDIO: "audio-x-generic-symbolic", DOC: "x-office-document-symbolic"}
CATEGORY_ICONS = {TEXT: "x-office-document-symbolic", SHEET: "x-office-spreadsheet-symbolic",
                  SLIDES: "x-office-presentation-symbolic", PDF: "x-office-document-symbolic"}
CATEGORY_TITLES = {TEXT: "Texte", SHEET: "Tabellen", SLIDES: "Präsentationen", PDF: "PDFs"}
CATEGORY_SINGULAR = {TEXT: "Text", SHEET: "Tabelle", SLIDES: "Präsentation", PDF: "PDF"}


def icon_for(path, kind):
    if kind == DOC:
        return CATEGORY_ICONS[doc_category(path)]
    return ICONS[kind]


def ext_of(path) -> str:
    return Path(path).suffix.lower().lstrip(".")


def kinds_for(path):
    """Alle Reiter, in die eine Datei passt (GIF und RM passen in zwei)."""
    e = ext_of(path)
    return [k for k in KINDS if e in INPUT_EXT[k]]


def target_info(kind, target):
    """(Name, Endung, Beschreibung) – auch für „audio:mp3“, „sheet:xlsx“ und „slides:pdf“."""
    if target.startswith(SHEET_PREFIX):
        return SHEET_TARGETS[target[len(SHEET_PREFIX):]][:3]
    if target.startswith(SLIDE_PREFIX):
        return SLIDE_TARGETS[target[len(SLIDE_PREFIX):]][:3]
    if target.startswith(PDF_PREFIX):
        return PDF_TARGETS[target[len(PDF_PREFIX):]]
    if target.startswith(VIDEO_AUDIO_PREFIX):
        name, ext, desc = AUDIO_TARGETS[target[len(VIDEO_AUDIO_PREFIX):]]
        return f"Nur Ton: {name}", ext, desc
    return TARGETS[kind][target][:3]


def target_keys(kind):
    keys = list(TARGETS[kind])
    if kind == VIDEO:
        keys += [VIDEO_AUDIO_PREFIX + k for k in AUDIO_TARGETS]
    if kind == DOC:
        keys += [SHEET_PREFIX + k for k in SHEET_TARGETS] + [SLIDE_PREFIX + k for k in SLIDE_TARGETS]
        keys += [PDF_PREFIX + k for k in PDF_TARGETS]
    return keys


def human_size(n: int) -> str:
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(size)} B"
            return f"{size:.1f} {unit}".replace(".", ",")
        size /= 1024
    return f"{n} B"
