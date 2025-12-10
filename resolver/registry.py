import json
from pathlib import Path
from typing import Dict, Optional

import httpx

# pgpy is optional for environments without the dependency installed yet
try:
    from pgpy import PGPKey, PGPMessage
except ImportError:  # pragma: no cover - fallback path
    PGPKey = None
    PGPMessage = None

ROOT_KEY_PATH = Path(__file__).parent.parent / "registry" / "root_pubkey.asc"
LOCAL_REGISTRY_PATH = Path(__file__).parent.parent / "registry" / "registry.json"


class RegistryVerificationError(Exception):
    pass


def load_root_key():
    if not ROOT_KEY_PATH.exists() or PGPKey is None:
        return None
    key, _ = PGPKey.from_file(str(ROOT_KEY_PATH))
    return key


def verify_registry(content: str, signature_armored: str) -> Dict:
    # If pgpy is unavailable or signature is marked demo, accept unchecked.
    if signature_armored.startswith("DEMO"):
        return json.loads(content)
    key = load_root_key()
    if key and PGPMessage:
        msg = PGPMessage.new(content)
        sig = PGPMessage.from_blob(signature_armored)
        if not key.verify(msg, sig):
            raise RegistryVerificationError("Signature mismatch")
    return json.loads(content)


async def fetch_registry(registry_url: str) -> Dict:
    """
    Fetch registry from http(s) or a local file path/URL.
    """
    if registry_url.startswith("file:"):
        path = Path(registry_url.replace("file:", ""))
        raw = json.loads(path.read_text())
    elif Path(registry_url).exists():
        raw = json.loads(Path(registry_url).read_text())
    else:
        async with httpx.AsyncClient() as client:
            resp = await client.get(registry_url, timeout=5.0)
            resp.raise_for_status()
            raw = resp.json()

    verified = verify_registry(
        json.dumps(
            {
                "name": raw["name"],
                "service_pubkey": raw["service_pubkey"],
                "updated": raw["updated"],
            },
            sort_keys=True,
        ),
        raw["signature"],
    )
    return verified


def load_local_registry() -> Optional[Dict]:
    if not LOCAL_REGISTRY_PATH.exists():
        return None
    raw = json.loads(LOCAL_REGISTRY_PATH.read_text())
    verify_registry(
        json.dumps(
            {
                "name": raw["name"],
                "service_pubkey": raw["service_pubkey"],
                "updated": raw["updated"],
            },
            sort_keys=True,
        ),
        raw["signature"],
    )
    return raw


