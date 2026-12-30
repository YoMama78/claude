#!/usr/bin/env python3
"""Selbsttest des Prüfkerns. Die C2PA-Fälle laufen nur, wenn c2patool gefunden wird; mit
SLOPCHECK_C2PA_SAMPLES=<Ordner „sample“ aus dem c2patool-Archiv> auch „Herkunft belegt“."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import beispiele  # noqa: E402
from slopcheck import check as core, config  # noqa: E402

with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    config.DATA_DIR = tmp / "data"   # nie die echte Vertrauensliste anfassen
    gen, plain = beispiele.make(tmp)
    assert core.check(gen)[0] == core.KI
    assert core.check(plain)[0] == core.UNKLAR
    for bad in (tmp / "gibt-es-nicht.jpg", tmp):
        try:
            core.check(bad)
            raise AssertionError(bad)
        except ValueError:
            pass
    (tmp / "-text.jpg").write_text("kein Bild")
    try:
        core.check(tmp / "-text.jpg")
        raise AssertionError("Textdatei angenommen")
    except ValueError:
        pass

    def manifest(state, source):
        return {"active_manifest": "a", "validation_state": state, "manifests": {"a": {"assertions": [
            {"data": {"actions": [{"digitalSourceType": "x/" + source}]}}]}}}

    assert core.read_manifest(manifest("Trusted", "digitalCapture"))[:2] == (False, True)
    assert core.read_manifest(manifest("Valid", "digitalCapture"))[:2] == (False, False)
    assert core.read_manifest(manifest("Invalid", "digitalCapture"))[:2] == (False, False)
    assert core.read_manifest(manifest("Valid", "compositeWithTrainedAlgorithmicMedia"))[:2] == (True, False)

    # Modellzeile nur, wenn beide mindestens 90 % melden; das Urteil bleibt gleich
    python = config.DATA_DIR / "venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.touch()
    real_run = core._run
    for scores, expected in (("[0.95, 0.9]", True), ("[0.99, 0.89]", False), ("kaputt", False)):
        core._run = lambda args, s=scores: (subprocess.CompletedProcess(args, 0, s, "")
                                            if args[0] == str(python) else real_run(args))
        verdict, facts = core.check(plain)
        assert verdict == core.UNKLAR
        assert (facts[0][0] == "Modell schätzt: eher KI") == expected, scores
    core._run = real_run
    python.unlink()

    tool = config.c2patool()
    if not tool:
        print("ÜBERSPRUNGEN: c2patool fehlt, keine C2PA-Fälle")
    else:
        ki, foto = tmp / "ki.jpg", tmp / "foto.jpg"
        beispiele.sign(tool, plain, ki, "trainedAlgorithmicMedia")
        beispiele.sign(tool, plain, foto, "digitalCapture")
        assert core.check(ki)[0] == core.KI
        assert core.check(foto)[0] == core.UNKLAR   # Testzertifikat ist nicht vertrauenswürdig
        broken = bytearray(foto.read_bytes())
        broken[-20] ^= 1
        (tmp / "kaputt.jpg").write_bytes(broken)
        assert "UNGÜLTIG" in core.check(tmp / "kaputt.jpg")[1][0][1]
        samples = os.environ.get("SLOPCHECK_C2PA_SAMPLES")
        if samples:
            config.DATA_DIR.mkdir(exist_ok=True)
            (config.DATA_DIR / "settings.json").write_text(json.dumps({"version": 1, "trust": {
                "trust_anchors": Path(samples, "trust_anchors.pem").read_text(),
                "trust_config": Path(samples, "store.cfg").read_text()}}))
            assert core.check(foto)[0] == core.BELEGT
        else:
            print("ÜBERSPRUNGEN: „Herkunft belegt“ (SLOPCHECK_C2PA_SAMPLES nicht gesetzt)")
print("Selbsttest bestanden")
