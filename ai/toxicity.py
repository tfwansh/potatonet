"""
Lightweight toxicity detection wrapper.

Uses a tiny ONNX model if present; falls back to a keyword heuristic to keep
everything local and offline-friendly.
"""
from pathlib import Path
from typing import List

try:
    import onnxruntime as ort
except ImportError:  # pragma: no cover
    ort = None

MODEL_PATH = Path(__file__).parent / "models" / "toxicity.onnx"
DEFAULT_BAD_WORDS = {
    "hate",
    "kill",
    "stupid",
    "idiot",
    "racist",
    "violent",
}


class ToxicityChecker:
    def __init__(self, threshold: float = 0.6):
        self.threshold = threshold
        self.session = None
        if ort and MODEL_PATH.exists():
            self.session = ort.InferenceSession(str(MODEL_PATH))

    def predict(self, text: str) -> float:
        """
        Returns a score between 0-1 where > threshold is considered toxic.
        """
        if self.session:
            tokens = [ord(c) % 256 for c in text][:128]
            while len(tokens) < 128:
                tokens.append(0)
            inputs = {self.session.get_inputs()[0].name: [tokens]}
            res = self.session.run(None, inputs)[0][0][0]
            return float(res)
        # fallback heuristic
        lower = text.lower()
        hits = sum(1 for word in DEFAULT_BAD_WORDS if word in lower)
        return min(1.0, hits / max(1, len(DEFAULT_BAD_WORDS)))

    def is_toxic(self, text: str) -> bool:
        return self.predict(text) >= self.threshold


def check_text(text: str, threshold: float = 0.6) -> bool:
    return ToxicityChecker(threshold).is_toxic(text)


