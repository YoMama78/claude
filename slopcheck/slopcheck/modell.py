"""Fragt die beiden Erkennungsmodelle. Läuft als eigener Prozess mit dem Python aus DATA_DIR/venv (onnxruntime).

python -I modell.py <Modellordner> <Bild>   →   [Wahrscheinlichkeit GPTTrace, Wahrscheinlichkeit haywoodsloan]
"""

import json
import sys
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageOps


def tensor(img, mean, std):
    a = (np.asarray(img, np.float32) / 255 - mean) / std
    return a.transpose(2, 0, 1)[None].astype(np.float32)


def run(model, x):
    session = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    return session.run(None, {session.get_inputs()[0].name: x})[0].ravel()


models = Path(sys.argv[1])
img = ImageOps.exif_transpose(Image.open(sys.argv[2])).convert("RGB")

# GPTTrace: kurze Seite 440, Mitte 384 × 384, ein Ausgabewert
s = 440 / min(img.size)
big = img.resize((max(440, round(img.width * s)), max(440, round(img.height * s))), Image.BICUBIC)
left, top = (big.width - 384) // 2, (big.height - 384) // 2
y = run(models / "gpttrace.onnx", tensor(big.crop((left, top, left + 384, top + 384)),
                                        [0.48145466, 0.4578275, 0.40821073], [0.26862954, 0.26130258, 0.27577711]))
first = 1 / (1 + np.exp(-y[0]))

# haywoodsloan: 256 × 256, Klasse 0 = „artificial“
y = run(models / "haywood.onnx", tensor(img.resize((256, 256), Image.BICUBIC),
                                       [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]))
e = np.exp(y - y.max())
print(json.dumps([float(first), float(e[0] / e.sum())]))
