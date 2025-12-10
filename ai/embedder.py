"""
Local embedding generator.

Prefers a small ONNX sentence transformer; falls back to a deterministic
hash-based embedding to keep the interface stable even without the model.
"""
import hashlib
from pathlib import Path
from typing import List

try:
    import onnxruntime as ort
except ImportError:  # pragma: no cover
    ort = None

MODEL_PATH = Path(__file__).parent / "models" / "embedder.onnx"
EMBED_DIM = 128


class Embedder:
    def __init__(self):
        self.session = None
        if ort and MODEL_PATH.exists():
            self.session = ort.InferenceSession(str(MODEL_PATH))

    def embed(self, text: str) -> List[float]:
        if self.session:
            tokens = [ord(c) % 256 for c in text][:256]
            while len(tokens) < 256:
                tokens.append(0)
            inputs = {self.session.get_inputs()[0].name: [tokens]}
            vec = self.session.run(None, inputs)[0][0]
            return [float(v) for v in vec]
        # fallback: deterministic hash-based embedding
        digest = hashlib.sha256(text.encode()).digest()
        vals = []
        while len(vals) < EMBED_DIM:
            for b in digest:
                vals.append((b / 255.0) - 0.5)
                if len(vals) == EMBED_DIM:
                    break
            digest = hashlib.sha256(digest).digest()
        return vals


def embed_text(text: str) -> List[float]:
    return Embedder().embed(text)


