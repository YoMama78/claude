"""Welche Dateien die App kennt und in welche Formate sie umwandeln kann."""

from pathlib import Path

IMAGE, VIDEO, AUDIO = "image", "video", "audio"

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

LOSSLESS_AUDIO = {"wav", "flac", "aiff"}

# Im Reiter Video zusätzlich: nur die Tonspur herauslösen
VIDEO_AUDIO_PREFIX = "audio:"

TARGETS = {IMAGE: IMAGE_TARGETS, VIDEO: VIDEO_TARGETS, AUDIO: AUDIO_TARGETS}

TITLES = {IMAGE: "Bilder", VIDEO: "Video", AUDIO: "Audio"}
ICONS = {IMAGE: "image-x-generic-symbolic", VIDEO: "video-x-generic-symbolic",
         AUDIO: "audio-x-generic-symbolic"}


def ext_of(path) -> str:
    return Path(path).suffix.lower().lstrip(".")


def kinds_for(path):
    """Alle Reiter, in die eine Datei passt (GIF und RM passen in zwei)."""
    e = ext_of(path)
    return [k for k in (IMAGE, VIDEO, AUDIO) if e in INPUT_EXT[k]]


def target_info(kind, target):
    """(Name, Endung, Beschreibung) – auch für „audio:mp3“ im Reiter Video."""
    if target.startswith(VIDEO_AUDIO_PREFIX):
        name, ext, desc = AUDIO_TARGETS[target[len(VIDEO_AUDIO_PREFIX):]]
        return f"Nur Ton: {name}", ext, desc
    return TARGETS[kind][target]


def target_keys(kind):
    keys = list(TARGETS[kind])
    if kind == VIDEO:
        keys += [VIDEO_AUDIO_PREFIX + k for k in AUDIO_TARGETS]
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
