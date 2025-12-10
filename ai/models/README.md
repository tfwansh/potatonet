Place small ONNX/WASM models here (not committed for size). For the MVP the
code falls back to deterministic hash-based embeddings and a keyword toxicity
heuristic if these files are absent:

- `embedder.onnx` 128d sentence encoder
- `toxicity.onnx` tiny classifier returning a single probability

