"""Client for the operator's separately running loopback media service."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
import struct
from urllib.parse import urlsplit


HOST = "127.0.0.1"
PREFETCH_RESOURCE = "skd://itunes.apple.com/P000000000/s1/e1"


class LocalMediaError(OSError):
    code = "wrapper_unavailable"


@asynccontextmanager
async def connection(port: int):
    reader, writer = await asyncio.wait_for(asyncio.open_connection(HOST, port), timeout=10)
    try:
        yield reader, writer
    finally:
        writer.close()
        with suppress(OSError):
            await writer.wait_closed()


def identifier(value: str) -> bytes:
    result = value.encode("ascii")
    if not result.isdigit() or len(result) > 24:
        raise LocalMediaError("Invalid media ID")
    return result


async def playback_url(track: str, port: int) -> str:
    label = identifier(track)
    async with connection(port) as (reader, writer):
        writer.write(bytes([len(label)]) + label)
        await writer.drain()
        return (await asyncio.wait_for(reader.readline(), timeout=90)).strip(b"\x00\r\n").decode("ascii")


class Samples:
    def __init__(self, track: str, resource: str, port: int):
        self.track = track
        self.resource = resource
        self.port = port
        self.active = None

    async def __aenter__(self):
        self.socket = connection(self.port)
        self.reader, self.writer = await self.socket.__aenter__()
        return self

    async def __aexit__(self, *error):
        if self.active is not None:
            with suppress(OSError):
                self.writer.write(struct.pack("<I", 0))
                await self.writer.drain()
        await self.socket.__aexit__(*error)

    async def select(self, description: int, single_resource: bool) -> None:
        if description == 1 and not single_resource:
            track, resource = "0", PREFETCH_RESOURCE
        else:
            track, resource = self.track, self.resource
        if self.active == (track, resource):
            return
        media = identifier(track)
        if urlsplit(resource).scheme != "skd":
            raise LocalMediaError("Invalid media resource")
        label = resource.encode("ascii")
        if not 1 <= len(label) <= 255:
            raise LocalMediaError("Invalid media resource length")
        if self.active is not None:
            self.writer.write(struct.pack("<I", 0))
        self.writer.write(bytes([len(media)]) + media + bytes([len(label)]) + label)
        await self.writer.drain()
        self.active = track, resource

    async def decode(self, packet: bytes) -> bytes:
        if self.active is None or not 1 <= len(packet) <= 1024 * 1024:
            raise LocalMediaError("Invalid sample request")
        self.writer.write(struct.pack("<I", len(packet)) + packet)
        await self.writer.drain()
        try:
            return await asyncio.wait_for(self.reader.readexactly(len(packet)), timeout=90)
        except (asyncio.IncompleteReadError, OSError, TimeoutError):
            raise LocalMediaError("The local media service did not return a complete sample") from None
