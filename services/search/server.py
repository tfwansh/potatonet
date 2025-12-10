import json
from pathlib import Path
from typing import List

import faiss
import numpy as np
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

DATA_PATH = Path(__file__).parent / "sample_texts.json"
DIM = 128


class SearchRequest(BaseModel):
    embedding: List[float]
    top_k: int = 5
    query: str | None = None


class SearchService:
    def __init__(self):
        self.index = faiss.IndexFlatL2(DIM)
        self.docs: List[str] = []
        self._load_data()

    def _load_data(self):
        if not DATA_PATH.exists():
            sample = [
                "PotatoNet is a privacy-first overlay for .potato names.",
                "Semantic search uses embeddings computed locally.",
                "Toxicity filtering protects the network from abuse.",
                "Registry entries are PGP signed.",
                "Three-hop circuits provide basic source hiding.",
            ]
            DATA_PATH.write_text(json.dumps(sample, indent=2))
        self.docs = json.loads(DATA_PATH.read_text())
        # Seed embeddings as simple hash-based vectors to avoid heavy model dependency
        import hashlib

        vectors = []
        for text in self.docs:
            digest = hashlib.sha256(text.encode()).digest()
            vals = []
            while len(vals) < DIM:
                for b in digest:
                    vals.append((b / 255.0) - 0.5)
                    if len(vals) == DIM:
                        break
                digest = hashlib.sha256(digest).digest()
            vectors.append(vals)
        mat = np.array(vectors, dtype="float32")
        self.index.add(mat)

    def search(self, embedding: List[float], top_k: int = 5):
        if len(embedding) != DIM:
            raise ValueError(f"Embedding must be length {DIM}")
        vec = np.array([embedding], dtype="float32")
        scores, idxs = self.index.search(vec, top_k)
        results = []
        for score, idx in zip(scores[0], idxs[0]):
            if idx < 0:
                continue
            results.append({"score": float(score), "text": self.docs[idx]})
        return results


def create_app():
    service = SearchService()
    app = FastAPI(title="search.potato", docs_url=None, redoc_url=None)

    @app.post("/search/embedding")
    def search(req: SearchRequest):
        try:
            return {"results": service.search(req.embedding, req.top_k)}
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    return app


def main():
    app = create_app()
    uvicorn.run(app, host="0.0.0.0", port=9000, log_level="warning")


if __name__ == "__main__":
    main()


