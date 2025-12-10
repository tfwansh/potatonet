import asyncio
import json

import httpx
import typer

from ai.embedder import embed_text
from ai.toxicity import check_text
from resolver.resolver import PotatoResolver

app = typer.Typer(add_completion=False)

API_URL = "http://127.0.0.1:8080"  # potatod local API
REGISTRY_URL = "registry/registry.json"


def send_via_daemon(service_pubkey: str, body: dict):
    resp = httpx.post(
        f"{API_URL}/send", params={"service_key": service_pubkey}, json=body, timeout=10.0
    )
    resp.raise_for_status()
    return resp.json()


@app.command()
def resolve(name: str = typer.Argument(..., help="Name like search.potato")):
    resolver = PotatoResolver(REGISTRY_URL)
    result = asyncio.run(resolver.resolve(name))
    typer.echo(json.dumps(result.__dict__, indent=2))


@app.command()
def search(query: str):
    """
    Resolve search.potato, embed locally, send over overlay via potatod.
    """
    resolver = PotatoResolver(REGISTRY_URL)
    reg = asyncio.run(resolver.resolve("search.potato"))
    embedding = embed_text(query)
    body = {"query": query, "embedding": embedding, "top_k": 5}
    try:
        resp = send_via_daemon(reg.service_pubkey, body)
        typer.echo(resp)
    except Exception as exc:  # pragma: no cover - network issues
        typer.echo(f"Failed to send via potatod: {exc}")


@app.command()
def publish(text: str):
    """
    Run toxicity check before "publishing".
    """
    is_bad = check_text(text)
    if is_bad:
        typer.echo("Content rejected: flagged as toxic.")
    else:
        typer.echo("Content looks OK (no-op publish in MVP).")


if __name__ == "__main__":
    app()


