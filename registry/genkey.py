from pathlib import Path

from pgpy import PGPKey, PGPUID
from pgpy.constants import (
    CompressionAlgorithm,
    HashAlgorithm,
    KeyFlags,
    PubKeyAlgorithm,
    SymmetricKeyAlgorithm,
)


def main():
    key = PGPKey.new(PubKeyAlgorithm.EdDSA, 256)
    uid = PGPUID.new("PotatoNet Root", email="root@potato")
    key.add_uid(
        uid,
        usage={KeyFlags.Sign},
        hashes=[HashAlgorithm.SHA256],
        ciphers=[SymmetricKeyAlgorithm.AES256],
        compression=[CompressionAlgorithm.ZLIB],
    )
    root_dir = Path(__file__).parent
    root_dir.mkdir(exist_ok=True)
    (root_dir / "root_privkey.asc").write_text(str(key))
    (root_dir / "root_pubkey.asc").write_text(str(key.pubkey))
    print("generated root keys")


if __name__ == "__main__":
    main()


