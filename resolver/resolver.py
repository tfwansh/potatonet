import asyncio
from dataclasses import dataclass
from typing import Dict, Optional

from resolver.registry import fetch_registry, load_local_registry

REGISTRY_SERVICE = "registry.potato"


@dataclass
class ResolutionResult:
    name: str
    service_pubkey: str
    updated: str


class PotatoResolver:
    def __init__(self, registry_url: Optional[str] = None):
        # For MVP the registry lives at registry.potato, but we allow overriding with http(s)
        self.registry_url = registry_url
        self.cache: Dict[str, ResolutionResult] = {}

    @staticmethod
    def is_potato_name(name: str) -> bool:
        return name.endswith(".potato")

    async def resolve(self, name: str) -> ResolutionResult:
        if not self.is_potato_name(name):
            raise ValueError("Only .potato names are supported")
        if name in self.cache:
            return self.cache[name]

        # For MVP, registry_url can be file:// or http://; if None, use local registry cache
        if self.registry_url is None:
            local = load_local_registry()
            if not local:
                raise RuntimeError("No local registry available")
            reg = local
        else:
            reg = await fetch_registry(self.registry_url)

        if reg["name"] != name:
            raise RuntimeError("Registry entry does not match requested name")

        result = ResolutionResult(
            name=reg["name"],
            service_pubkey=reg["service_pubkey"],
            updated=reg["updated"],
        )
        self.cache[name] = result
        return result


# convenience helper
def resolve_sync(name: str, registry_url: Optional[str] = None) -> ResolutionResult:
    resolver = PotatoResolver(registry_url)
    return asyncio.run(resolver.resolve(name))


