"""Rewrite single-track fragmented ALAC after the local media service returns samples."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import mmap
import struct
import subprocess


class ContainerError(ValueError):
    pass


@dataclass(frozen=True)
class Box:
    kind: bytes
    start: int
    payload: int
    end: int


def boxes(data, start: int = 0, end: int | None = None):
    end = len(data) if end is None else end
    while start < end:
        if start + 8 > end:
            raise ContainerError("Truncated MP4 header")
        size, kind = struct.unpack_from(">I4s", data, start)
        header = 8
        if size == 1:
            if start + 16 > end:
                raise ContainerError("Truncated extended MP4 header")
            size = struct.unpack_from(">Q", data, start + 8)[0]
            header = 16
        if size == 0:
            size = end - start
        if not header <= size <= end - start:
            raise ContainerError("Invalid MP4 box size")
        yield Box(kind, start, start + header, start + size)
        start += size


def box(kind: bytes, content: bytes) -> bytes:
    return struct.pack(">I4s", len(content) + 8, kind) + content


def read_uint(data, offset: int) -> int:
    if offset + 4 > len(data):
        raise ContainerError("Truncated MP4 field")
    return struct.unpack_from(">I", data, offset)[0]


def one(children: list[Box], kind: bytes) -> Box:
    matching = [child for child in children if child.kind == kind]
    if len(matching) != 1:
        raise ContainerError(f"Expected one {kind.decode('ascii')} box")
    return matching[0]


def sample_descriptions(content: bytes) -> tuple[bytes, tuple[bool, ...]]:
    entries = list(boxes(content, 8))
    if not entries or len(entries) != read_uint(content, 4):
        raise ContainerError("Invalid audio sample descriptions")
    rebuilt = [content[:8]]
    protected = []
    for entry in entries:
        children = list(boxes(content, entry.payload + 28, entry.end))
        one(children, b"alac")
        if entry.kind == b"enca":
            protection = one(children, b"sinf")
            scheme_boxes = list(boxes(content, protection.payload, protection.end))
            scheme = one(scheme_boxes, b"schm")
            original = one(scheme_boxes, b"frma")
            info = one(scheme_boxes, b"schi")
            tenc = one(list(boxes(content, info.payload, info.end)), b"tenc")
            if (
                content[original.payload:original.end] != b"alac"
                or content[scheme.payload + 4:scheme.payload + 8] != b"cbcs"
                or content[tenc.payload + 5:tenc.payload + 8] != b"\x00\x01\x00"
            ):
                raise ContainerError("Unsupported ALAC sample protection")
            protected.append(True)
        elif entry.kind == b"alac":
            protected.append(False)
        else:
            raise ContainerError("The container does not hold ALAC audio")
        audio_header = content[entry.payload:entry.payload + 28]
        extensions = b"".join(content[c.start:c.end] for c in children if c.kind != b"sinf")
        rebuilt.append(box(b"alac", audio_header + extensions))
    return b"".join(rebuilt), tuple(protected)


def clear_movie(content: bytes) -> tuple[bytes, tuple[bool, ...], tuple[int, int, int]]:
    description_modes = ()
    defaults = ()
    track_count = 0

    def rebuild(data: bytes) -> bytes:
        nonlocal track_count, description_modes, defaults
        result = []
        for item in boxes(data):
            child = data[item.payload:item.end]
            if item.kind == b"trak":
                track_count += 1
            if item.kind in {b"trak", b"mdia", b"minf", b"stbl", b"mvex"}:
                result.append(box(item.kind, rebuild(child)))
            elif item.kind == b"stsd":
                clear, description_modes = sample_descriptions(child)
                result.append(box(item.kind, clear))
            elif item.kind == b"trex":
                if defaults or len(child) < 24:
                    raise ContainerError("Unsupported track defaults")
                defaults = (read_uint(child, 4), read_uint(child, 8), read_uint(child, 16))
                result.append(data[item.start:item.end])
            elif item.kind != b"pssh":
                result.append(data[item.start:item.end])
        return b"".join(result)

    result = rebuild(content)
    if track_count != 1 or not description_modes or not defaults:
        raise ContainerError("Expected one fragmented ALAC track")
    return box(b"moov", result), description_modes, defaults


def fragment_defaults(header: bytes, defaults: tuple[int, int, int]) -> tuple[int, int]:
    flags = read_uint(header, 0) & 0xFFFFFF
    track, description, size = defaults
    if read_uint(header, 4) != track or not flags & 0x020000 or flags & 0x000001:
        raise ContainerError("Unsupported fragment data offsets")
    pos = 8
    if flags & 0x000002:
        description = read_uint(header, pos)
        pos += 4
    if flags & 0x000008:
        pos += 4
    if flags & 0x000010:
        size = read_uint(header, pos)
    return description, size


def sample_runs(run: bytes, default_size: int) -> tuple[int, list[int]]:
    flags = read_uint(run, 0) & 0xFFFFFF
    count = read_uint(run, 4)
    if not flags & 1 or not 1 <= count <= 100_000 or len(run) < 12:
        raise ContainerError("Missing or invalid sample run offsets")
    offset = struct.unpack_from(">i", run, 8)[0]
    pos = 16 if flags & 4 else 12
    sizes = []
    for _ in range(count):
        if flags & 0x100:
            pos += 4
        size = read_uint(run, pos) if flags & 0x200 else default_size
        if size <= 0:
            raise ContainerError("Invalid ALAC packet size")
        sizes.append(size)
        if flags & 0x200:
            pos += 4
        if flags & 0x400:
            pos += 4
        if flags & 0x800:
            pos += 4
    if pos != len(run):
        raise ContainerError("Invalid sample run length")
    return offset, sizes


def encrypted_ranges(content: bytes, sizes: list[int]) -> list[tuple[int, int]]:
    flags = read_uint(content, 0) & 0xFFFFFF
    if read_uint(content, 4) != len(sizes) or flags not in {0, 2}:
        raise ContainerError("Unsupported sample encryption table")
    if flags == 0 and len(content) == 8:
        return [(0, size - size % 16) for size in sizes]
    if flags != 2 or len(content) != 8 + len(sizes) * 8:
        raise ContainerError("Unsupported ALAC subsample layout")
    ranges = []
    for cursor, size in enumerate(sizes):
        parts, clear, encrypted = struct.unpack_from(">HHI", content, 8 + cursor * 8)
        if parts != 1 or clear + encrypted > size:
            raise ContainerError("Invalid ALAC subsample range")
        ranges.append((clear, encrypted - encrypted % 16))
    return ranges


async def clear_fragment(source, item: Box, media: Box, modes, defaults, samples, single_key: bool) -> tuple[bytes, bytes]:
    blob = source[item.payload:item.end]
    children = list(boxes(blob))
    container = one(children, b"traf")
    fragments = list(boxes(blob, container.payload, container.end))
    header = one(fragments, b"tfhd")
    description, default_size = fragment_defaults(blob[header.payload:header.end], defaults)
    if not 1 <= description <= len(modes) or any(t.kind in {b"sbgp", b"sgpd"} for t in fragments):
        raise ContainerError("Unsupported sample encryption group")
    runs = [t for t in fragments if t.kind == b"trun"]
    if not runs:
        raise ContainerError("Missing fragment sample runs")
    positions, sizes = [], []
    end = media.payload
    for run in runs:
        offset, lengths = sample_runs(blob[run.payload:run.end], default_size)
        cursor = item.start + offset
        if cursor < end or cursor + sum(lengths) > media.end:
            raise ContainerError("Sample runs fall outside their media data")
        for size in lengths:
            positions.append(cursor - media.payload)
            cursor += size
        sizes.extend(lengths)
        end = cursor
    payload = bytearray(source[media.payload:media.end])
    if modes[description - 1]:
        encryption = one(fragments, b"senc")
        ranges = encrypted_ranges(blob[encryption.payload:encryption.end], sizes)
        await samples.select(description, single_key)
        for offset, (clear, length) in zip(positions, ranges, strict=True):
            start = offset + clear
            if length:
                payload[start:start + length] = await samples.decode(bytes(payload[start:start + length]))
    removed = {b"senc", b"saiz", b"saio"}
    delta = -sum(t.end - t.start for t in fragments if t.kind in removed)
    if media.payload - media.start == 16:
        delta -= 8  # The rewritten media box uses a short header.
    clean = []
    for part in fragments:
        if part.kind == b"trun":
            data = bytearray(blob[part.payload:part.end])
            struct.pack_into(">i", data, 8, struct.unpack_from(">i", data, 8)[0] + delta)
            clean.append(box(part.kind, data))
        elif part.kind not in removed:
            clean.append(blob[part.start:part.end])
    traf = box(b"traf", b"".join(clean))
    return (
        box(b"moof", b"".join(traf if item.kind == b"traf" else blob[item.start:item.end] for item in children)),
        box(b"mdat", payload),
    )


async def restore_alac(source: Path, destination: Path, samples, single_key: bool, ffmpeg: str) -> None:
    intermediate = destination.with_suffix(".fragments.mp4")
    try:
        with source.open("rb") as handle, mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ) as media:
            top = list(boxes(media))
            movie = one(top, b"moov")
            stream_header = one(top, b"ftyp")
            clear, modes, defaults = clear_movie(media[movie.payload:movie.end])
            pairs = []
            for position, item in enumerate(top[:-1]):
                if item.kind == b"moof":
                    following = top[position + 1]
                    if following.kind != b"mdat":
                        raise ContainerError("Missing media data after fragment")
                    pairs.append((item, following))
            if not pairs or len(pairs) != sum(item.kind == b"moof" for item in top):
                raise ContainerError("Incomplete fragmented source")
            with intermediate.open("wb") as output:
                output.write(media[stream_header.start:stream_header.end])
                output.write(clear)
                for fragment, data in pairs:
                    header, payload = await clear_fragment(media, fragment, data, modes, defaults, samples, single_key)
                    output.write(header)
                    output.write(payload)
        subprocess.run(
            [ffmpeg, "-v", "error", "-nostdin", "-y", "-i", str(intermediate), "-map", "0:a:0", "-c:a", "copy", str(destination)],
            check=True, capture_output=True, timeout=180,
        )
    finally:
        intermediate.unlink(missing_ok=True)
