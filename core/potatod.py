import asyncio
import base64
import json
import os
import random
import signal
import time
from typing import Dict, Optional

import httpx
import typer
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from nacl import encoding, public, signing

from core.crypto import build_onion, unseal_layer
from core.identity import Identity, load_or_create_identity
from core.peer import PeerInfo, PeerStore

app = FastAPI(title="PotatoNet Daemon API", docs_url=None, redoc_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
cli = typer.Typer(add_completion=False)


def identity_to_curve(identity: Identity) -> public.PrivateKey:
    sk = signing.SigningKey(identity.secret_key, encoder=encoding.HexEncoder)
    return sk.to_curve25519_private_key()


class PotatoDaemon:
    def __init__(self, listen_host: str, listen_port: int, bootstrap: Optional[str]):
        self.listen_host = listen_host
        self.listen_port = listen_port
        self.identity = load_or_create_identity()
        self.curve_sk = identity_to_curve(self.identity)
        self.peer_store = PeerStore()
        self.services: Dict[str, str] = {}  # service_pubkey -> local url
        self.bootstrap = bootstrap
        self.server: Optional[asyncio.AbstractServer] = None

    async def start(self):
        self.server = await asyncio.start_server(
            self.handle_connection, self.listen_host, self.listen_port
        )
        addr = self.server.sockets[0].getsockname()
        print(f"[potatod] listening on {addr}")
        if self.bootstrap:
            asyncio.create_task(self.bootstrap_connect(self.bootstrap))

    async def bootstrap_connect(self, address: str):
        try:
            host, port = address.split(":")
            reader, writer = await asyncio.open_connection(host, int(port))
            await self.perform_handshake(reader, writer)
            writer.close()
            await writer.wait_closed()
            print(f"[potatod] bootstrapped to {address}")
        except Exception as exc:
            print(f"[potatod] bootstrap failed: {exc}")

    async def perform_handshake(self, reader: asyncio.StreamReader, writer):
        hello = {
            "type": "hello",
            "pubkey": self.identity.public_key,
            "address": f"{self.listen_host}:{self.listen_port}",
            "peers": [
                {"pubkey": p.pubkey, "address": p.address}
                for p in self.peer_store.list_peers()
            ],
        }
        writer.write(json.dumps(hello).encode() + b"\n")
        await writer.drain()
        remote = await reader.readline()
        if not remote:
            return
        data = json.loads(remote.decode())
        if data.get("type") != "hello":
            return
        now = time.time()
        peer = PeerInfo(
            pubkey=data["pubkey"], address=data["address"], last_seen=now, metadata={}
        )
        self.peer_store.upsert(peer)
        for p in data.get("peers", []):
            self.peer_store.upsert(
                PeerInfo(pubkey=p["pubkey"], address=p["address"], last_seen=now)
            )

    async def handle_connection(self, reader: asyncio.StreamReader, writer):
        try:
            remote_hello = await reader.readline()
            if not remote_hello:
                writer.close()
                return
            data = json.loads(remote_hello.decode())
            if data.get("type") == "hello":
                # respond with our hello
                now = time.time()
                peer = PeerInfo(
                    pubkey=data["pubkey"],
                    address=data["address"],
                    last_seen=now,
                    metadata={},
                )
                self.peer_store.upsert(peer)
                await self.perform_handshake(reader, writer)
                return
            elif data.get("type") == "relay":
                payload_b64 = data["payload"]
                payload = base64.b64decode(payload_b64)
                layer = unseal_layer(self.curve_sk, payload)
                if layer.next_hop == "LOCAL":
                    await self.deliver_local(layer.payload)
                else:
                    await self.forward(layer.next_hop, layer.payload)
            else:
                print("[potatod] unknown packet")
        except Exception as exc:
            print(f"[potatod] connection error: {exc}")
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    async def forward(self, next_pubkey: str, payload: bytes):
        peer = self.peer_store.peers.get(next_pubkey)
        if not peer:
            print(f"[potatod] missing peer {next_pubkey}")
            return
        host, port = peer.address.split(":")
        try:
            reader, writer = await asyncio.open_connection(host, int(port))
            packet = {
                "type": "relay",
                "payload": base64.b64encode(payload).decode(),
            }
            writer.write(json.dumps(packet).encode() + b"\n")
            await writer.drain()
            writer.close()
            await writer.wait_closed()
        except Exception as exc:
            print(f"[potatod] forward failed to {peer.address}: {exc}")

    async def deliver_local(self, inner_payload: bytes):
        try:
            decoded = json.loads(inner_payload.decode())
        except Exception:
            print("[potatod] failed to decode local payload")
            return
        service_key = decoded.get("service_key")
        body = decoded.get("body")
        url = self.services.get(service_key)
        if not url:
            print(f"[potatod] unknown service {service_key}")
            return None
        async with httpx.AsyncClient() as client:
            try:
                resp = await client.post(url, json=body, timeout=5.0)
                print(
                    f"[potatod] delivered to local service {service_key}: {resp.status_code}"
                )
                # Return parsed JSON when available for single-node flows
                try:
                    return resp.json()
                except Exception:
                    return {"status": resp.status_code}
            except Exception as exc:
                print(f"[potatod] local delivery error: {exc}")
                return None

    async def send_to_service(self, service_key: str, body: dict):
        path = self.peer_store.get_random_path(3)
        payload = json.dumps({"service_key": service_key, "body": body}).encode()
        if len(path) < 3:
            # fallback: if hosting service locally, deliver directly without circuit
            if service_key in self.services:
                return await self.deliver_local(payload)
            raise RuntimeError("Not enough peers to build a circuit")
        pubkeys = [p.pubkey for p in path]
        onion = build_onion(pubkeys, payload)
        # entry is first in pubkeys list
        await self.forward(pubkeys[0], onion)
        return {"status": "sent"}

    def register_service(self, service_pubkey: str, local_url: str):
        self.services[service_pubkey] = local_url
        print(f"[potatod] registered service {service_pubkey} -> {local_url}")


daemon_instance: Optional[PotatoDaemon] = None


@app.get("/peers")
def peers():
    return {
        "peers": [
            {"pubkey": p.pubkey, "address": p.address, "last_seen": p.last_seen}
            for p in daemon_instance.peer_store.list_peers()
        ]
    }


@app.post("/send")
async def send(service_key: str, body: dict):
    try:
        result = await daemon_instance.send_to_service(service_key, body)
        return result or {"status": "sent"}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/register_service")
def register_service(service_key: str, local_url: str):
    daemon_instance.register_service(service_key, local_url)
    return {"status": "registered"}


@cli.command()
def run(
    host: str = typer.Option("0.0.0.0", help="Overlay listen host"),
    port: int = typer.Option(4040, help="Overlay listen port"),
    api_port: int = typer.Option(8080, help="Local API port"),
    bootstrap: Optional[str] = typer.Option(None, help="Bootstrap peer host:port"),
):
    """
    Start the PotatoNet daemon with overlay listener and local API.
    """

    global daemon_instance
    daemon_instance = PotatoDaemon(host, port, bootstrap)

    async def main():
        await daemon_instance.start()
        config = uvicorn.Config(app, host="127.0.0.1", port=api_port, log_level="warning")
        server = uvicorn.Server(config)
        await server.serve()

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("[potatod] shutdown")


if __name__ == "__main__":
    cli()


