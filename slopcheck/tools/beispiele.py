"""Erzeugt Testbilder (nur erfundene Inhalte): mit Generator-Angaben, mit Kameradaten, ohne alles."""

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, PngImagePlugin


def picture():
    img = Image.new("RGB", (960, 600), "#83a598")
    d = ImageDraw.Draw(img)
    d.ellipse((680, 80, 820, 220), fill="#fabd2f")
    d.polygon([(0, 600), (300, 220), (620, 600)], fill="#98971a")
    d.polygon([(280, 600), (660, 300), (960, 600)], fill="#689d6a")
    return img


def make(folder: Path):
    folder.mkdir(parents=True, exist_ok=True)
    info = PngImagePlugin.PngInfo()
    info.add_text("parameters", "mountains at sunset, flat illustration\nSteps: 30, Sampler: Euler, Seed: 1234")
    picture().save(folder / "Berge.png", pnginfo=info)
    picture().save(folder / "Urlaub.jpg")
    return folder / "Berge.png", folder / "Urlaub.jpg"


def sign(tool, source, target, source_type):
    """Signiert mit dem Testzertifikat von c2patool."""
    manifest = {"claim_generator_info": [{"name": "Testkamera", "version": "1"}], "assertions": [{
        "label": "c2pa.actions", "data": {"actions": [{
            "action": "c2pa.created",
            "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/" + source_type}]}}]}
    subprocess.run([tool, str(source), "-c", json.dumps(manifest), "-o", str(target), "-f"],
                   check=True, capture_output=True)
