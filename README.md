# PotatoNet MVP (v0.1)

Privacy-first overlay with a `.potato` special-use namespace, signed registry, local AI (toxicity + embeddings), and a minimal semantic search service.

## What’s inside
- `core/` — `potatod` daemon: peer table, 3-hop onion-style circuits, layered NaCl encryption, local API ingress, hidden-service-style hosting.
- `resolver/` — `.potato` resolver: fetch/verify signed registry, return service public keys (file/http sources).
- `ai/` — local AI: ONNX/WASM-capable toxicity checker and small embedding generator with deterministic fallbacks.
- `services/search/` — `search.potato` FAISS KNN endpoint + sample dataset.
- `services/registry/` — registry distributor serving the signed JSON.
- `demo/` — CLI + simple UI showing resolve → embed → search + toxicity check.

## Prereqs
- Python 3.11+ (tested on 3.12)
- Build tools for `faiss-cpu`/`pgpy` (on Windows, consider WSL if native build is rough)
- Optional: small ONNX models placed in `ai/models/` (`embedder.onnx`, `toxicity.onnx`)

## Quick start (single-node demo)
1) Setup env  
   - `python -m venv venv && venv/Scripts/activate` (Windows) or `source venv/bin/activate` (Unix)  
   - `pip install -r requirements.txt`

2) Launch services  
   - Search: `python services/search/server.py` (port 9000)  
   - Registry distributor: `python services/registry/server.py` (port 9100)

3) Run daemon  
   - `python core/potatod.py --host 127.0.0.1 --port 4040 --api-port 8080`

4) Register services with the daemon API  
   - `Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8080/register_service?service_key=ed25519:SEARCH_SERVICE_PUBKEY&local_url=http://127.0.0.1:9000/search/embedding"`  
   - `Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8080/register_service?service_key=ed25519:REGISTRY_SERVICE_PUBKEY&local_url=http://127.0.0.1:9100/registry.json"`
   - For real keys, sign with `registry/sign_registry.py` (see below); current JSON uses demo placeholders.

5) Use it  
   - CLI resolve: `python demo/cli.py resolve search.potato`  
   - CLI search: `python demo/cli.py search "test query"`  
   - UI: open `demo/ui.html` (talks only to `http://127.0.0.1:8080`)

## Registry signing (optional but recommended)
- Generate a root key: `python registry/genkey.py` (requires `pgpy`)
- Sign an entry: edit `sign_registry.py` inputs, then `python registry/sign_registry.py`
- Update `registry/registry.json` with the signed output and use the matching service pubkey when registering.

## How routing works (MVP)
- Nodes identified by Ed25519; X25519 handshakes for layered NaCl boxes.
- Peer handshake exchanges pubkey + address + peer list; peer store keeps ~20 entries.
- Circuits target 3 hops; if not enough peers, daemon can short-circuit to local services for demo.
- Payloads are onion-wrapped; exit hop delivers to a local HTTP service mapped by service pubkey.

## AI path
- Embeddings: ONNX if present; otherwise deterministic hash-based 128-dim vectors.
- Toxicity: ONNX if present; otherwise keyword heuristic. Runs fully local—no external calls.

## Search path
- Client embeds query locally → sends embedding to `search.potato` via `potatod`.
- `services/search/server.py` holds a flat FAISS index over sample texts and returns top-K matches.

## Notes / limitations
- Placeholder registry keys/signature ship with the repo; replace for any real trust.
- No DNS/clearnet resolution; `.potato` lives entirely inside the overlay.
- Logging is minimal; no user accounts/identity layer in MVP.
- SOCKS5 adapter is not included; API ingress is the current surface.
