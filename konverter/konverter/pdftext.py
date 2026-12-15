"""PDF-Text → Markdown, aus den Wortpositionen von `pdftotext -bbox-layout` (poppler).

Erkennt:
- Überschriften an der Schriftgröße (Zeilenhöhe deutlich über dem Fließtext)
- Absätze an den Abständen, Silbentrennung am Zeilenende wird zusammengefügt
- Aufzählungen (•, ▪, –, - am Zeilenanfang)
- Tabellen: Zeilen mit mehreren Zellen auf gleicher Höhe; Spalten über überlappende x-Bereiche
- Seitenzahlen allein am unteren Rand werden weggelassen

Mehrspaltige Layouts, Formulare und verschachtelte Tabellen gelingen nur teilweise – das
Ergebnis ist bearbeitbarer Fließtext, kein Abbild der Seite (dafür gibt es „ODT – Layout“).
"""

import html
import re
import statistics

_PAGE = re.compile(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', re.S)
_FLOW = re.compile(r"<flow>(.*?)</flow>", re.S)
_BLOCK = re.compile(r"<block[^>]*>(.*?)</block>", re.S)
_LINE = re.compile(r'<line xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</line>', re.S)
_WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', re.S)
_BULLET = re.compile(r"^[•▪◦‣●■–-]\s+")


class _Line:
    __slots__ = ("x0", "y0", "x1", "y1", "words", "block_lines")

    def __init__(self, x0, y0, x1, y1, words, block_lines):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.words = words          # [(x0, x1, text)]
        self.block_lines = block_lines

    @property
    def h(self):
        return self.y1 - self.y0

    @property
    def text(self):
        return " ".join(w[2] for w in self.words)


def _parse(xhtml):
    pages = []
    for pw, ph, body in _PAGE.findall(xhtml):
        lines = []
        for flow in _FLOW.findall(body):
            for block in _BLOCK.findall(flow):
                found = _LINE.findall(block)
                for x0, y0, x1, y1, inner in found:
                    words = [(float(a), float(c), html.unescape(t)) for a, _b, c, _d, t in _WORD.findall(inner)]
                    if words:
                        lines.append(_Line(float(x0), float(y0), float(x1), float(y1), words, len(found)))
        pages.append((float(pw), float(ph), lines))
    return pages


def _rows(lines, split=True):
    """Zeilen auf gleicher Höhe zusammenlegen (Tabellenzellen stehen bei pdftotext einzeln).

    Nur kurze Blöcke werden zusammengelegt, damit zweispaltiger Fließtext getrennt bleibt.
    Ergebnis: [(y0, y1, h, [Zellen])], Zelle = (x0, x1, text)
    """
    rows = []
    for ln in lines:
        cells = _split_cells(ln) if split else [(ln.words[0][0], ln.words[-1][1], ln.text)]
        target = None
        if ln.block_lines <= 2:
            for r in reversed(rows[-6:]):
                if r["short"] and abs(r["y0"] - ln.y0) < 0.4 * max(ln.h, 1):
                    target = r
                    break
        if target:
            target["cells"] += cells
            target["y1"] = max(target["y1"], ln.y1)
            target["h"] = max(target["h"], ln.h)
        else:
            rows.append({"y0": ln.y0, "y1": ln.y1, "h": ln.h, "cells": cells, "short": ln.block_lines <= 2})
    for r in rows:
        r["cells"].sort(key=lambda c: c[0])
    return rows


def _split_cells(ln):
    """Innerhalb einer Zeile an großen Wortabständen in Zellen trennen."""
    # Maß ist die mittlere Zeichenbreite – die Zeilenhöhe ist nach Texterkennung (OCR) unzuverlässig.
    # Ein normaler Wortabstand ist etwa eine halbe Zeichenbreite, Spaltenabstände deutlich mehr.
    widths = sorted((w[1] - w[0]) / max(len(w[2]), 1) for w in ln.words)
    cw = widths[len(widths) // 2] or 1
    cells, cur = [], [ln.words[0]]
    for w in ln.words[1:]:
        gap = w[0] - cur[-1][1]
        if gap > 0.7 * ln.h and gap > 1.3 * cw:
            cells.append(cur)
            cur = [w]
        else:
            cur.append(w)
    cells.append(cur)
    return [(c[0][0], c[-1][1], " ".join(w[2] for w in c)) for c in cells]


def _escape(text):
    text = re.sub(r"([\\`*_<>\[\]|])", r"\\\1", text)
    return re.sub(r"^(#+|\d+\.|[+=])(\s)", r"\\\1\2", text)


def _table(rows):
    """Spalten aus überlappenden x-Bereichen aller Zellen bilden → Markdown-Pipe-Tabelle."""
    spans = sorted((c[0], c[1]) for r in rows for c in r["cells"])
    cols = []
    for x0, x1 in spans:
        if cols and x0 <= cols[-1][1]:
            cols[-1][1] = max(cols[-1][1], x1)
        else:
            cols.append([x0, x1])
    out = []
    for r in rows:
        cells = [""] * len(cols)
        for x0, x1, t in r["cells"]:
            i = next((k for k, (a, b) in enumerate(cols) if x0 <= b and x1 >= a), 0)
            cells[i] = (cells[i] + " " + _escape(t)).strip()
        out.append(cells)
    lines = ["| " + " | ".join(out[0]) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    lines += ["| " + " | ".join(c) + " |" for c in out[1:]]
    return "\n".join(lines)


def xhtml_to_markdown(xhtml: str, ocr: bool = False) -> str:
    """ocr=True für PDFs mit Texterkennung: deren unsichtbare Textschicht hat gestauchte
    Wortbreiten, deshalb Zeilen nicht an Wortabständen teilen – Tesseract trennt Spalten
    ohnehin in eigene Zeilen."""
    pages = _parse(xhtml)
    heights = [ln.h for _pw, _ph, lines in pages for ln in lines for _ in ln.words]
    if not heights:
        return ""
    body_h = statistics.median(heights)
    out = []

    for _pw, ph, lines in pages:
        rows = _rows(lines, split=not ocr)
        i = 0
        para, prev = [], None

        def flush():
            nonlocal para
            if para:
                out.append(" ".join(para) if not para[0].startswith("- ") else "\n".join(para))
                para = []

        while i < len(rows):
            r = rows[i]
            text = " ".join(c[2] for c in r["cells"]).strip()
            # Seitenzahl unten allein
            if r["y0"] > 0.9 * ph and re.fullmatch(r"(Seite\s+)?\d+(\s*(/|von)\s*\d+)?", text):
                i += 1
                continue
            # Tabelle: mindestens zwei aufeinanderfolgende Zeilen mit mehreren Zellen
            if len(r["cells"]) >= 2:
                j = i + 1
                pitch = rows[j]["y0"] - r["y0"] if j < len(rows) else 0
                # weitere Zeilen gehören dazu, solange sie mehrere Zellen haben und im Zeilentakt folgen
                while (j < len(rows) and len(rows[j]["cells"]) >= 2 and rows[j]["h"] < 1.25 * body_h
                       and rows[j]["y0"] - rows[j - 1]["y0"] <= 1.35 * pitch):
                    j += 1
                if j - i >= 2:
                    flush()
                    out.append(_table(rows[i:j]))
                    prev, i = rows[j - 1], j
                    continue
            ratio = r["h"] / body_h
            if ratio >= 1.25 and len(text) < 150:
                flush()
                level = "#" if ratio >= 1.7 else "##"
                if out and prev is not None and out[-1].startswith(level + " ") and r["y0"] - prev["y1"] < 0.5 * r["h"]:
                    out[-1] += " " + _escape(text)      # mehrzeilige Überschrift
                else:
                    out.append(f"{level} {_escape(text)}")
                prev, i = r, i + 1
                continue
            gap = r["y0"] - prev["y1"] if prev is not None else 0
            bullet = _BULLET.match(text)
            if prev is None or gap > 0.55 * max(r["h"], 1) or (prev["h"] / body_h >= 1.25):
                flush()
            if bullet:
                if para and not para[0].startswith("- "):
                    flush()
                para.append("- " + _escape(text[bullet.end():]))
            elif para and para[-1].endswith("-") and text[:1].islower() and not para[-1].endswith(" -"):
                para[-1] = para[-1][:-1] + _escape(text)   # Silbentrennung
            elif para and para[0].startswith("- ") and gap <= 0.55 * max(r["h"], 1):
                para[-1] += " " + _escape(text)           # Fortsetzung eines Listenpunkts
            else:
                para.append(_escape(text))
            prev, i = r, i + 1
        flush()
    return "\n\n".join(p for p in out if p.strip()) + "\n"
