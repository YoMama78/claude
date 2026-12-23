"""Bildfunktionen ohne Oberfläche: laden, zuschneiden, Größe ändern, drehen, freistellen, weichzeichnen, hochskalieren, speichern."""

import io
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter, ImageMath, ImageOps, features

from .config import DATA_DIR

MAX_PIXELS = 100_000_000
FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP", ".avif": "AVIF",
           ".tif": "TIFF", ".tiff": "TIFF"}
if not features.check("avif"):   # fehlt je nach Distribution, z. B. im Pillow-Paket von Fedora
    del FORMATS[".avif"]
SAVE_OPTIONS = {"JPEG": {"quality": 92}, "WEBP": {"quality": 92}, "AVIF": {"quality": 80},
                "TIFF": {"compression": "tiff_lzw"}}

VENV_PYTHON = DATA_DIR / "venv" / "bin" / "python"
MODEL = DATA_DIR / "isnet-general-use.onnx"
UPSCALER = DATA_DIR / "realesrgan" / "realesrgan-ncnn-vulkan"


class ImageError(Exception):
    """Fehler mit einer Meldung, die so in der App stehen kann."""


def load(path):
    try:
        with Image.open(path) as src:
            if src.width * src.height > MAX_PIXELS:
                raise ImageError("Das Bild ist zu groß (mehr als 100 Megapixel)")
            im = ImageOps.exif_transpose(src)
            # Neu geschrieben statt übernommen: das eingebettete Vorschaubild zeigt sonst weiter das unbeschnittene Foto
            exif = im.getexif().tobytes() if im.getexif() else None
            # Ein Farbprofil für Graustufen oder CMYK passt nicht mehr, sobald das Bild RGB ist
            icc = im.info.get("icc_profile") if im.mode in ("RGB", "RGBA", "P") else None
            if im.mode.startswith("I"):   # 16 Bit Graustufen
                im = im.convert("I").point(lambda v: v / 256).convert("L")
            im = im.convert("RGBA" if im.has_transparency_data else "RGB")
    except Image.DecompressionBombError:
        raise ImageError("Das Bild ist zu groß (mehr als 100 Megapixel)") from None
    except Image.UnidentifiedImageError:
        raise ImageError("Dieses Format kann die Bildwerkstatt nicht lesen") from None
    im.info = {k: v for k, v in (("exif", exif), ("icc_profile", icc)) if v}
    return im


def save(im, path):
    fmt = FORMATS.get(Path(path).suffix.lower())
    if fmt is None:
        raise ImageError("Bitte eine dieser Endungen angeben: " + ", ".join(FORMATS))
    if fmt == "JPEG" and im.mode == "RGBA":
        flat = Image.new("RGB", im.size, "white")
        flat.paste(im, mask=im.getchannel("A"))
        flat.info = im.info
        im = flat
    # Erst im Speicher fertigstellen: schlägt das Kodieren fehl, bleibt eine vorhandene Datei heil
    buf = io.BytesIO()
    im.save(buf, fmt, **im.info, **SAVE_OPTIONS.get(fmt, {}))
    Path(path).write_bytes(buf.getvalue())


def crop(im, sel):
    x, y, w, h = sel
    return im.crop((x, y, x + w, y + h))


def resize(im, width, height):
    return im.resize((width, height), Image.Resampling.LANCZOS)


def rotate(im, clockwise):
    return im.transpose(Image.Transpose.ROTATE_270 if clockwise else Image.Transpose.ROTATE_90)


def mirror(im, horizontal):
    return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT if horizontal else Image.Transpose.FLIP_TOP_BOTTOM)


def max_width(im):
    """Größte Breite, bei der das Bild im selben Seitenverhältnis unter MAX_PIXELS bleibt."""
    return max(im.width, int((MAX_PIXELS * im.width / im.height) ** 0.5))


def largest(size, ratio):
    """Größter mittiger Ausschnitt mit dem Seitenverhältnis ratio (Breite / Höhe)."""
    w = min(size[0], max(1, round(size[1] * ratio)))
    h = min(size[1], max(1, round(w / ratio)))
    return ((size[0] - w) // 2, (size[1] - h) // 2, w, h)


def _drag_ratio(sel, edges, dx, dy, size, ratio):
    """Wie drag() an Kanten, mit festem Seitenverhältnis: Gegenkante oder Mitte bleibt stehen."""
    def axis(start, length, low, high, delta, limit):
        """Fester Punkt, Richtung (0 = mittig), gewünschte und höchstens mögliche Länge."""
        if not (low or high):
            mid = start + length / 2
            return mid, 0, 0, 2 * min(mid, limit - mid)
        fixed = start + length if low else start
        reach = (start if low else start + length) + delta - fixed
        side = (1 if reach > 0 else -1) if reach else (-1 if low else 1)
        return fixed, side, abs(reach), limit - fixed if side > 0 else fixed

    fx, side_x, want_w, room_w = axis(sel[0], sel[2], "l" in edges, "r" in edges, dx, size[0])
    fy, side_y, want_h, room_h = axis(sel[1], sel[3], "o" in edges, "u" in edges, dy, size[1])
    width = min(max(want_w, want_h * ratio), room_w, room_h * ratio)
    w = min(max(1, round(width)), size[0])
    h = min(max(1, round(width / ratio)), size[1])
    x = round(fx + (side_x - 1) * w / 2)
    y = round(fy + (side_y - 1) * h / 2)
    return (min(max(x, 0), size[0] - w), min(max(y, 0), size[1] - h), w, h)


def drag(sel, edges, dx, dy, size, ratio=None):
    """Auswahl (x, y, b, h) verschieben (edges = "") oder an Kanten ziehen (l, r, o, u), begrenzt auf das Bild."""
    if edges and ratio:
        return _drag_ratio(sel, edges, dx, dy, size, ratio)
    x, y, w, h = sel
    if not edges:
        return (min(max(x + dx, 0), size[0] - w), min(max(y + dy, 0), size[1] - h), w, h)

    def axis(start, end, low, high, delta, limit):
        a = start + delta if low else start
        b = end + delta if high else end
        a, b = sorted((min(max(a, 0), limit), min(max(b, 0), limit)))
        if a == b:
            a, b = (a, a + 1) if a < limit else (a - 1, a)
        return a, b

    x0, x1 = axis(x, x + w, "l" in edges, "r" in edges, dx, size[0])
    y0, y1 = axis(y, y + h, "o" in edges, "u" in edges, dy, size[1])
    return (x0, y0, x1 - x0, y1 - y0)


def can_remove_background():
    return VENV_PYTHON.exists() and MODEL.exists()


def apply_mask(im, mask):
    out = im.convert("RGBA")
    out.putalpha(ImageChops.multiply(out.getchannel("A"), mask))
    return out


def blur_background(im, mask, strength):
    """Zeichnet alles außer dem Motiv weich; Stärke 1 bis 10, der Radius wächst mit der Bildgröße."""
    radius = max(im.size) * strength / 400
    rgb = im.convert("RGB")
    bg = ImageOps.invert(mask)
    blur = ImageFilter.GaussianBlur(radius)
    # Nur Hintergrundpixel verwischen und durch ihren Anteil teilen, sonst färbt das Motiv als Schein ab
    weight = bg.filter(blur)
    spread = ImageChops.multiply(rgb, Image.merge("RGB", [bg] * 3)).filter(blur)
    soft = Image.merge("RGB", [ImageMath.lambda_eval(lambda a: a["c"] * 255 / (a["w"] + (a["w"] == 0)),
                                                     c=c, w=weight).convert("L") for c in spread.split()])
    out = Image.composite(rgb, soft, mask)
    if im.mode == "RGBA":
        out.putalpha(im.getchannel("A"))
    out.info = im.info
    return out


def remove_background(im):
    return apply_mask(im, foreground_mask(im))


def foreground_mask(im):
    """Lässt das KI-Modell in seiner eigenen Python-Umgebung laufen, weil onnxruntime neuem Python hinterherhinkt."""
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "bild.png", Path(tmp) / "maske.png"
        # Das Modell arbeitet intern mit 1024 × 1024
        im.convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS).save(src, compress_level=1)
        script = Path(__file__).with_name("cutout.py")
        run = subprocess.run([VENV_PYTHON, "-I", script, MODEL, src, dst], capture_output=True, text=True, timeout=300)
        if run.returncode:
            print(run.stderr)
            raise ImageError("Freistellen fehlgeschlagen, Einzelheiten stehen im Terminal")
        with Image.open(dst) as mask:
            return mask.convert("L").resize(im.size, Image.Resampling.LANCZOS)


def can_upscale():
    return UPSCALER.exists() and (UPSCALER.parent / "models" / "realesrgan-x4plus.bin").exists()


def upscale(im, factor):
    """Vergrößert mit Real-ESRGAN auf der Grafikkarte (Vulkan). Das Modell kann nur 4×, für 2× wird danach halbiert."""
    w, h = im.width * factor, im.height * factor
    # shortcut: das Zwischenbild hat immer 16 × so viele Pixel; erst höher setzen, wenn Kacheln selbst zerlegt werden
    if im.width * im.height * 16 > MAX_PIXELS:
        raise ImageError("Das Bild ist zum Hochskalieren zu groß (höchstens 6 Megapixel)")
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = Path(tmp) / "bild.png", Path(tmp) / "gross.png"
        im.convert("RGB").save(src, compress_level=1)
        try:
            run = subprocess.run([UPSCALER, "-i", src, "-o", dst, "-m", UPSCALER.parent / "models", "-n", "realesrgan-x4plus"],
                                 capture_output=True, text=True, timeout=600)
        except subprocess.TimeoutExpired:
            raise ImageError("Hochskalieren dauerte zu lange und wurde abgebrochen") from None
        if run.returncode or not dst.exists():
            print(run.stderr)
            raise ImageError("Hochskalieren fehlgeschlagen, Einzelheiten stehen im Terminal")
        with Image.open(dst) as big:
            out = big.convert("RGB").resize((w, h), Image.Resampling.LANCZOS) if factor != 4 else big.convert("RGB")
    if im.mode == "RGBA":   # Transparenz kennt das Modell nicht, sie wird klassisch vergrößert
        out.putalpha(im.getchannel("A").resize((w, h), Image.Resampling.LANCZOS))
    out.info = im.info
    return out
