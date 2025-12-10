"""
Simple registry distributor service for MVP.
Serves the signed registry JSON over HTTP.
"""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
import uvicorn

REGISTRY_PATH = Path(__file__).parent.parent.parent / "registry" / "registry.json"

app = FastAPI(title="registry.potato", docs_url=None, redoc_url=None)


@app.get("/registry.json")
def get_registry():
    if not REGISTRY_PATH.exists():
        raise HTTPException(status_code=404, detail="registry missing")
    return json.loads(REGISTRY_PATH.read_text())


def main():
    uvicorn.run(app, host="0.0.0.0", port=9100, log_level="warning")


if __name__ == "__main__":
    main()


