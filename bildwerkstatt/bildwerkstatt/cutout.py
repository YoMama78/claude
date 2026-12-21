"""Maske für den Vordergrund berechnen. Läuft in der eigenen Umgebung aus install.sh, nicht in der App.

Aufruf: cutout.py <modell.onnx> <bild 1024 × 1024> <maske.png>
"""

import sys

import numpy as np
import onnxruntime
from PIL import Image

model, src, dst = sys.argv[1:]
pixels = np.asarray(Image.open(src), dtype=np.float32) / 255 - 0.5
session = onnxruntime.InferenceSession(model, providers=["CPUExecutionProvider"])
result = session.run(None, {session.get_inputs()[0].name: pixels.transpose(2, 0, 1)[None]})[0][0, 0]
result = (result - result.min()) / max(result.max() - result.min(), 1e-6)
# Runden statt abschneiden, sonst wird 0,9999 zu 254 und das Motiv nie ganz deckend
Image.fromarray(np.round(result * 255).astype(np.uint8)).save(dst)
