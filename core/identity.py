import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

from nacl import encoding, signing

DEFAULT_ID_PATH = Path.home() / ".potato" / "identity.json"


@dataclass
class Identity:
    public_key: str
    secret_key: str

    @property
    def signing_key(self) -> signing.SigningKey:
        return signing.SigningKey(self.secret_key, encoder=encoding.HexEncoder)

    @property
    def verify_key(self) -> signing.VerifyKey:
        return self.signing_key.verify_key

    def to_json(self) -> str:
        return json.dumps(
            {"public_key": self.public_key, "secret_key": self.secret_key}, indent=2
        )


def generate_identity() -> Identity:
    sk = signing.SigningKey.generate()
    pk_hex = sk.verify_key.encode(encoder=encoding.HexEncoder).decode()
    sk_hex = sk.encode(encoder=encoding.HexEncoder).decode()
    return Identity(public_key=pk_hex, secret_key=sk_hex)


def load_or_create_identity(path: Path = DEFAULT_ID_PATH) -> Identity:
    if path.exists():
        data = json.loads(path.read_text())
        return Identity(public_key=data["public_key"], secret_key=data["secret_key"])
    path.parent.mkdir(parents=True, exist_ok=True)
    ident = generate_identity()
    path.write_text(ident.to_json())
    return ident


def export_keys(identity: Identity) -> Tuple[str, str]:
    return identity.public_key, identity.secret_key


