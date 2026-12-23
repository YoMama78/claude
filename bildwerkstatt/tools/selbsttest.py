#!/usr/bin/env python3
"""Selbsttest der Bildfunktionen, ohne Oberfläche: python3 tools/selbsttest.py"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image  # noqa: E402

from bildwerkstatt import image  # noqa: E402

tmp = tempfile.TemporaryDirectory()
d = Path(tmp.name)

# Handyfoto: liegt quer in der Datei, Orientierung 6 = im Uhrzeigersinn drehen
exif = Image.Exif()
exif[0x0112] = 6
exif[0x010F] = "Testkamera"
src = Image.new("RGB", (40, 20), "red")
src.paste("blue", (0, 0, 20, 20))
src.save(d / "foto.jpg", exif=exif, quality=95)
im = image.load(d / "foto.jpg")
assert im.size == (20, 40)
assert im.getpixel((10, 5))[2] > 200, "Blau gehört nach oben"

# Drehen, zuschneiden, Größe
assert image.rotate(im, True).size == (40, 20)
assert image.rotate(im, True).getpixel((35, 10))[2] > 200, "nach rechts: oben wird rechts"
assert image.rotate(im, False).getpixel((5, 10))[2] > 200, "nach links: oben wird links"
assert image.mirror(im, False).getpixel((10, 35))[2] > 200, "senkrecht: oben wird unten"
assert image.mirror(image.rotate(im, True), True).getpixel((5, 10))[2] > 200, "waagerecht: rechts wird links"
assert image.crop(im, (5, 10, 8, 12)).size == (8, 12)
assert image.resize(im, 200, 400).size == (200, 400)
assert image.max_width(im) ** 2 * 2 <= image.MAX_PIXELS

# Metadaten bleiben, die Orientierung nicht (sonst würde doppelt gedreht)
image.save(image.crop(im, (0, 0, 10, 10)), d / "neu.jpg")
out = Image.open(d / "neu.jpg").getexif()
assert out.get(0x010F) == "Testkamera" and out.get(0x0112, 1) == 1

# Das Vorschaubild im EXIF zeigt das unbeschnittene Foto und darf nicht mitkommen
ifd0 = b"\x01\0" + b"\x0f\x01\x02\0\x04\0\0\0Tst\0" + (26).to_bytes(4, "little")
ifd1 = b"\x02\0" + b"\x01\x02\x04\0\x01\0\0\0" + (56).to_bytes(4, "little") \
    + b"\x02\x02\x04\0\x01\0\0\0" + (9).to_bytes(4, "little") + b"\0\0\0\0"
raw = b"Exif\0\0II*\0\x08\0\0\0" + ifd0 + ifd1 + b"VORSCHAU!"
src.save(d / "vorschau.jpg", exif=raw)
assert b"VORSCHAU!" in (d / "vorschau.jpg").read_bytes()
image.save(image.load(d / "vorschau.jpg"), d / "ohne.jpg")
assert b"VORSCHAU!" not in (d / "ohne.jpg").read_bytes()

# Rahmen ziehen: verschieben, über den Rand, über die Gegenkante, nie leer
size = (100, 80)
assert image.drag((10, 10, 20, 20), "", 500, -500, size) == (80, 0, 20, 20)
assert image.drag((10, 10, 20, 20), "ru", 500, 5, size) == (10, 10, 90, 25)
assert image.drag((50, 50, 0, 0), "ru", -30, -20, size) == (20, 30, 30, 20)
assert image.drag((100, 80, 0, 0), "ru", 0, 0, size) == (99, 79, 1, 1)

# Festes Seitenverhältnis: Verhältnis stimmt, Rahmen bleibt im Bild, Gegenkante bleibt stehen
assert image.largest((100, 80), 1) == (10, 0, 80, 80)
assert image.largest((100, 80), 2) == (0, 15, 100, 50)
assert image.drag((10, 10, 20, 10), "ru", 20, 0, size, 2) == (10, 10, 40, 20)
assert image.drag((10, 10, 20, 10), "ru", 500, 500, size, 2) == (10, 10, 90, 45)
assert image.drag((50, 40, 20, 10), "lo", -20, 0, size, 2) == (30, 30, 40, 20)
assert image.drag((40, 40, 20, 10), "r", 20, 0, size, 2) == (40, 35, 40, 20)
assert image.drag((50, 40, 0, 0), "ru", -20, -4, size, 2) == (30, 30, 20, 10)
assert image.drag((10, 10, 20, 10), "", 500, 500, size, 2) == (80, 70, 20, 10)
for ratio in (16 / 9, 1, 2 / 3):
    for edges in ("l", "r", "o", "u", "lo", "lu", "ro", "ru"):
        for dx in range(-130, 131, 13):
            for dy in range(-130, 131, 13):
                x, y, w, h = image.drag((30, 20, 32, 18), edges, dx, dy, size, ratio)
                assert x >= 0 and y >= 0 and w >= 1 and h >= 1 and x + w <= 100 and y + h <= 80
                assert abs(w - h * ratio) <= 1 + ratio, (ratio, edges, dx, dy)

# Maske: vorhandene Durchsicht bleibt; JPG bekommt weißen Hintergrund
half = Image.new("L", im.size, 0)
half.paste(255, (0, 0, 20, 20))
cut = image.apply_mask(im, half)
assert cut.getpixel((10, 5))[3] == 255 and cut.getpixel((10, 35))[3] == 0
assert image.apply_mask(cut, Image.new("L", im.size, 255)).getpixel((10, 35))[3] == 0
# Unschärfe: Motiv bleibt Pixel für Pixel, Hintergrund wird glatt, ohne Schein vom Motiv
stripes = Image.new("RGB", (80, 60), "white")
for x in range(0, 80, 2):
    stripes.paste("black", (x, 0, x + 1, 60))
stripes.paste("red", (30, 20, 50, 40))
inner = Image.new("L", stripes.size, 0)
inner.paste(255, (30, 20, 50, 40))
soft = image.blur_background(stripes, inner, 5)
assert soft.size == stripes.size and soft.mode == "RGB"
assert soft.getpixel((40, 30)) == (255, 0, 0)
assert all(90 < v < 165 for v in soft.getpixel((10, 10))), soft.getpixel((10, 10))
r, g, b = soft.getpixel((28, 30))   # direkt neben dem roten Motiv: grau, nicht rötlich
assert abs(r - g) < 25 and abs(g - b) < 10, (r, g, b)
assert image.blur_background(cut, half, 3).getpixel((10, 35))[3] == 0, "Durchsicht bleibt"
image.save(cut, d / "frei.jpg")
assert min(Image.open(d / "frei.jpg").getpixel((10, 38))) > 240

# Alle Formate schreiben und wieder lesen
for ext in image.FORMATS:
    image.save(cut, d / f"alle{ext}")
    again = image.load(d / f"alle{ext}")
    assert again.size == cut.size, ext
    assert (again.mode == "RGBA") == (ext not in (".jpg", ".jpeg")), ext

# Besondere Farbarten
for mode in ("L", "LA", "P", "1", "CMYK", "I;16"):
    name = d / (f"art-{mode.replace(';', '')}" + (".tif" if mode == "CMYK" else ".png"))
    Image.new(mode, (9, 7)).save(name)
    assert image.load(name).mode in ("RGB", "RGBA"), mode
Image.new("I;16", (4, 4), 32768).save(d / "grau.png")
assert image.load(d / "grau.png").getpixel((0, 0)) == (128, 128, 128)

# Fehler: verständliche Meldung, vorhandene Datei bleibt heil
(d / "text.png").write_text("kein Bild")
for bad in (lambda: image.load(d / "text.png"), lambda: image.save(im, d / "ohne-endung")):
    try:
        bad()
    except image.ImageError:
        pass
    else:
        raise AssertionError("ImageError erwartet")
(d / "breit.webp").write_bytes(b"alt")
try:
    image.save(Image.new("RGB", (17000, 1)), d / "breit.webp")   # WebP kann höchstens 16383 Pixel
except Exception:  # noqa: BLE001
    pass
assert (d / "breit.webp").read_bytes() == b"alt"

try:   # Größenprüfung kommt vor dem Programm, klappt also auch ohne Einrichtung
    image.upscale(Image.new("RGB", (3000, 3000)), 2)
except image.ImageError:
    pass
else:
    raise AssertionError("ImageError erwartet")
skipped = []
if image.can_upscale():
    im = Image.new("RGBA", (40, 30), "blue")
    im.putpixel((0, 0), (255, 0, 0, 0))
    for factor in (2, 4):
        big = image.upscale(im, factor)
        assert big.size == (40 * factor, 30 * factor) and big.mode == "RGBA", (factor, big.size, big.mode)
        assert big.getpixel((20 * factor, 15 * factor))[2] > 200 and big.getpixel((0, 0))[3] < 50
else:
    skipped.append("Hochskalieren (Real-ESRGAN nicht eingerichtet, siehe install.sh)")

if image.can_remove_background():
    im = Image.new("RGB", (400, 300), "white")
    im.paste("red", (150, 100, 250, 200))
    cut = image.remove_background(im)
    assert cut.size == im.size and cut.mode == "RGBA"
    assert cut.getpixel((200, 150))[3] > 200 and cut.getpixel((10, 10))[3] < 50
    soft = image.blur_background(im, image.foreground_mask(im), 5)
    assert soft.mode == "RGB" and soft.getpixel((200, 150)) == (255, 0, 0)
else:
    skipped.append("Freistellen (Modell nicht eingerichtet, siehe install.sh)")
print("Alles in Ordnung." + "".join(f" ÜBERSPRUNGEN: {s}." for s in skipped))
