import os
from dataclasses import dataclass
from typing import List

from nacl import public, utils
from nacl.encoding import HexEncoder

LAYER_PAD = 16


@dataclass
class Layer:
    next_hop: str
    payload: bytes


def generate_x25519_keypair() -> public.PrivateKey:
    return public.PrivateKey.generate()


def seal_layer(receiver_pubkey_hex: str, inner_payload: bytes, next_hop: str) -> bytes:
    recv_key = public.PublicKey(receiver_pubkey_hex, encoder=HexEncoder)
    eph = generate_x25519_keypair()
    box = public.Box(eph, recv_key)
    plaintext = next_hop.encode() + b"|" + inner_payload
    nonce = utils.random(public.Box.NONCE_SIZE)
    sealed = eph.public_key.encode(encoder=HexEncoder) + b":" + box.encrypt(
        plaintext, nonce
    )
    return sealed


def unseal_layer(secret_key: public.PrivateKey, payload: bytes) -> Layer:
    eph_hex, ciphertext = payload.split(b":", 1)
    eph = public.PublicKey(eph_hex, encoder=HexEncoder)
    box = public.Box(secret_key, eph)
    decoded = box.decrypt(ciphertext)
    next_hop, inner = decoded.split(b"|", 1)
    return Layer(next_hop=next_hop.decode(), payload=inner)


def build_onion(path_pubkeys: List[str], final_payload: bytes) -> bytes:
    payload = final_payload
    for idx, hop_pub in enumerate(reversed(path_pubkeys)):
        # For the last hop (exit), mark next hop as "LOCAL"
        next_hop = "LOCAL" if idx == 0 else path_pubkeys[len(path_pubkeys) - idx]
        payload = seal_layer(hop_pub, payload, next_hop)
    return payload


