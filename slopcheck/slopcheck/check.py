"""Prüft ein Bild auf Content Credentials (C2PA), Metadaten und fragt zwei Erkennungsmodelle – alles lokal."""

import json
import re
import subprocess
from pathlib import Path

from . import config

KI, BELEGT, UNKLAR = "ki", "belegt", "unklar"
THRESHOLD = 0.9
GENERATORS = re.compile(
    r"midjourney|dall[-·. ]?e\b|stable ?diffusion|firefly|comfyui|automatic1111|invokeai|novelai|gpt-image|\bimagen\b|\bflux\.1",
    re.I)


def check(path):
    """Gibt (Urteil, [(Titel, Text), …]) zurück. OSError/ValueError, wenn die Datei kein lesbares Bild ist."""
    path = Path(path).resolve()   # absolut, damit ein Dateiname nie als Option gilt
    if not path.is_file():
        raise ValueError("Das ist keine Datei.")
    meta = _exif(path)
    if not str(meta.get("File:MIMEType", "")).startswith("image/"):
        raise ValueError("Die Datei ist kein Bild.")
    ai, facts = _metadata(meta)
    c2pa_ai, captured, c2pa_facts = _c2pa(path, any(k.startswith("JUMBF:") for k in meta))
    verdict = KI if ai or c2pa_ai else BELEGT if captured else UNKLAR
    return verdict, _estimate(path) + c2pa_facts + facts


def _estimate(path):
    """Zusatzzeile nur, wenn beide Modelle sicher sind. Ändert nie das Urteil."""
    python = config.DATA_DIR / "venv" / "bin" / "python"
    if not python.is_file():
        return []
    try:
        out = _run([str(python), "-I", str(Path(__file__).with_name("modell.py")), str(config.DATA_DIR), str(path)])
        scores = json.loads(out.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []   # z. B. HEIC, das Pillow nicht liest
    if min(scores) < THRESHOLD:
        return []
    return [("Modell schätzt: eher KI",
             "Zwei Erkennungsmodelle melden mindestens 90 %. Das ist eine Schätzung aus dem Bildinhalt, "
             "kein Beleg: Sie kann auch echte Fotos treffen.")]


def _run(args):
    return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=60)


def _exif(path):
    try:
        out = _run(["exiftool", "-j", "-G1", str(path)])
    except FileNotFoundError:
        raise ValueError("exiftool fehlt. Bitte install.sh ausführen.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("exiftool hat zu lange gebraucht.") from None
    data = json.loads(out.stdout or "[{}]")[0]
    return {k.replace(" ", ""): v for k, v in data.items()}


def _metadata(meta):
    ai, facts, camera = False, [], []
    for key, value in meta.items():
        group, _, tag = key.partition(":")
        text = str(value)
        short = text if len(text) <= 200 else text[:200] + " …"
        hit = None
        if tag == "DigitalSourceType" and "trainedalgorithmicmedia" in text.lower():
            hit = "Als KI-erzeugt gekennzeichnet (IPTC)"
        elif group == "PNG" and (tag.lower() in ("prompt", "workflow", "sd-metadata", "dream", "invokeai_metadata")
                                 or (tag.lower() == "parameters" and "Steps:" in text)):
            hit = "Einstellungen eines Bildgenerators"
        elif tag == "Description" and "Job ID:" in text:
            hit = "Auftragsnummer von Midjourney"
        elif tag in ("Software", "CreatorTool", "Creator", "Credit") and GENERATORS.search(text):
            hit = "Generator als Programm angegeben"
        if hit:
            ai = True
            facts.append((hit, f"{tag}: {short}"))
        elif tag in ("Make", "Model") and group in ("IFD0", "XMP-tiff"):
            camera.append(text)
        elif tag == "Software":
            facts.append(("Programm (ungesichert)", short))
    if camera:
        facts.append(("Kamera laut Metadaten (ungesichert, leicht zu fälschen)", " ".join(camera)))
    return ai, facts


def _c2pa(path, present):
    """(KI-Hinweis, vertrauenswürdige Kameraaufnahme, Fakten)"""
    tool = config.c2patool()
    title = "Content Credentials (C2PA)"
    if not tool:
        note = "vorhanden, aber ungeprüft" if present else "nicht geprüft"
        return False, False, [(title, f"{note}: c2patool fehlt (install.sh ausführen)")]
    settings = config.DATA_DIR / "settings.json"
    args = [tool] + (["--settings", str(settings)] if settings.is_file() else []) + [str(path)]
    try:
        out = _run(args)
    except (OSError, subprocess.TimeoutExpired):
        return False, False, [(title, "Prüfung fehlgeschlagen")]
    if out.returncode:
        if "No claim found" in out.stderr and not present:
            return False, False, [(title, "Keine vorhanden")]
        return False, False, [(title, "Nicht lesbar oder nur als Verweis ins Netz (wird nicht abgerufen)")]
    return read_manifest(json.loads(out.stdout))


def _sources(manifest):
    for assertion in manifest.get("assertions", []):
        for action in assertion.get("data", {}).get("actions", []):
            yield str(action.get("digitalSourceType", "")).rsplit("/", 1)[-1]


def read_manifest(data):
    manifests = data.get("manifests", {})
    active = manifests.get(data.get("active_manifest"), {})
    state = data.get("validation_state", "Invalid")
    ai = any("trainedalgorithmicmedia" in s.lower() for m in manifests.values() for s in _sources(m))
    captured = state == "Trusted" and any(s in ("digitalCapture", "computationalCapture") for s in _sources(active))
    signer = active.get("signature_info", {}).get("issuer") or "unbekannt"
    text = {"Trusted": "gültig, Aussteller steht auf der Vertrauensliste",
            "Valid": "gültig, aber der Aussteller ist nicht bestätigt"}.get(
                state, "UNGÜLTIG: Die Angaben passen nicht (mehr) zum Bild")
    facts = [("Signatur", f"{text}\nAusgestellt von: {signer}")]
    tools = [g.get("name", "") for g in active.get("claim_generator_info", [])]
    if any(tools):
        facts.append(("Erstellt mit", ", ".join(t for t in tools if t)))
    if ai:
        facts.append(("Laut Content Credentials", "Mit KI erzeugt oder verändert"))
    elif captured:
        facts.append(("Laut Content Credentials", "Mit einer Kamera aufgenommen"))
    return ai, captured, facts
