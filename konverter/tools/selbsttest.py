#!/usr/bin/env python3
"""Selbsttest ohne Oberfläche: erzeugt Beispieldateien und wandelt sie in alle Zielformate um.

Aufruf:  python3 tools/selbsttest.py [Ordner]
Zeigt je Zielformat OK, FEHLT (Werkzeug nicht installiert) oder FEHLER.
"""

import subprocess
import sys
import tempfile
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from konverter import formats  # noqa: E402
from konverter.config import DEFAULTS  # noqa: E402
from konverter.engine import CACHE_DIR, Converter, ConvertError, Job, Tools  # noqa: E402


def make_samples(d: Path, tools: Tools, conv: Converter):
    s = {}
    im = tools.im
    if im:
        subprocess.run(im + ["-size", "320x200", "gradient:#b8bb26-#458588", "-fill", "#fb4934",
                             "-draw", "circle 160,100 160,40", str(d / "bild.png")], check=True)
        subprocess.run(im + [str(d / "bild.png"), "-quality", "90", str(d / "foto.jpg")], check=True)
        subprocess.run(im + ["-delay", "20", "-size", "64x64", "xc:red", "xc:green", "xc:blue",
                             "-loop", "0", str(d / "anim.gif")], check=True)
        s["bild.png"] = formats.IMAGE
        s["foto.jpg"] = formats.IMAGE
        s["anim.gif"] = formats.IMAGE
        if tools.im_can_write("PDF"):
            subprocess.run(im + [str(d / "bild.png"), str(d / "foto.jpg"), str(d / "zwei.pdf")], check=True)
            s["zwei.pdf"] = formats.IMAGE
    if tools.ffmpeg:
        ff = [tools.ffmpeg, "-hide_banner", "-loglevel", "error", "-y"]
        subprocess.run(ff + ["-f", "lavfi", "-i", "testsrc2=size=426x240:rate=25:duration=3",
                             "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                             "-c:v", "mpeg4", "-c:a", "aac", "-shortest", str(d / "clip.mp4")], check=True)
        subprocess.run(ff + ["-f", "lavfi", "-i", "sine=frequency=330:duration=3", "-ac", "2",
                             str(d / "ton.wav")], check=True)
        s["clip.mp4"] = formats.VIDEO
        s["ton.wav"] = formats.AUDIO
    if tools.pandoc:
        md = d / "bericht.md"
        md.write_text(
            "---\ntitle: Quartalsbericht\nauthor: Andy\n---\n\n"
            "# Überblick\n\nGrüße aus Berlin – mit *Umlauten*, **Fettdruck** und `Code`.\n\n"
            "## Zahlen\n\n| Produkt | Stück |\n|---|---:|\n| exone | 12 |\n| Calmo | 7 |\n\n"
            "- Punkt eins\n- Punkt zwei\n\n![Ein Bild](bild.png)\n\n## Fazit\n\nAlles gut.\n")
        s["bericht.md"] = formats.DOC
        subprocess.run([tools.pandoc, str(md), "-o", str(d / "brief.docx")], check=True, cwd=d)
        subprocess.run([tools.pandoc, str(md), "-s", "-o", str(d / "seite.html"),
                        "--metadata", "pagetitle=Seite"], check=True, cwd=d)
        s["brief.docx"] = formats.DOC
        s["seite.html"] = formats.DOC
        subprocess.run([tools.pandoc, str(md), "-o", str(d / "folien.pptx")], check=True, cwd=d)
        s["folien.pptx"] = formats.DOC
    if tools.pdftotext and tools.im and tools.pdftoppm:
        # PDF mit Text (aus bericht.md) und „Scan“ derselben Seite als reines Bild
        try:
            if tools.pandoc and (tools.pdf_engine() or tools.lo):
                pdf = conv.convert_doc(d / "bericht.md", dict(DEFAULTS, doc_target="pdf"), d)[0]
                pdf.rename(d / "textseite.pdf")
            elif tools.lo:
                conv._lo_deliver(d / "brief.docx", "pdf:writer_pdf_Export", d)
                (d / "brief.pdf").rename(d / "textseite.pdf")
            if (d / "textseite.pdf").exists():
                s["textseite.pdf"] = formats.DOC
                subprocess.run([tools.pdftoppm, "-r", "150", "-png", "-f", "1", "-l", "1",
                                str(d / "textseite.pdf"), str(d / "scanbild")], check=True)
                page = sorted(d.glob("scanbild*.png"))[0]
                subprocess.run(tools.im + [str(page), "-density", "150", str(d / "scan.pdf")], check=True)
                s["scan.pdf"] = formats.DOC
        except (ConvertError, subprocess.CalledProcessError, IndexError) as e:
            print(f"FEHLER  Test-PDFs anlegen: {e}\n")
    if tools.lo:
        # Tabelle mit zwei Blättern (openpyxl, falls vorhanden) und eine deutsche CSV mit Semikolon
        (d / "umsatz.csv").write_text("Monat;Umsatz €\nJanuar;1.200\nFebruar;980\n", encoding="utf-8")
        s["umsatz.csv"] = formats.DOC
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            wb.active.title = "Umsatz"
            wb.active.append(["Monat", "Betrag"])
            wb.active.append(["Januar", 1200])
            ws = wb.create_sheet("Kosten")
            ws.append(["Posten", "Betrag"])
            ws.append(["Miete", 800])
            wb.save(d / "tabelle.xlsx")
            s["tabelle.xlsx"] = formats.DOC
        except ImportError:
            pass
        if tools.pandoc:
            # über die Engine, damit Profil und Flatpak-Arbeitsordner genauso laufen wie in der App
            try:
                conv._lo_deliver(d / "brief.docx", "doc:MS Word 97", d)
                s["brief.doc"] = formats.DOC
            except ConvertError as e:
                print(f"FEHLER  Testdatei brief.doc mit LibreOffice: {e}\n")
    return s


def main():
    tools = Tools()
    conv = Converter(tools)
    # Standard: unter ~/.cache/konverter statt /tmp – ein Flatpak-LibreOffice sieht /tmp nicht
    if len(sys.argv) > 1:
        base = Path(sys.argv[1])
    else:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        base = Path(tempfile.mkdtemp(prefix="selbsttest-", dir=CACHE_DIR))
    src = base / "quelle"
    out = base / "ziel"
    src.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    samples = make_samples(src, tools, conv)
    print(f"ImageMagick: {tools.im_version or '–'}\nffmpeg: {tools.ffmpeg_version or '–'}\n"
          f"Pandoc: {'.'.join(map(str, tools.pandoc_version)) or '–'}\n"
          f"LibreOffice: {tools.lo_version or '–'}\n"
          f"ocrmypdf: {'ja' if tools.ocrmypdf else '–'} (Tesseract-Sprachen: {', '.join(sorted(tools.tess_langs & {'deu', 'eng'})) or '–'})\n")
    failures = 0

    def run(name, kind, key, extra=None):
        nonlocal failures
        o = dict(DEFAULTS)
        o.update(extra or {})
        if key.startswith(formats.SHEET_PREFIX):
            o["sheet_target"] = key.split(":")[1]
        elif key.startswith(formats.SLIDE_PREFIX):
            o["slide_target"] = key.split(":")[1]
        elif key.startswith(formats.PDF_PREFIX):
            o["pdf_target"] = key.split(":")[1]
        else:
            o[{formats.IMAGE: "image_target", formats.VIDEO: "video_target", formats.AUDIO: "audio_target",
               formats.DOC: "doc_target"}[kind]] = key
        ok, hint = tools.target_ok(kind, key)
        label = f"{name:10} → {formats.target_info(kind, key)[0]:16}"
        if not ok:
            print(f"FEHLT   {label} {hint}")
            return
        try:
            if kind == formats.IMAGE:
                outs = conv.convert_image(src / name, o, out)
            elif kind == formats.DOC:
                outs = conv.convert_doc(src / name, o, out)
            else:
                outs = conv.convert_av(src / name, kind, o, out)
            print(f"OK      {label} {', '.join(f'{p.name} ({p.stat().st_size} B)' if p.is_file() else p.name + '/' for p in outs)}")
        except ConvertError as e:
            failures += 1
            print(f"FEHLER  {label} {e}")

    for name, kind in samples.items():
        keys = formats.target_keys(kind)
        if name == "anim.gif":
            keys = ["webp", "png", "gif"]
        if name == "zwei.pdf":
            keys = ["png", "jpg", "tiff"]
        if name == "brief.docx":
            keys = ["md", "odt", "pdf", "html", "doc"]
        if name == "brief.doc":
            keys = ["docx", "pdf", "md"]
        if name == "bericht.md":
            keys = [k for k in keys if ":" not in k]
        if name in ("seite.html",):
            keys = ["docx", "md", "pdf"]
        if formats.doc_category(name) == formats.SHEET:
            keys = [k for k in keys if k.startswith(formats.SHEET_PREFIX)]
        if formats.doc_category(name) == formats.SLIDES:
            keys = [k for k in keys if k.startswith(formats.SLIDE_PREFIX)]
        if name == "textseite.pdf":
            keys = [k for k in keys if k.startswith(formats.PDF_PREFIX)]
        if name == "scan.pdf":
            keys = [formats.PDF_PREFIX + k for k in ("md", "docx", "ocr")]
        if name == "seite.html":
            keys = ["docx", "md", "pdf"]
        for key in keys:
            if formats.ext_of(name) == key.split(":")[-1] and not key.startswith(formats.PDF_PREFIX):
                continue
            run(name, kind, key)
    # Video in alle Größen/Qualitäten nur stichprobenartig
    run("clip.mp4", formats.VIDEO, "mp4", {"video_height": 120, "video_quality": "small"})
    run("bild.png", formats.IMAGE, "ico", {})
    # Dokumente: jedes installierte PDF-Programm einmal, dazu Inhaltsverzeichnis und Nummerierung
    if tools.pandoc:
        for eng in tools.pdf_engines:
            run("bericht.md", formats.DOC, "pdf", {"doc_pdf_engine": eng, "doc_toc": True, "doc_number": True})
            print(f"        (PDF-Programm {eng})")

    # Scan → Markdown: muss die Überschrift aus bericht.md enthalten (Texterkennung hat funktioniert)
    if (src / "scan.pdf").exists() and tools.ocrmypdf:
        md = sorted(out.glob("scan*.md"))
        ok = bool(md) and "berblick" in md[0].read_text(encoding="utf-8")
        print(f"{'OK' if ok else 'FEHLER':7} Texterkennung      Scan enthält den erwarteten Text")
        failures += not ok

    # Office-Text ohne LibreOffice-Layout (Pandoc) und CSV nur erstes Blatt
    if tools.lo and tools.pandoc:
        run("brief.docx", formats.DOC, "pdf", {"doc_use_lo": False})
        print("        (über Pandoc statt LibreOffice)")
    if tools.lo and (src / "tabelle.xlsx").exists():
        run("tabelle.xlsx", formats.DOC, "sheet:csv", {"sheet_all": False})
        print("        (nur erstes Tabellenblatt)")

    # Mehrere Bilder → eine PDF und Abbrechen über den Stapel
    if tools.im_can_write("PDF"):
        try:
            outs = conv.images_to_pdf([src / "bild.png", src / "foto.jpg"], dict(DEFAULTS), out)
            print(f"OK      2 Bilder   → eine PDF         {outs[0].name}")
        except ConvertError as e:
            failures += 1
            print(f"FEHLER  2 Bilder   → eine PDF         {e}")
    if tools.ffmpeg:
        done = threading.Event()
        j = Job(src / "clip.mp4", formats.VIDEO)
        o = dict(DEFAULTS, video_target="webm")
        conv.run_batch([j], lambda k: o, lambda job: out, 1, lambda job: None, done.set)
        threading.Timer(0.3, conv.cancel).start()
        done.wait(60)
        print(f"{'OK' if j.state == Job.CANCELLED else 'FEHLER':7} Abbrechen          Zustand: {j.state}")
        failures += j.state != Job.CANCELLED

    # Kontextmenü/Terminal: Ziele wie „video:audio:mp3“ müssen richtig zugeordnet werden
    try:
        from konverter.cli import parse_target
        checks = {"bild:webp": ("image", "image_target", "webp"),
                  "video:audio:mp3": ("video", "video_target", "audio:mp3"),
                  "dokument:sheet:xlsx": ("document", "sheet_target", "xlsx"),
                  "dokument:slides:png": ("document", "slide_target", "png"),
                  "dokument:pdf": ("document", "doc_target", "pdf")}
        bad = [k for k, (kind, setting, val) in checks.items() if parse_target(k) != (kind, {setting: val})]
        print(f"{'FEHLER' if bad else 'OK':7} Ziele fürs Kontextmenü {', '.join(bad)}")
        failures += bool(bad)
    except ImportError as e:  # ohne PyGObject
        print(f"FEHLT   Ziele fürs Kontextmenü  {e}")

    print(f"\nErgebnisse in {out}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
