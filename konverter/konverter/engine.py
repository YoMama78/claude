"""Die eigentliche Umwandlung.

Dokumente laufen über Pandoc (PDF über typst, WeasyPrint, LaTeX oder wkhtmltopdf),
Office-Layouts, Tabellen und Präsentationen über LibreOffice im Hintergrund (headless).
Bilder laufen über ImageMagick (magick bzw. convert), PDF-Seiten über pdftoppm (poppler),
HEIC/AVIF und JPEG XL bei Bedarf über libheif (heif-enc/heif-dec) und libjxl (cjxl/djxl),
Kamera-RAW notfalls über darktable-cli oder rawtherapee-cli. Video und Audio laufen über ffmpeg.

Alles ist ohne GTK nutzbar (siehe tools/selbsttest.py).
"""

import json
import os
import queue
import re
import shutil
import signal
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .formats import (AUDIO, DOC, DOC_READERS, DOC_TARGETS, IMAGE, INPUT_EXT, OFFICE_TEXT_EXT, PDF,
                      PDF_PREFIX, PDF_TARGETS, RAW_EXT, SHEET, SHEET_PREFIX, SHEET_TARGETS, SLIDE_PREFIX,
                      SLIDE_TARGETS, SLIDES, VIDEO, VIDEO_AUDIO_PREFIX, doc_category, ext_of, target_info)
from .pdftext import xhtml_to_markdown

# Arbeitsordner für LibreOffice: nicht /tmp, damit auch ein Flatpak-LibreOffice herankommt
CACHE_DIR = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "konverter"

# LibreOffice-Filter für Textdokumente
LO_TEXT_FILTERS = {
    "docx": "docx:MS Word 2007 XML", "odt": "odt", "doc": "doc:MS Word 97",
    "rtf": "rtf:Rich Text Format", "pdf": "pdf:writer_pdf_Export",
    "txt": "txt:Text (encoded):UTF8", "html": "html:XHTML Writer File:UTF8",
}
# Ziele, bei denen LibreOffice das Layout von Office-Dateien erhält
LO_LAYOUT_TARGETS = {"docx", "odt", "doc", "rtf", "pdf"}

# PDF-Programme für Pandoc in der Reihenfolge, in der „Automatisch“ sie probiert
PDF_ENGINES = ["typst", "weasyprint", "xelatex", "lualatex", "tectonic", "pdflatex", "wkhtmltopdf"]
LATEX_ENGINES = {"xelatex", "lualatex", "tectonic", "pdflatex"}
HTML_ENGINES = {"weasyprint", "wkhtmltopdf"}


class ConvertError(Exception):
    pass


def out_dir_for(settings_data, job):
    """Zielordner nach den gespeicherten Einstellungen (neben dem Original oder fester Ordner)."""
    if settings_data.get("out_mode") == "folder":
        d = Path(settings_data.get("out_dir") or Path.home())
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise ConvertError(f"Zielordner lässt sich nicht anlegen: {e.strerror}") from e
    else:
        d = job.path.parent
    if not os.access(d, os.W_OK):
        raise ConvertError(f"Keine Schreibrechte in {d}")
    return d


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------------------
# Werkzeuge finden
# ---------------------------------------------------------------------------

# Name des Formats in ImageMagick je Zielformat
IM_NAME = {"png": "PNG", "jpg": "JPEG", "webp": "WEBP", "avif": "AVIF", "heic": "HEIC",
           "jxl": "JXL", "gif": "GIF", "tiff": "TIFF", "bmp": "BMP", "ico": "ICO", "pdf": "PDF"}
_IM_LINE = re.compile(r"^\s*([0-9A-Z][0-9A-Z-]*)\*?\s+(?:\S+\s+)?([r-][w-][+-])\s")


def _run_quiet(cmd, timeout=15):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.stdout + r.stderr
    except (OSError, subprocess.SubprocessError):
        return ""


class Tools:
    """Welche Programme installiert sind und was sie können."""

    def __init__(self):
        w = shutil.which
        self.ffmpeg = w("ffmpeg")
        self.ffprobe = w("ffprobe")
        self.im = [w("magick")] if w("magick") else ([w("convert")] if w("convert") else None)
        self.pdftoppm = w("pdftoppm")
        self.pdftotext = w("pdftotext")
        self.pdffonts = w("pdffonts")
        self.ocrmypdf = w("ocrmypdf")
        self.tess_langs = set()
        if w("tesseract"):
            out = _run_quiet([w("tesseract"), "--list-langs"])
            self.tess_langs = {ln.strip() for ln in out.splitlines()[1:] if ln.strip() and " " not in ln.strip()}
        self.heif_enc = w("heif-enc")
        self.heif_dec = w("heif-dec") or w("heif-convert")
        self.cjxl = w("cjxl")
        self.djxl = w("djxl")
        self.darktable = w("darktable-cli")
        self.rawtherapee = w("rawtherapee-cli")
        self.im_formats = {}
        self.encoders = set()
        self.ffmpeg_version = self.im_version = ""
        if self.im:
            out = _run_quiet(self.im + ["-list", "format"])
            for line in out.splitlines():
                m = _IM_LINE.match(line)
                if m:
                    self.im_formats[m.group(1)] = m.group(2)
            self.im_version = _first_line(_run_quiet(self.im + ["-version"]))
        if self.ffmpeg:
            for line in _run_quiet([self.ffmpeg, "-hide_banner", "-encoders"]).splitlines():
                parts = line.split()
                if len(parts) >= 2 and len(parts[0]) == 6 and parts[0][0] in "VAS":
                    self.encoders.add(parts[1])
            self.ffmpeg_version = _first_line(_run_quiet([self.ffmpeg, "-hide_banner", "-version"]))
        # Pandoc
        self.pandoc = w("pandoc")
        self.pandoc_version = ()
        self.pandoc_readers = set()
        self.pandoc_writers = set()
        if self.pandoc:
            first = _first_line(_run_quiet([self.pandoc, "--version"]))
            m = re.search(r"(\d+(?:\.\d+)*)", first)
            if m:
                self.pandoc_version = tuple(int(x) for x in m.group(1).split("."))
            self.pandoc_readers = set(_run_quiet([self.pandoc, "--list-input-formats"]).split())
            self.pandoc_writers = set(_run_quiet([self.pandoc, "--list-output-formats"]).split())
        self.pdf_engines = [e for e in PDF_ENGINES if w(e)]
        # LibreOffice (RPM/DEB oder Flatpak)
        self.lo = None
        self.lo_version = ""
        self.lo_flatpak = False
        for name in ("soffice", "libreoffice"):
            if w(name):
                self.lo = [w(name)]
                self.lo_version = _first_line(_run_quiet(self.lo + ["--version"], timeout=30))
                break
        if not self.lo and w("flatpak"):
            apps = _run_quiet([w("flatpak"), "list", "--app", "--columns=application"])
            if "org.libreoffice.LibreOffice" in apps:
                self.lo = [w("flatpak"), "run", "org.libreoffice.LibreOffice"]
                self.lo_version = "LibreOffice (Flatpak)"
                self.lo_flatpak = True
        if self.pandoc_version and self.pandoc_version < (3, 1, 2) and "typst" in self.pdf_engines:
            self.pdf_engines.remove("typst")  # erst ab Pandoc 3.1.2
        self.heic_heif_enc_ok = bool(self.heif_enc) and self._heif_enc_has("hevc", "x265")
        self.avif_heif_enc_ok = bool(self.heif_enc) and self._heif_enc_has("aom", "av1", "svt", "rav1e")

    def write_cache(self):
        """Merkt sich, welche Ziele gehen – die Nautilus-Erweiterung blendet den Rest aus."""
        from .formats import KINDS, target_keys
        data = {"lesbare_dokumente": self.doc_input_exts(), "ziele": {}}
        for kind in KINDS:
            data["ziele"][kind] = [k for k in target_keys(kind) if self.target_ok(kind, k)[0]]
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = CACHE_DIR / "formate.json.tmp"
            tmp.write_text(json.dumps(data, indent=1))
            tmp.replace(CACHE_DIR / "formate.json")
        except OSError:
            pass

    def _heif_enc_has(self, *names):
        out = _run_quiet([self.heif_enc, "--list-encoders"]).lower()
        if not out:
            return True  # alte Version ohne Liste – einfach versuchen
        return any(n in out for n in names)

    # --- ImageMagick ---
    def im_can_read(self, fmt):
        return self.im_formats.get(fmt.upper(), "---")[0] == "r"

    def im_can_write(self, fmt):
        return self.im_formats.get(fmt.upper(), "---")[1] == "w"

    def has(self, encoder):
        return encoder in self.encoders

    def first(self, *encoders):
        return next((e for e in encoders if e in self.encoders), None)

    # --- Was geht? (für den Dialog „Werkzeuge“ und vor dem Start) ---
    def image_target_ok(self, target):
        """(ok, Hinweis)"""
        if not self.im:
            return False, "ImageMagick fehlt"
        if self.im_can_write(IM_NAME[target]):
            return True, "ImageMagick"
        if target == "heic" and self.heic_heif_enc_ok:
            return True, "libheif (heif-enc)"
        if target == "avif" and self.avif_heif_enc_ok:
            return True, "libheif (heif-enc)"
        if target == "jxl" and self.cjxl:
            return True, "libjxl (cjxl)"
        hint = {
            "heic": "ImageMagick-heic bzw. HEVC-Encoder für libheif fehlt (RPM Fusion: libheif-freeworld)",
            "avif": "AVIF-Encoder fehlt (ImageMagick-heic oder libheif-tools)",
            "jxl": "JPEG-XL-Unterstützung fehlt (libjxl-utils)",
            "pdf": "PDF-Ausgabe in ImageMagick fehlt",
        }.get(target, "ImageMagick kann dieses Format nicht schreiben")
        return False, hint

    def target_ok(self, kind, target):
        if kind == IMAGE:
            return self.image_target_ok(target)
        if kind == DOC:
            return self.doc_target_ok(target)
        return self.av_target_ok(kind, target)

    def pandoc_reads(self, ext):
        return bool(self.pandoc) and DOC_READERS.get(ext) in self.pandoc_readers

    def doc_can_read(self, ext):
        cat = doc_category(ext)
        if cat == PDF:
            return bool(self.pdftotext or self.lo or self.ocrmypdf)
        if cat != "text":
            return bool(self.lo)
        return self.pandoc_reads(ext) or (ext in OFFICE_TEXT_EXT and bool(self.lo))

    def doc_input_exts(self):
        return sorted(e for e in INPUT_EXT[DOC] if self.doc_can_read(e))

    def pdf_engine(self, wanted="auto"):
        if wanted in self.pdf_engines:
            return wanted
        return self.pdf_engines[0] if self.pdf_engines else None

    def doc_target_ok(self, target):
        if target.startswith(PDF_PREFIX):
            key = target[len(PDF_PREFIX):]
            if key == "ocr":
                return (True, "ocrmypdf + Tesseract") if self.ocrmypdf else \
                    (False, "Für die Texterkennung fehlt ocrmypdf (Fedora: ocrmypdf tesseract-langpack-deu)")
            if key == "odt-layout":
                return (True, "LibreOffice") if self.lo else (False, "Dafür fehlt LibreOffice (libreoffice-writer)")
            if not self.pdftotext:
                return False, "pdftotext fehlt (Paket poppler-utils)"
            if key in ("docx", "odt") and not self.pandoc:
                return False, "Dafür fehlt Pandoc (Paket pandoc)"
            return True, "pdftotext" + (" + Pandoc" if key in ("docx", "odt") else "") + \
                (" · Scans mit ocrmypdf" if self.ocrmypdf else "")
        if target.startswith((SHEET_PREFIX, SLIDE_PREFIX)):
            if not self.lo:
                return False, "LibreOffice fehlt (Fedora: libreoffice-calc bzw. libreoffice-impress)"
            if target == SLIDE_PREFIX + "png" and not self.pdftoppm:
                return False, "Für Folienbilder fehlt pdftoppm (Paket poppler-utils)"
            return True, "LibreOffice"
        if target == "doc":
            return (True, "LibreOffice") if self.lo else (False, "Dafür fehlt LibreOffice (Paket libreoffice-writer)")
        if not self.pandoc:
            if self.lo and target in LO_TEXT_FILTERS:
                return True, "LibreOffice (nur Office-Dateien – Pandoc fehlt)"
            return False, "Pandoc fehlt (Paket pandoc)"
        if target == "pdf":
            eng = self.pdf_engine()
            if eng:
                return True, f"Pandoc + {eng}" + (" · Office-Dateien über LibreOffice" if self.lo else "")
            if self.lo:
                return True, "LibreOffice"
            return False, "Für PDF fehlt typst, WeasyPrint, LaTeX oder LibreOffice"
        writer = DOC_TARGETS[target][3]
        if writer not in self.pandoc_writers:
            return False, f"Pandoc {'.'.join(map(str, self.pandoc_version))} kann {writer} nicht schreiben"
        return True, "Pandoc"

    def av_target_ok(self, kind, target):
        if not self.ffmpeg:
            return False, "ffmpeg fehlt"
        if kind == AUDIO or target.startswith(VIDEO_AUDIO_PREFIX):
            t = target.split(":")[-1]
            need = {"mp3": ("libmp3lame", "libshine", "mp3_mf"), "m4a": ("aac", "libfdk_aac"),
                    "aac": ("aac", "libfdk_aac"), "wav": ("pcm_s16le",), "flac": ("flac",),
                    "ogg": ("libvorbis", "vorbis"), "opus": ("libopus", "opus"),
                    "aiff": ("pcm_s16be",), "ra": ("real_144",)}[t]
        else:
            need = {"mp4": ("libx264", "libopenh264", "mpeg4"), "mkv": ("libx264", "libopenh264", "mpeg4"),
                    "mov": ("libx264", "libopenh264", "mpeg4"), "webm": ("libvpx-vp9", "libvpx"),
                    "avi": ("mpeg4",), "gif": ("gif",), "rm": ("rv20", "rv10")}[target]
        enc = self.first(*need)
        if enc:
            return True, f"ffmpeg ({enc})"
        return False, f"ffmpeg ohne Encoder {need[0]} (RPM Fusion: ffmpeg)"


def _first_line(text):
    return text.strip().splitlines()[0] if text.strip() else ""


# ---------------------------------------------------------------------------
# Aufträge
# ---------------------------------------------------------------------------

class Job:
    WAITING, RUNNING, DONE, FAILED, CANCELLED = "wait", "run", "done", "fail", "cancel"

    def __init__(self, path, kind):
        self.path = Path(path)
        self.kind = kind
        self.state = Job.WAITING
        self.progress = None     # 0..1 oder None (unbestimmt)
        self.outputs = []
        self.message = ""
        self.group = None        # für „mehrere Bilder → eine PDF“
        self.row = None          # gehört der Oberfläche

    @property
    def size(self):
        try:
            return self.path.stat().st_size
        except OSError:
            return 0


def unique_path(folder: Path, stem: str, ext: str) -> Path:
    p = folder / f"{stem}.{ext}"
    i = 1
    while p.exists():
        p = folder / f"{stem}-{i}.{ext}"
        i += 1
    return p


class Converter:
    """Arbeitet Aufträge mit mehreren Threads ab und kann jederzeit abbrechen."""

    def __init__(self, tools: Tools):
        self.tools = tools
        self._procs = set()
        self._lock = threading.Lock()
        self._cancel = threading.Event()
        self.pool = None
        # Feste LibreOffice-Profile: parallel nutzbar und unabhängig von einem offenen LibreOffice
        self._lo_slots = queue.Queue()
        for i in range(4):
            self._lo_slots.put(i)

    # --- Prozesse ---
    def cancel(self):
        self._cancel.set()
        with self._lock:
            for p in list(self._procs):
                _kill(p)

    def _check(self):
        if self._cancel.is_set():
            raise Cancelled()

    def _run(self, cmd, on_line=None, cwd=None, timeout=None):
        """Startet ein Programm; Fehlerausgabe landet für die Meldung in einer Datei."""
        self._check()
        with tempfile.TemporaryFile(mode="w+") as err:
            try:
                # eigene Prozessgruppe: Abbrechen erwischt auch Kindprozesse (z. B. soffice.bin)
                proc = subprocess.Popen(cmd, stdout=subprocess.PIPE if on_line else subprocess.DEVNULL,
                                        stderr=err, stdin=subprocess.DEVNULL, text=True, cwd=cwd,
                                        start_new_session=True)
            except OSError as e:
                raise ConvertError(f"{Path(cmd[0]).name} lässt sich nicht starten: {e}") from e
            with self._lock:
                self._procs.add(proc)
            timed_out = threading.Event()
            timer = None
            if timeout:
                timer = threading.Timer(timeout, lambda: (timed_out.set(), _kill(proc)))
                timer.start()
            try:
                if on_line:
                    for line in proc.stdout:
                        on_line(line.strip())
                rc = proc.wait()
            finally:
                if timer:
                    timer.cancel()
                with self._lock:
                    self._procs.discard(proc)
            self._check()
            if timed_out.is_set():
                raise ConvertError(f"{Path(cmd[0]).name} hat nach {timeout // 60} Minuten nicht geantwortet")
            if rc != 0:
                err.seek(0)
                raise ConvertError(_short_error(err.read(), Path(cmd[0]).name))

    # --- Stapel ---
    def run_batch(self, jobs, opts_for, out_dir_for, parallel, on_update, on_finished):
        """Startet alle Aufträge im Hintergrund. on_update(job) und on_finished() kommen aus Threads."""
        self._cancel.clear()
        units = []
        groups = {}
        for job in jobs:
            if job.group is not None:
                groups.setdefault(job.group, []).append(job)
            else:
                units.append([job])
        units += list(groups.values())

        def work(unit):
            for j in unit:
                j.state, j.progress, j.outputs, j.message = Job.RUNNING, None, [], ""
                on_update(j)
            try:
                if self._cancel.is_set():
                    raise Cancelled()
                first = unit[0]
                opts = opts_for(first.kind)
                out_dir = out_dir_for(first)
                if len(unit) > 1:
                    outs = self.images_to_pdf([j.path for j in unit], opts, out_dir)
                elif first.kind == IMAGE:
                    outs = self.convert_image(first.path, opts, out_dir)
                elif first.kind == DOC:
                    outs = self.convert_doc(first.path, opts, out_dir)
                else:
                    def prog(f, _j=first):
                        _j.progress = f
                        on_update(_j)
                    outs = self.convert_av(first.path, first.kind, opts, out_dir, prog)
                for j in unit:
                    j.state, j.outputs, j.progress = Job.DONE, outs, 1.0
                    j.message = ", ".join(p.name + ("/" if p.is_dir() else "") for p in outs[:3]) + (" …" if len(outs) > 3 else "")
            except Cancelled:
                for j in unit:
                    j.state, j.message = Job.CANCELLED, "Abgebrochen"
            except ConvertError as e:
                for j in unit:
                    j.state, j.message = Job.FAILED, str(e)
            except Exception as e:  # noqa: BLE001 – Fehler gehört in die Zeile, nicht ins Terminal
                for j in unit:
                    j.state, j.message = Job.FAILED, f"Unerwarteter Fehler: {e}"
            for j in unit:
                on_update(j)

        def runner():
            with ThreadPoolExecutor(max_workers=max(1, int(parallel))) as pool:
                list(pool.map(work, units))
            on_finished()

        threading.Thread(target=runner, daemon=True).start()

    # -----------------------------------------------------------------------
    # Bilder
    # -----------------------------------------------------------------------

    def _prepare_image(self, src: Path, tmp: Path, multi_ok: bool, dpi: int):
        """Liefert Eingabedateien, die ImageMagick lesen kann (PDF → Seiten, RAW → TIFF …)."""
        t = self.tools
        e = ext_of(src)
        if e == "pdf":
            if not t.pdftoppm:
                raise ConvertError("Für PDF-Dateien fehlt pdftoppm (Paket poppler-utils)")
            prefix = tmp / f"seite-{abs(hash(str(src)))}"
            cmd = [t.pdftoppm, "-r", str(dpi), "-png"]
            if not multi_ok:
                pass
            self._run(cmd + [str(src), str(prefix)])
            pages = sorted(tmp.glob(prefix.name + "*.png"), key=lambda p: _page_no(p.stem))
            if not pages:
                raise ConvertError("Die PDF enthält keine Seiten")
            return pages
        if e in RAW_EXT and not t.im_can_read(e):
            out = tmp / f"raw-{src.stem}.tif"
            if t.darktable:
                self._run([t.darktable, str(src), str(out), "--core", "--conf", "plugins/imageio/format/tiff/bpp=8"])
            elif t.rawtherapee:
                self._run([t.rawtherapee, "-o", str(out), "-t", "-Y", "-c", str(src)])
            else:
                raise ConvertError("Für RAW-Dateien fehlt LibRaw in ImageMagick oder darktable/RawTherapee")
            return [out]
        if e in ("heic", "heif", "avif") and not t.im_can_read(e if e != "heif" else "heic"):
            if not t.heif_dec:
                raise ConvertError("Für HEIC/AVIF fehlt libheif (Paket libheif-tools)")
            out = tmp / f"heif-{src.stem}.png"
            self._run([t.heif_dec, str(src), str(out)])
            found = sorted(tmp.glob(f"heif-{src.stem}*.png"))
            return found or [out]
        if e == "jxl" and not t.im_can_read("JXL"):
            if not t.djxl:
                raise ConvertError("Für JPEG XL fehlt libjxl (Paket libjxl-utils)")
            out = tmp / f"jxl-{src.stem}.png"
            self._run([t.djxl, str(src), str(out)])
            return [out]
        return [src]

    def _im_options(self, target, o, animated_src):
        q = int(o.get("image_quality", 85))
        args = []
        if animated_src and target in ("gif", "webp"):
            args += ["-coalesce"]
        args += ["-auto-orient"]
        m = int(o.get("image_max", 0) or 0)
        if target == "ico":
            m = min(m or 256, 256)
        if m:
            args += ["-resize", f"{m}x{m}>"]
        if o.get("image_strip"):
            args += ["-strip"]
        if target in ("jpg", "bmp"):
            args += ["-background", "white", "-alpha", "remove", "-alpha", "off"]
        if target in ("jpg", "webp", "avif", "heic", "jxl"):
            args += ["-quality", str(q)]
        if target == "webp" and q >= 100:
            args += ["-define", "webp:lossless=true"]
        if target == "jpg":
            args += ["-sampling-factor", "4:2:0" if q < 90 else "4:4:4", "-interlace", "Plane"]
        if target == "tiff":
            args += ["-compress", "zip"]
        if target == "ico":
            # quadratisch auffüllen, dann alle passenden Symbolgrößen in eine Datei
            side = int(o.get("_ico_side") or m)
            sizes = [s for s in (256, 128, 64, 48, 32, 16) if s <= side] or [16]
            args += ["-background", "none", "-gravity", "center", "-extent", f"{side}x{side}",
                     "-define", "icon:auto-resize=" + ",".join(map(str, sizes))]
        if target == "gif" and not animated_src:
            args += ["-dither", "FloydSteinberg", "-colors", "256"]
        return args

    def _write_image(self, inputs, target, o, out: Path, animated_src=False, tmp: Path = None):
        t = self.tools
        single = target not in ("gif", "webp", "tiff", "pdf") or (target in ("gif", "webp") and not animated_src
                                                                   and len(inputs) == 1)
        ins = [f"{p}[0]" if single and ext_of(p) not in ("png",) else str(p) for p in inputs]
        if target == "ico":
            o = dict(o, _ico_side=self._ico_side(ins[0], o))
        opts = self._im_options(target, o, animated_src)
        if t.im and t.im_can_write(IM_NAME[target]):
            self._run(t.im + ins + opts + [f"{IM_NAME[target]}:{out}"])
            return
        # Umweg über PNG für libheif bzw. libjxl
        mid = tmp / f"zwischen-{out.stem}.png"
        self._run(t.im + [ins[0]] + [a for a in opts if a != "-quality"] + [f"PNG:{mid}"])
        q = str(int(o.get("image_quality", 85)))
        if target == "heic" and t.heic_heif_enc_ok:
            self._run([t.heif_enc, "-q", q, "-o", str(out), str(mid)])
        elif target == "avif" and t.avif_heif_enc_ok:
            self._run([t.heif_enc, "-A", "-q", q, "-o", str(out), str(mid)])
        elif target == "jxl" and t.cjxl:
            self._run([t.cjxl, str(mid), str(out), "-q", q])
        else:
            raise ConvertError(t.image_target_ok(target)[1])

    def _ico_side(self, inp, o):
        """Kantenlänge des Symbols: längste Bildseite, höchstens 256 bzw. die gewählte Maximalgröße."""
        cmd = (self.tools.im + ["identify"]) if Path(self.tools.im[0]).name == "magick" else \
            [shutil.which("identify") or "identify"]
        out = _run_quiet(cmd + ["-format", "%w %h\n", inp])
        try:
            w, h = map(int, out.split()[:2])
        except ValueError:
            return 256
        limit = min(int(o.get("image_max", 0) or 256), 256)
        return max(16, min(limit, max(w, h)))

    def convert_image(self, src: Path, o, out_dir: Path):
        target = o["image_target"]
        name, oext, _ = target_info(IMAGE, target)
        if not self.tools.im:
            raise ConvertError("ImageMagick fehlt")
        ok, hint = self.tools.image_target_ok(target)
        if not ok:
            raise ConvertError(hint)
        if ext_of(src) == "pdf" and target == "pdf":
            raise ConvertError("Die Datei ist schon eine PDF")
        outs = []
        with tempfile.TemporaryDirectory(prefix="konverter-") as tmpd:
            tmp = Path(tmpd)
            pages = self._prepare_image(src, tmp, True, int(o.get("pdf_dpi", 150)))
            animated = ext_of(src) in ("gif", "webp") and len(pages) == 1
            if len(pages) == 1 or target in ("tiff", "pdf"):
                out = unique_path(out_dir, src.stem, oext)
                self._write_image(pages, target, o, out, animated, tmp)
                outs.append(out)
            else:
                for i, page in enumerate(pages, 1):
                    out = unique_path(out_dir, f"{src.stem}-{i}", oext)
                    self._write_image([page], target, o, out, False, tmp)
                    outs.append(out)
        _check_written(outs)
        return outs

    def images_to_pdf(self, paths, o, out_dir: Path):
        """Mehrere Bilder (und PDFs) zu einer PDF in der Reihenfolge der Liste."""
        if not self.tools.im or not self.tools.im_can_write("PDF"):
            raise ConvertError(self.tools.image_target_ok("pdf")[1])
        with tempfile.TemporaryDirectory(prefix="konverter-") as tmpd:
            tmp = Path(tmpd)
            pages = []
            for p in paths:
                pages += [f"{x}[0]" if ext_of(x) != "png" else str(x)
                          for x in self._prepare_image(Path(p), tmp, True, int(o.get("pdf_dpi", 150)))]
            out = unique_path(out_dir, f"{Path(paths[0]).stem}-zusammen", "pdf")
            self._run(self.tools.im + pages + self._im_options("pdf", o, False) + [f"PDF:{out}"])
        _check_written([out])
        return [out]

    # -----------------------------------------------------------------------
    # Dokumente (Pandoc)
    # -----------------------------------------------------------------------

    def convert_doc(self, src: Path, o, out_dir: Path):
        cat = doc_category(src)
        if cat == SHEET:
            return self._convert_sheet(src, o, out_dir)
        if cat == SLIDES:
            return self._convert_slides(src, o, out_dir)
        if cat == PDF:
            return self._convert_pdf(src, o, out_dir)
        t = self.tools
        target = o["doc_target"]
        ok, hint = t.doc_target_ok(target)
        if not ok:
            raise ConvertError(hint)
        e = ext_of(src)
        if not t.doc_can_read(e):
            raise ConvertError(f".{e} lässt sich nicht lesen – dafür fehlt Pandoc bzw. LibreOffice")
        name, oext, _desc, _writer = DOC_TARGETS[target]
        if e == oext:
            raise ConvertError(f"Die Datei ist schon im Format {name}")
        office = e in OFFICE_TEXT_EXT and bool(t.lo)
        pandoc_reads = t.pandoc_reads(e)

        # 1. Office-Datei → Office/PDF direkt mit LibreOffice (Layout bleibt erhalten)
        if office and target in LO_TEXT_FILTERS and (
                (target in LO_LAYOUT_TARGETS and (o.get("doc_use_lo", True) or not pandoc_reads or target == "doc"))
                or not t.pandoc):
            return self._lo_deliver(src, LO_TEXT_FILTERS[target], out_dir)
        # 2. Pandoc → DOCX → LibreOffice (für DOC und für PDF ohne eigenes PDF-Programm)
        if target == "doc" or (target == "pdf" and not t.pdf_engine()):
            if not (t.lo and pandoc_reads):
                raise ConvertError("Dafür fehlt LibreOffice bzw. Pandoc")
            with self._workdir() as wd:
                mid = self._pandoc(src, DOC_READERS[e], "docx", o, wd)[0]
                return self._lo_deliver(mid, LO_TEXT_FILTERS[target], out_dir)
        # 3. Nur LibreOffice kann die Quelle lesen (DOC, WPD, Pages …): LibreOffice → DOCX → Pandoc
        if not pandoc_reads:
            with self._workdir() as wd:
                mid = self._lo_convert(src, LO_TEXT_FILTERS["docx"], wd)[0]
                return self._pandoc(mid, "docx", target, o, out_dir)
        # 4. Alles andere: Pandoc
        return self._pandoc(src, DOC_READERS[e], target, o, out_dir)

    def _pandoc(self, src: Path, reader, target, o, out_dir: Path):
        t = self.tools
        name, oext, _desc, writer = DOC_TARGETS[target]
        out = unique_path(out_dir, src.stem, oext)
        src = src.resolve()

        cmd = [t.pandoc, "-f", reader, str(src), "-o", str(out), "--standalone",
               "--resource-path", f"{src.parent}{os.pathsep}."]
        if target != "pdf":
            cmd += ["-t", writer]
        if o.get("doc_toc"):
            cmd += ["--toc"]
        if o.get("doc_number"):
            cmd += ["--number-sections"]
        if target in ("html", "epub"):
            cmd += ["--metadata", f"pagetitle={src.stem}"]
        if target == "html":
            cmd += ["--embed-resources"] if t.pandoc_version >= (3,) else ["--self-contained"]
        ref = o.get("doc_reference") or ""
        if target in ("docx", "odt", "pptx") and ref and ext_of(ref) == target and Path(ref).is_file():
            cmd += ["--reference-doc", ref]
        # Bilder aus Word, ODT, EPUB … in Textformate: in einen Ordner neben das Ergebnis
        media = None
        if reader in ("docx", "odt", "epub", "pptx", "ipynb") and target in (
                "md", "rst", "adoc", "org", "wiki", "tex", "typ", "txt"):
            media = out_dir / f"{out.stem}-medien"
            cmd += ["--extract-media", media.name]

        if target == "pdf" and t.pdf_engine(o.get("doc_pdf_engine", "auto")) == "typst":
            return self._pandoc_typst_pdf(cmd, src, out, o.get("doc_paper", "a4"))

        with tempfile.TemporaryDirectory(prefix="konverter-") as tmpd:
            if target == "pdf":
                cmd += self._pdf_args(o, Path(tmpd))
                if reader in ("docx", "odt", "epub", "pptx", "ipynb"):
                    # Bilder aus der Quelldatei für das PDF-Programm bereitlegen
                    cmd += ["--extract-media", str(Path(tmpd) / "medien")]
            try:
                # Relative Bildpfade gelten ab dem Ordner der Quelle; beim Herauslösen von Bildern
                # ab dem Zielordner, damit die Verweise im Ergebnis relativ bleiben
                self._run(cmd, cwd=str(out_dir if media else src.parent))
            except (ConvertError, Cancelled) as err:
                _remove(out)
                if isinstance(err, ConvertError) and ".sty' not found" in str(err):
                    raise ConvertError("Für PDF über LaTeX fehlen Pakete (Fedora: texlive-collection-latexrecommended) – "
                                       "oder typst bzw. WeasyPrint installieren") from err
                raise
        _check_written([out])
        return [out] + ([media] if media and media.is_dir() else [])

    def _pandoc_typst_pdf(self, cmd, src: Path, out: Path, paper_key="a4"):
        """PDF über typst: Pandoc schreibt .typ, typst setzt es – beides selbst aufgerufen.

        - Schrift fest vorgeben: ohne mainfont schreibt Pandocs Vorlage `font: ()`, was neuere
          typst-Versionen ablehnen. Libertinus Serif steckt in typst selbst, ist also immer da.
        - Sprache als Metadatum: Pandoc teilt de-DE dann in lang „de“ und region „DE“ auf.
        - Alle Bilder in den Arbeitsordner holen (absolute Pfade) und typst mit --root / starten,
          sonst sucht typst „/tmp/…“ relativ zum Projektordner und findet nichts.
        """
        typst = shutil.which("typst")
        paper = {"a4": "a4", "a5": "a5", "letter": "us-letter"}.get(paper_key, "a4")
        with tempfile.TemporaryDirectory(prefix="konverter-") as tmpd:
            tmp = Path(tmpd)
            typ = tmp / "dokument.typ"
            c = list(cmd)
            c[c.index("-o") + 1] = str(typ)
            c += ["-t", "typst", "-M", "lang=de-DE", "-V", "mainfont=Libertinus Serif",
                  "-V", f"papersize={paper}", "--extract-media", str(tmp / "medien")]
            try:
                self._run(c, cwd=str(src.parent))
                self._run([typst, "compile", "--root", "/", str(typ), str(out)], cwd=str(tmp))
            except (ConvertError, Cancelled):
                _remove(out)
                raise
        _check_written([out])
        return [out]

    # --- LibreOffice ---
    def _workdir(self):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        return _TempPath(tempfile.mkdtemp(prefix="arbeit-", dir=CACHE_DIR))

    def _lo_convert(self, src: Path, filt, workdir: Path, infilter=None):
        """Wandelt mit LibreOffice in workdir um und liefert die erzeugten Dateien."""
        if not self.tools.lo:
            raise ConvertError("LibreOffice fehlt")
        outdir = Path(tempfile.mkdtemp(prefix="lo-", dir=workdir))
        src = Path(src).resolve()
        if self.tools.lo_flatpak and not src.is_relative_to(workdir):
            # Ein Flatpak sieht weder das /tmp des Systems noch jeden Ordner: Quelle in den
            # Arbeitsordner (~/.cache/konverter) kopieren, der Name bleibt gleich
            inbox = Path(tempfile.mkdtemp(prefix="eingang-", dir=workdir))
            shutil.copy2(src, inbox / src.name)
            src = inbox / src.name
        slot = self._lo_slots.get()
        try:
            profile = CACHE_DIR / f"libreoffice-profil-{slot}"
            cmd = self.tools.lo + [f"-env:UserInstallation={profile.as_uri()}", "--headless", "--invisible",
                                   "--nologo", "--norestore", "--nodefault", "--nolockcheck"]
            if infilter:
                cmd += [f"--infilter={infilter}"]
            cmd += ["--convert-to", filt, "--outdir", str(outdir), str(src)]
            try:
                self._run(cmd, timeout=600)
            except ConvertError as e:
                if self.tools.lo_flatpak:
                    raise ConvertError(f"{e} – Flatpak-LibreOffice braucht Zugriff auf ~/.cache/konverter: "
                                       "flatpak override --user --filesystem=home org.libreoffice.LibreOffice") from e
                raise
        finally:
            self._lo_slots.put(slot)
        files = sorted(p for p in outdir.iterdir() if p.is_file() and p.stat().st_size > 0)
        if not files and infilter == "writer_pdf_import":
            raise ConvertError("LibreOffice konnte die PDF nicht öffnen – fehlt der PDF-Import? "
                               "(Fedora: libreoffice-pdfimport)")
        if not files:
            hint = (" – beim Flatpak-LibreOffice auch den Dateizugriff prüfen (siehe README)"
                    if self.tools.lo_flatpak else "")
            raise ConvertError("LibreOffice konnte die Datei nicht umwandeln (beschädigt, mit Passwort "
                               "geschützt oder Format unbekannt)" + hint)
        return files

    def _lo_deliver(self, src: Path, filt, out_dir: Path, infilter=None):
        with self._workdir() as wd:
            files = self._lo_convert(src, filt, wd, infilter)
            outs = []
            for f in files:
                dest = unique_path(out_dir, f.stem, f.suffix.lstrip("."))
                shutil.move(str(f), dest)
                outs.append(dest)
        return outs

    def _convert_sheet(self, src: Path, o, out_dir: Path):
        key = o.get("sheet_target", "xlsx")
        ok, hint = self.tools.doc_target_ok(SHEET_PREFIX + key)
        if not ok:
            raise ConvertError(hint)
        name, oext, _desc, filt = SHEET_TARGETS[key]
        e = ext_of(src)
        if e == oext:
            raise ConvertError(f"Die Datei ist schon im Format {name}")
        if key == "csv":
            # Komma, Anführungszeichen, UTF-8; -1 = jedes Tabellenblatt als eigene Datei (LibreOffice ≥ 7.2)
            filt = "csv:Text - txt - csv (StarCalc):44,34,76,1,,0,false,true,false,false,false"
            if o.get("sheet_all", True):
                filt += ",-1"
        infilter = None
        if e in ("csv", "tsv"):
            sep = 9 if e == "tsv" else _sniff_separator(src)
            # Semikolon = deutsche Tabelle: Zahlen wie 1.200,50 deutsch lesen (LCID 1031), sonst englisch
            lang = 1031 if sep == 59 else 1033
            infilter = f"CSV:{sep},34,76,1,,{lang}"
        return self._lo_deliver(src, filt, out_dir, infilter)

    # --- PDF → Dokument ---
    def _pdf_has_text(self, pdf: Path):
        out = _run_quiet([self.tools.pdftotext, "-l", "5", "-enc", "UTF-8", str(pdf), "-"], timeout=60)
        return len(re.sub(r"\s", "", out)) >= 25

    def _pdf_is_ocr(self, pdf: Path):
        """Textschicht aus einer Texterkennung (Tesseract/ocrmypdf)?"""
        return bool(self.tools.pdffonts) and "GlyphLessFont" in _run_quiet([self.tools.pdffonts, str(pdf)])

    def _ocr(self, src: Path, out: Path, o):
        t = self.tools
        if not t.ocrmypdf:
            raise ConvertError("Für die Texterkennung fehlt ocrmypdf (Fedora: ocrmypdf tesseract-langpack-deu)")
        lang = o.get("pdf_ocr_lang", "deu+eng")
        missing = [code for code in lang.split("+") if t.tess_langs and code not in t.tess_langs]
        if missing:
            pkg = " ".join(f"tesseract-langpack-{m}" for m in missing)
            raise ConvertError(f"Tesseract-Sprache fehlt: {', '.join(missing)} (Fedora: {pkg})")
        # --skip-text: nur Seiten ohne Text erkennen, vorhandenen Text unverändert lassen
        self._run([t.ocrmypdf, "-l", lang, "--skip-text", "--output-type", "pdf", str(src), str(out)])

    def _convert_pdf(self, src: Path, o, out_dir: Path):
        t = self.tools
        key = o.get("pdf_target", "docx")
        ok, hint = t.doc_target_ok(PDF_PREFIX + key)
        if not ok:
            raise ConvertError(hint)
        name, oext, _desc = PDF_TARGETS[key]
        if key == "ocr":
            out = unique_path(out_dir, f"{src.stem}-durchsuchbar", "pdf")
            try:
                self._ocr(src, out, o)
            except (ConvertError, Cancelled):
                _remove(out)
                raise
            _check_written([out])
            return [out]
        if key == "odt-layout":
            outs = self._lo_deliver(src, "odt", out_dir, infilter="writer_pdf_import")
            return outs
        with self._workdir() as wd:
            source = src
            has_text = self._pdf_has_text(src)
            mode = o.get("pdf_ocr", "auto")
            if mode == "always" or (mode == "auto" and not has_text):
                if t.ocrmypdf:
                    source = wd / "texterkennung.pdf"
                    self._ocr(src, source, o)
                elif not has_text:
                    raise ConvertError("Die PDF enthält keinen Text (Scan?) – für die Texterkennung fehlt "
                                       "ocrmypdf (Fedora: ocrmypdf tesseract-langpack-deu)")
            elif not has_text:
                raise ConvertError("Die PDF enthält keinen Text (Scan?) – Texterkennung in den Einstellungen "
                                   "auf „Automatisch“ stellen")
            ocr_layer = self._pdf_is_ocr(source)
            if key == "txt":
                out = unique_path(out_dir, src.stem, "txt")
                # Texterkennungs-Schichten haben gestauchte Wortbreiten: dort Lesereihenfolge statt Layout
                self._run([t.pdftotext, "-enc", "UTF-8"] + ([] if ocr_layer else ["-layout"]) + [str(source), str(out)])
                _check_written([out])
                return [out]
            bbox = wd / "woerter.html"
            self._run([t.pdftotext, "-bbox-layout", "-enc", "UTF-8", str(source), str(bbox)])
            md = xhtml_to_markdown(bbox.read_text(encoding="utf-8", errors="replace"), ocr=ocr_layer)
            if not md.strip():
                raise ConvertError("In der PDF wurde kein Text gefunden")
            if key == "md":
                out = unique_path(out_dir, src.stem, "md")
                out.write_text(md, encoding="utf-8")
                return [out]
            mdfile = wd / "text.md"
            mdfile.write_text(md, encoding="utf-8")
            out = unique_path(out_dir, src.stem, oext)
            cmd = [t.pandoc, "-f", "markdown-implicit_figures-auto_identifiers", str(mdfile), "-t", key,
                   "-o", str(out), "--metadata", "lang=de-DE"]
            ref = o.get("doc_reference") or ""
            if ref and ext_of(ref) == key and Path(ref).is_file():
                cmd += ["--reference-doc", ref]
            try:
                self._run(cmd)
            except (ConvertError, Cancelled):
                _remove(out)
                raise
            _check_written([out])
            return [out]

    def _convert_slides(self, src: Path, o, out_dir: Path):
        key = o.get("slide_target", "pdf")
        ok, hint = self.tools.doc_target_ok(SLIDE_PREFIX + key)
        if not ok:
            raise ConvertError(hint)
        name, oext, _desc, filt = SLIDE_TARGETS[key]
        if ext_of(src) == oext:
            raise ConvertError(f"Die Datei ist schon im Format {name}")
        if key != "png":
            return self._lo_deliver(src, filt, out_dir)
        # Folien als Bilder: über PDF und pdftoppm, damit wirklich jede Folie ein Bild wird
        with self._workdir() as wd:
            pdf = self._lo_convert(src, SLIDE_TARGETS["pdf"][3], wd)[0]
            self._run([self.tools.pdftoppm, "-r", str(int(o.get("pdf_dpi", 150))), "-png", str(pdf),
                       str(wd / "folie")])
            pages = sorted(wd.glob("folie*.png"), key=lambda p: _page_no(p.stem))
            outs = []
            for i, page in enumerate(pages, 1):
                dest = unique_path(out_dir, f"{src.stem}-{i}", "png")
                shutil.move(str(page), dest)
                outs.append(dest)
        if not outs:
            raise ConvertError("Die Präsentation enthält keine Folien")
        return outs

    def _pdf_args(self, o, tmp: Path):
        eng = self.tools.pdf_engine(o.get("doc_pdf_engine", "auto"))
        paper = o.get("doc_paper", "a4")
        args = [f"--pdf-engine={eng}", "-V", "lang=de-DE"]
        if eng in LATEX_ENGINES:
            args += ["-V", f"papersize={paper}", "-V", "geometry:margin=2.5cm"]
        elif eng in HTML_ENGINES:
            size = {"a4": "A4", "a5": "A5", "letter": "Letter"}.get(paper, "A4")
            css = tmp / "druck.css"
            css.write_text(
                f"@page {{ size: {size}; margin: 2cm; }}\n"
                "body { font-family: 'Cantarell', 'DejaVu Sans', sans-serif; font-size: 11pt; line-height: 1.45;"
                " max-width: none; margin: 0; padding: 0; }\n"
                "h1, h2, h3 { line-height: 1.2; } pre, code { font-size: 9.5pt; }\n"
                "table { border-collapse: collapse; } th, td { border: 1px solid #999; padding: 3px 6px; }\n"
                "img { max-width: 100%; }\n")
            # Bilder in die Zwischen-HTML einbetten, sonst findet das PDF-Programm sie nicht
            embed = "--embed-resources" if self.tools.pandoc_version >= (3,) else "--self-contained"
            args += ["--css", str(css), embed]
            if eng == "wkhtmltopdf":
                args += ["--pdf-engine-opt=--page-size", f"--pdf-engine-opt={size}",
                         "--pdf-engine-opt=--enable-local-file-access"]
        return args

    # -----------------------------------------------------------------------
    # Video und Audio
    # -----------------------------------------------------------------------

    def duration(self, src: Path):
        if not self.tools.ffprobe:
            return None
        out = _run_quiet([self.tools.ffprobe, "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(src)], timeout=30)
        try:
            d = float(out.strip().splitlines()[0])
            return d if d > 0 else None
        except (ValueError, IndexError):
            return None

    def _audio_args(self, t, o, in_video=False):
        tl = self.tools
        br = int(o.get("audio_bitrate", 192))
        args = []
        if t == "mp3":
            args += ["-c:a", tl.first("libmp3lame", "libshine", "mp3_mf"), "-b:a", f"{br}k"]
        elif t in ("m4a", "aac"):
            args += ["-c:a", tl.first("libfdk_aac", "aac"), "-b:a", f"{br}k"]
            args += ["-f", "adts"] if t == "aac" else ["-f", "ipod"]
        elif t == "wav":
            args += ["-c:a", "pcm_s16le"]
        elif t == "aiff":
            args += ["-c:a", "pcm_s16be"]
        elif t == "flac":
            args += ["-c:a", "flac", "-compression_level", "8"]
        elif t == "ogg":
            if tl.has("libvorbis"):
                args += ["-c:a", "libvorbis", "-b:a", f"{br}k"]
            else:
                args += ["-c:a", "vorbis", "-strict", "-2", "-ac", "2", "-b:a", f"{br}k"]
        elif t == "opus":
            args += ["-c:a", tl.first("libopus", "opus"), "-b:a", f"{min(br, 256)}k"]
            if not tl.has("libopus"):
                args += ["-strict", "-2"]
        elif t == "ra":
            # Mehr als RealAudio 1.0 (14,4 kbit/s, 8 kHz Mono) kann ffmpeg nicht schreiben
            return args + ["-c:a", "real_144", "-ar", "8000", "-ac", "1", "-f", "rm"]
        rate = int(o.get("audio_rate", 0) or 0)
        ch = int(o.get("audio_channels", 0) or 0)
        if rate:
            args += ["-ar", str(rate)]
        if ch:
            args += ["-ac", str(ch)]
        return args

    def _video_args(self, target, o):
        tl = self.tools
        qual = o.get("video_quality", "medium")
        idx = {"high": 0, "medium": 1, "small": 2}.get(qual, 1)
        h = int(o.get("video_height", 0) or 0)
        noaudio = bool(o.get("video_noaudio"))
        mod = 4 if target == "rm" else 2
        if h:
            f = f"min(1\\,{h}/ih)"
            scale = f"scale=trunc(iw*{f}/{mod})*{mod}:trunc(ih*{f}/{mod})*{mod}"
        else:
            scale = f"scale=trunc(iw/{mod})*{mod}:trunc(ih/{mod})*{mod}"

        if target == "gif":
            fps = int(o.get("gif_fps", 12))
            width = "min(iw\\,640)" if not h else f"trunc(iw*{f}/2)*2"
            vf = (f"fps={fps},scale={width}:-2:flags=lanczos,split[a][b];"
                  "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4")
            return ["-map", "0:v:0", "-an", "-vf", vf, "-loop", "0"]

        args = ["-map", "0:v:0"] + ([] if noaudio else ["-map", "0:a:0?"]) + ["-sn", "-dn"]
        vf = [scale, "setsar=1"]
        if target in ("mp4", "mkv", "mov"):
            enc = tl.first("libx264", "libopenh264", "mpeg4")
            if enc == "libx264":
                args += ["-c:v", enc, "-preset", "medium", "-crf", str((18, 23, 28)[idx])]
            elif enc == "libopenh264":
                args += ["-c:v", enc, "-b:v", ("8M", "4M", "1500k")[idx]]
            else:
                args += ["-c:v", "mpeg4", "-q:v", str((2, 4, 7)[idx])]
            args += ["-pix_fmt", "yuv420p"]
            if not noaudio:
                args += ["-c:a", tl.first("libfdk_aac", "aac"), "-b:a", ("192k", "160k", "128k")[idx]]
            if target in ("mp4", "mov"):
                args += ["-movflags", "+faststart"]
        elif target == "webm":
            if tl.has("libvpx-vp9"):
                args += ["-c:v", "libvpx-vp9", "-crf", str((28, 33, 38)[idx]), "-b:v", "0",
                         "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"]
            else:
                args += ["-c:v", "libvpx", "-b:v", ("6M", "3M", "1M")[idx]]
            args += ["-pix_fmt", "yuv420p"]
            if not noaudio:
                a = tl.first("libopus", "libvorbis")
                args += ["-c:a", a, "-b:a", ("160k", "128k", "96k")[idx]]
        elif target == "avi":
            args += ["-c:v", "mpeg4", "-vtag", "XVID", "-q:v", str((2, 4, 7)[idx])]
            if not noaudio:
                a = tl.first("libmp3lame", "ac3")
                args += ["-c:a", a, "-b:a", ("224k", "192k", "128k")[idx]]
        elif target == "rm":
            args += ["-c:v", tl.first("rv20", "rv10"), "-q:v", str((2, 5, 9)[idx])]
            if not noaudio:
                args += ["-c:a", "ac3", "-b:a", ("192k", "160k", "128k")[idx]]
        return args + ["-vf", ",".join(vf)]

    def convert_av(self, src: Path, kind, o, out_dir: Path, on_progress=None):
        tl = self.tools
        target = o["video_target"] if kind == VIDEO else o["audio_target"]
        ok, hint = tl.av_target_ok(kind, target)
        if not ok:
            raise ConvertError(hint)
        _, oext, _ = target_info(kind, target)
        out = unique_path(out_dir, src.stem, oext)
        dur = self.duration(src)
        cmd = [tl.ffmpeg, "-hide_banner", "-nostdin", "-y", "-i", str(src)]
        if kind == AUDIO or target.startswith(VIDEO_AUDIO_PREFIX):
            cmd += ["-map", "0:a:0", "-vn", "-sn", "-dn"] + self._audio_args(target.split(":")[-1], o)
        else:
            cmd += self._video_args(target, o)
        cmd += ["-progress", "pipe:1", "-nostats", str(out)]

        def on_line(line):
            if not on_progress or not dur:
                return
            key, _, val = line.partition("=")
            if key in ("out_time_us", "out_time_ms") and val.strip().lstrip("-").isdigit():
                on_progress(max(0.0, min(1.0, int(val) / 1e6 / dur)))

        try:
            self._run(cmd, on_line)
        except (ConvertError, Cancelled) as e:
            _remove(out)
            if isinstance(e, ConvertError) and "matches no streams" in str(e):
                raise ConvertError("Die Datei hat keine passende Spur (kein Ton bzw. kein Bild)") from e
            raise
        _check_written([out])
        return [out]


# ---------------------------------------------------------------------------

class _TempPath(type(Path())):
    """Pfad, der als Kontextmanager seinen Ordner am Ende wieder löscht."""

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        shutil.rmtree(self, ignore_errors=True)
        return False


def _kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except (OSError, ProcessLookupError):
        try:
            proc.terminate()
        except OSError:
            pass


def _sniff_separator(path):
    """Trennzeichen einer CSV erraten – deutsche Excel-Exporte nutzen Semikolon."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = "".join(f.readline() for _ in range(5))
    except OSError:
        return 44
    counts = {59: head.count(";"), 44: head.count(","), 9: head.count("\t")}
    best = max(counts, key=counts.get)
    return best if counts[best] else 44


def _page_no(stem):
    m = re.search(r"-(\d+)$", stem)
    return int(m.group(1)) if m else 0


def _remove(p: Path):
    try:
        p.unlink()
    except OSError:
        pass


def _check_written(paths):
    for p in paths:
        if p.is_dir():
            continue
        if not p.exists() or p.stat().st_size == 0:
            _remove(p)
            raise ConvertError("Es wurde keine Datei geschrieben")


_NOISE = re.compile(r"^(Input|Output|Stream|Duration|Metadata|  |\s*encoder|\s*major_brand|frame=|size=|"
                    r"Press|Conversion failed|Error opening output files|Exiting)")


def _short_error(text, prog):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not _NOISE.match(ln)]
    errors = [ln for ln in lines if ln.lower().startswith("error:")]
    if errors:
        # typst & Co.: „error: …“ sagt, was los ist – die Quelltextzeile danach nur als Zusatz
        msg = errors[0]
    else:
        msg = " · ".join(lines[-2:]) if lines else f"{prog} hat einen Fehler gemeldet"
    msg = re.sub(r"\[[^\]]*@ 0x[0-9a-f]+\]\s*", "", msg)
    return msg[:300]


def default_workers():
    return max(1, min(4, (os.cpu_count() or 2) // 2))
