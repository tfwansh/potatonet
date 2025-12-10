from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class PeerInfo:
    pubkey: str
    address: str  # host:port
    last_seen: float
    metadata: Dict[str, str] = field(default_factory=dict)


class PeerStore:
    def __init__(self, max_peers: int = 20):
        self.max_peers = max_peers
        self.peers: Dict[str, PeerInfo] = {}

    def upsert(self, peer: PeerInfo):
        self.peers[peer.pubkey] = peer
        if len(self.peers) > self.max_peers:
            # prune oldest
            sorted_peers = sorted(self.peers.values(), key=lambda p: p.last_seen)
            for p in sorted_peers[:-self.max_peers]:
                self.peers.pop(p.pubkey, None)

    def get_random_path(self, length: int = 3) -> List[PeerInfo]:
        import random

        candidates = list(self.peers.values())
        if len(candidates) < length:
            return []
        return random.sample(candidates, length)

    def list_peers(self) -> List[PeerInfo]:
        return list(self.peers.values())


