"""
Utility script to sign registry entries with the root PGP key.
"""
import json
from pathlib import Path

from pgpy import PGPKey, PGPMessage

ROOT_PRIV = Path(__file__).parent / "root_privkey.asc"
REGISTRY_PATH = Path(__file__).parent / "registry.json"


def sign_entry(name: str, service_pubkey: str, updated: str):
    key, _ = PGPKey.from_file(str(ROOT_PRIV))
    payload = json.dumps(
        {"name": name, "service_pubkey": service_pubkey, "updated": updated},
        sort_keys=True,
    )
    msg = PGPMessage.new(payload)
    sig = key.sign(msg)
    data = json.loads(payload)
    data["signature"] = str(sig)
    REGISTRY_PATH.write_text(json.dumps(data, indent=2))
    print(f"Wrote registry entry to {REGISTRY_PATH}")


if __name__ == "__main__":
    sign_entry("search.potato", "ed25519:DEMO_SERVICE_KEY", "2025-01-01T12:00:00Z")


