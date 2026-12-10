"""Samery's Apple Music FLAC worker. The bot-facing protocol is JSON lines."""

from __future__ import annotations

import argparse
import asyncio
from contextlib import suppress
from http.cookiejar import MozillaCookieJar
import json
import os
from pathlib import Path
import re
import shutil
import sys
import traceback
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

import httpx
import m3u8
from mutagen.mp4 import MP4, MP4Cover

from .audio import to_flac
from .catalog import collect
from .cli import AppleLink
from .local_media import Samples, playback_url
from .mp4 import restore_alac
from .session import HOME, AppleSessionError, get_account_info, get_token
from .transport import _download_once, failure_code, verify_complete

CATALOG = "https://amp-api.music.apple.com"


class AppleMusic:
    def __init__(self, client: httpx.AsyncClient, region: str):
        self.client = client
        self.region = region

    async def request(self, method: str, url: str, **kwargs) -> dict:
        for attempt in range(3):
            try:
                response = await self.client.request(method, url, **kwargs)
                if response.status_code in {401, 403}:
                    raise AppleSessionError("account_rejected")
                if response.status_code not in {429, 500, 502, 503, 504}:
                    response.raise_for_status()
                    result = response.json()
                    if not isinstance(result, dict) or result.get("errors") or result.get("dialog"):
                        raise AppleSessionError("apple_response")
                    return result
            except httpx.TransportError:
                if attempt == 2:
                    raise AppleSessionError("network") from None
            except (httpx.HTTPStatusError, ValueError):
                raise AppleSessionError("apple_response") from None
            if attempt < 2:
                await asyncio.sleep(attempt + 1)
        raise AppleSessionError("apple_unavailable")

    async def get_song(self, track_id: str, lyrics: bool) -> dict:
        url = f"{CATALOG}/v1/catalog/{self.region}/songs/{track_id}"
        params = {"include": "lyrics"} if lyrics else None
        result = await self.request("GET", url, params=params)
        track = result["data"][0]
        if track["id"] != track_id:
            raise AppleSessionError("apple_response")
        return track

    async def get_album(self, identifier: str) -> dict:
        return await self.request("GET", f"{CATALOG}/v1/catalog/{self.region}/albums/{identifier}")

    async def get_playlist(self, identifier: str) -> dict:
        return await self.request("GET", f"{CATALOG}/v1/catalog/{self.region}/playlists/{identifier}")

    async def get_extended_api_data(self, uri: str, _href: str) -> dict:
        target = urlsplit(uri)
        if target.scheme or target.netloc or not target.path.startswith("/v1/catalog/"):
            raise AppleSessionError("apple_response")
        return await self.request("GET", CATALOG + uri)

def emit(event: str, **fields) -> None:
    os.write(1, (json.dumps({"event": event, **fields}) + "\n").encode())


def media_url(url: str) -> str:
    parts = urlsplit(url)
    hostname = parts.hostname or ""
    if parts.scheme != "https" or parts.username or parts.password or parts.port is not None:
        raise AppleSessionError("apple_response")
    if not hostname.endswith((".itunes.apple.com", ".music.apple.com", ".mzstatic.com")):
        raise AppleSessionError("apple_response")
    return url


async def media_response(client: httpx.AsyncClient, url: str) -> httpx.Response:
    response = await client.get(media_url(url), follow_redirects=False)
    response.raise_for_status()
    return response


async def select_lossless(client: httpx.AsyncClient, track_id: str, playlist_port: int) -> tuple[str, str, bool]:
    master_url = media_url(await playback_url(track_id, playlist_port))
    master = m3u8.loads((await media_response(client, master_url)).text)
    variants = [
        item for item in master.playlists
        if "alac" in (item.stream_info.codecs or "").split(",")
        or (item.stream_info.audio or "").startswith("audio-alac-")
    ]
    if not variants:
        raise AppleSessionError("lossless_unavailable")
    choice = max(variants, key=lambda item: item.stream_info.average_bandwidth or item.stream_info.bandwidth or 0)
    stream_url = media_url(urljoin(master_url, choice.uri))
    stream = m3u8.loads((await media_response(client, stream_url)).text)
    if not stream.is_endlist or not stream.segments:
        raise AppleSessionError("track_download_failed")
    for segment in stream.segments:
        media_url(urljoin(stream_url, segment.uri))
        if segment.init_section:
            media_url(urljoin(stream_url, segment.init_section.uri))
    keys = [
        key.uri for key in stream.keys if key and key.keyformat == "com.apple.streamingkeydelivery"
        and key.uri and key.uri.startswith("skd://") and key.uri != "skd://itunes.apple.com/P000000000/s1/e1"
    ]
    if not keys:
        raise AppleSessionError("wrapper_unavailable")
    return stream_url, keys[0], not bool(choice.stream_info.audio)


def lyrics_from(resource: dict) -> tuple[str, str]:
    rows = resource.get("relationships", {}).get("lyrics", {}).get("data", [])
    source = rows[0].get("attributes", {}).get("ttml") if rows else None
    if not source or len(source) > 1024 * 1024:
        return "", ""
    root = ElementTree.fromstring(source)
    plain, synced = [], []
    for paragraph in root.iter("{http://www.w3.org/ns/ttml}p"):
        text = " ".join("".join(paragraph.itertext()).split())
        if not text:
            continue
        plain.append(text)
        time = paragraph.get("begin", "")
        clock = re.fullmatch(r"(?:(\d+):)?(\d{1,2}):(\d{2})(?:\.(\d{1,3}))?", time)
        seconds = re.fullmatch(r"(\d+)(?:\.(\d{1,3}))?s", time)
        if clock:
            hours, minutes, second, fraction = clock.groups()
            stamp = int(hours or 0) * 3600 + int(minutes) * 60 + int(second)
        elif seconds:
            stamp, fraction = seconds.groups()
            stamp = int(stamp)
        else:
            continue
        synced.append(f"[{stamp // 60:02}:{stamp % 60:02}.{(fraction or '').ljust(2, '0')[:2]}]{text}")
    return "\n".join(plain), "\n".join(synced)


async def write_tags(path: Path, client: httpx.AsyncClient, track_id: str, metadata: dict, plain: str) -> None:
    audio = MP4(path)
    fields = {"\xa9nam": "name", "\xa9ART": "artistName", "\xa9alb": "albumName", "\xa9day": "releaseDate"}
    for tag, field in fields.items():
        if value := metadata.get(field):
            audio[tag] = [str(value)]
    if int(track_id) < 2**32:
        audio["cnID"] = [int(track_id)]
    for tag, field in (("trkn", "trackNumber"), ("disk", "discNumber")):
        if value := metadata.get(field):
            audio[tag] = [(int(value), 0)]
    if plain:
        audio["\xa9lyr"] = [plain]
    if url := (metadata.get("artwork") or {}).get("url"):
        with suppress(AppleSessionError, httpx.HTTPError, ValueError):
            response = await media_response(client, url.replace("{w}", "600").replace("{h}", "600"))
            cover = response.content
            if len(cover) < 3 * 1024 * 1024 and cover.startswith(b"\xff\xd8\xff"):
                audio["covr"] = [MP4Cover(cover, imageformat=MP4Cover.FORMAT_JPEG)]
            elif len(cover) < 3 * 1024 * 1024 and cover.startswith(b"\x89PNG"):
                audio["covr"] = [MP4Cover(cover, imageformat=MP4Cover.FORMAT_PNG)]
    audio.save()


async def download(api: AppleMusic, client: httpx.AsyncClient, args, track_id: str, index: int) -> bool:
    track = await api.get_song(track_id, args.lyrics)
    metadata = track["attributes"]
    title = metadata.get("name") or "Apple Music"
    stream, resource, single_resource = await select_lossless(client, track_id, args.playlist_port)
    temporary = Path(args.output).resolve()
    encrypted = temporary / f"{track_id}.encrypted.mp4"
    source = temporary / f"{track_id}.m4a"
    destination = source.with_suffix(".flac")
    lrc = source.with_suffix(".lrc")
    try:
        emit("stage", stage="download", title=title, index=index)
        for attempt in range(3):
            try:
                await asyncio.to_thread(_download_once, stream, str(encrypted), True)
                break
            except Exception as error:
                if attempt == 2 or failure_code(error) != "stream_network":
                    raise
                await asyncio.sleep(2**attempt)
        emit("stage", stage="prepare", title=title, index=index)
        async with Samples(track_id, resource, args.decrypt_port) as samples:
            await restore_alac(encrypted, source, samples, single_resource, args.ffmpeg)
        plain = synced = ""
        if args.lyrics:
            with suppress(ElementTree.ParseError):
                plain, synced = lyrics_from(track)
        await write_tags(source, client, track_id, metadata, plain)
        _, quality = await asyncio.to_thread(to_flac, source, args.ffmpeg, args.ffprobe)
        await asyncio.to_thread(verify_complete, destination, track, args.ffmpeg, args.ffprobe)
        if synced:
            from mutagen.flac import FLAC

            lrc.write_text(synced + "\n", encoding="utf-8")
            audio = FLAC(destination)
            audio["syncedlyrics"] = [synced]
            audio.save()
        emit(
            "track", path=str(destination), id=track_id, title=title, artist=metadata.get("artistName", ""),
            album=metadata.get("albumName", ""), date=metadata.get("releaseDate", ""),
            disc=metadata.get("discNumber"), track=metadata.get("trackNumber"), format="FLAC",
            lyrics=str(lrc) if synced else "", **quality,
        )
        return bool(await asyncio.to_thread(sys.stdin.readline))
    finally:
        for path in (encrypted, source, destination, lrc):
            path.unlink(missing_ok=True)


async def run(args) -> None:
    cookies = MozillaCookieJar(args.cookies)
    cookies.load(ignore_discard=True, ignore_expires=True)
    user_token = next(
        (c.value for c in cookies if c.name == "media-user-token" and c.domain == ".music.apple.com" and not c.is_expired()),
        None,
    )
    if not user_token:
        raise AppleSessionError("account_rejected")
    token = await get_token()
    account = await get_account_info(token, user_token)
    subscription = account.get("meta", {}).get("subscription", {})
    if not subscription.get("active"):
        raise AppleSessionError("subscription")
    if args.check:
        emit("ready")
        return
    link = AppleLink.parse(args.url)
    headers = {"authorization": f"Bearer {token}", "origin": HOME, "cookie": f"media-user-token={user_token}"}
    timeout = httpx.Timeout(45, connect=30)
    async with httpx.AsyncClient(headers=headers, timeout=timeout) as auth, httpx.AsyncClient(timeout=timeout) as media:
        api = AppleMusic(auth, link.region)
        if link.kind == "song":
            tracks = [{"id": link.identifier}]
        else:
            collection = await collect(api, link.url)
            if args.catalog:
                emit("collection", **collection)
                return
            tracks = collection["tracks"]
        failed = count = 0
        for count, item in enumerate(tracks[: args.limit], 1):
            try:
                if not await download(api, media, args, item["id"], count):
                    return
            except Exception as error:
                failed += 1
                last = traceback.extract_tb(error.__traceback__)[-1]
                emit(
                    "track_error", code=getattr(error, "code", None) or failure_code(error),
                    error_type=type(error).__name__, error_location=f"{Path(last.filename).name}:{last.lineno}",
                )
        if len(tracks) > args.limit:
            emit("limit", count=args.limit)
        emit("done", count=count, failed=failed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cookies", required=True)
    parser.add_argument("--url", default="")
    parser.add_argument("--output", default=".")
    parser.add_argument("--codec", default="flac", choices=("flac",))
    parser.add_argument("--ffmpeg", default=shutil.which("ffmpeg") or "ffmpeg")
    parser.add_argument("--ffprobe", default=shutil.which("ffprobe") or "ffprobe")
    parser.add_argument("--lyrics", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--catalog", action="store_true")
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--playlist-port", default=20020, type=int)
    parser.add_argument("--decrypt-port", default=10020, type=int)
    args = parser.parse_args()
    # Provider helpers may use stdout for progress. Only explicit protocol events go to the bot.
    sys.stdout = sys.stderr
    try:
        asyncio.run(run(args))
    except Exception as error:
        emit("error", code=getattr(error, "code", None) or failure_code(error), kind=type(error).__name__)


if __name__ == "__main__":
    main()
