"""Samery's Apple Music download queue and local FLAC library."""

from __future__ import annotations

import argparse
import asyncio
from contextlib import asynccontextmanager, contextmanager, suppress
from dataclasses import dataclass
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import shutil
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit


class EngineError(Exception):
    pass


@dataclass(frozen=True)
class AppleLink:
    region: str
    kind: str
    identifier: str

    @classmethod
    def parse(cls, url: str) -> AppleLink:
        parts = urlsplit(url)
        match = re.fullmatch(
            r"/([a-zA-Z]{2})/(song|album|playlist)/(?:[^/]+/)?([^/]+)/?",
            parts.path,
        )
        if parts.scheme != "https" or parts.netloc.lower() != "music.apple.com" or not match:
            raise ValueError("Use an Apple Music song, album, or playlist link.")
        region, kind, identifier = match.groups()
        pattern = r"pl\.[\w-]+" if kind == "playlist" else r"[0-9]+"
        if not re.fullmatch(pattern, identifier, flags=re.ASCII):
            raise ValueError("The Apple Music link has an invalid ID.")
        selected = parse_qs(parts.query, keep_blank_values=True).get("i")
        if selected is not None:
            if kind not in {"song", "album"} or len(selected) != 1 or not re.fullmatch(r"[0-9]+", selected[0]):
                raise ValueError("The Apple Music link has an invalid track selection.")
            kind, identifier = "song", selected[0]
        return cls(region.lower(), kind, identifier)

    @property
    def url(self) -> str:
        return f"https://music.apple.com/{self.region}/{self.kind}/{self.identifier}"

    @property
    def directory(self) -> str:
        return f"{self.kind}-{self.region}-{self.identifier}"


class AppleWorker:
    def __init__(self, args: argparse.Namespace) -> None:
        cookies = Path(args.cookies).expanduser() if args.cookies else None
        if cookies is None or not cookies.is_file():
            raise EngineError("Set SAMERY_APPLE_COOKIES or pass --cookies with a local Apple Music cookie file.")
        self.command = [
            sys.executable, "-B", "-m", "samery_flac.worker", "--cookies", str(cookies.resolve()),
            "--playlist-port", str(args.playlist_port), "--decrypt-port", str(args.sample_port),
        ]

    def open(self, staging: Path, *args: str):
        env = {key: os.environ[key] for key in ("PATH", "LANG", "TMPDIR", "SSL_CERT_FILE") if key in os.environ}
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        return open_provider([*self.command, "--output", str(staging), *args], staging, env)


@asynccontextmanager
async def open_provider(command: list[str], staging: Path, env: dict[str, str]):
    process = await asyncio.create_subprocess_exec(
        *command, cwd=staging, env=env, start_new_session=True,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        yield process
    finally:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            with suppress(ProcessLookupError):
                os.killpg(process.pid, sig)
            try:
                await asyncio.wait_for(process.communicate(), timeout=3)
                break
            except asyncio.TimeoutError:
                continue


async def events(process):
    try:
        while line := await process.stdout.readline():
            event = json.loads(line)
            if event.get("event") in {"error", "track_error"}:
                code = event.get("code", "unknown")
                if not isinstance(code, str) or not re.fullmatch(r"[a-z_]{1,64}", code):
                    code = "unknown"
                raise EngineError(f"Apple Music returned {code}.")
            yield event
    except (AttributeError, ValueError) as error:
        raise EngineError("Invalid response from the Apple Music worker.") from error


async def get_catalog(worker: AppleWorker, link: AppleLink, staging: Path) -> dict:
    if link.kind == "song":
        return {"title": f"Track {link.identifier}", "tracks": [{"id": link.identifier, "title": ""}]}
    async with worker.open(staging, "--catalog", "--url", link.url) as process:
        async for event in events(process):
            if event.get("event") == "collection":
                tracks = [
                    {"id": row["id"], "title": row["title"]}
                    for row in event["tracks"]
                ]
                return {"title": event["title"], "tracks": tracks, "unsupported": event.get("unsupported", 0)}
    raise EngineError("Apple Music did not return a track list.")


def write_json(path: Path, data: dict) -> None:
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        wrapped = Path(handle.name)
        try:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            wrapped.replace(path)
        finally:
            wrapped.unlink(missing_ok=True)


@contextmanager
def job_lock(job: Path):
    job.mkdir(parents=True, exist_ok=True)
    with (job / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise EngineError("A Samery download for this link is already running.") from None
        yield


def read_plan(job: Path, link: AppleLink | None = None) -> dict:
    message = "The saved track list (manifest.json) is invalid. Use another output folder to start a new job."
    try:
        plan = json.loads((job / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise EngineError(message) from None

    return validate_plan(plan, link, message)


def validate_plan(plan, link: AppleLink | None, message: str) -> dict:
    tracks = plan.get("tracks") if isinstance(plan, dict) else None
    if not isinstance(tracks, list) or not 1 <= len(tracks) <= 2000:
        raise EngineError(message)
    for row in tracks:
        track_id = row.get("id") if isinstance(row, dict) else None
        if not isinstance(track_id, str) or not re.fullmatch(r"[0-9]+", track_id):
            raise EngineError(message)
    if link is not None:
        if "source" in plan:
            source = plan["source"]
            try:
                if not isinstance(source, str) or AppleLink.parse(source) != link:
                    raise ValueError
            except ValueError:
                raise EngineError(message) from None
        if link.kind == "song" and (len(tracks) != 1 or tracks[0]["id"] != link.identifier):
            raise EngineError(message)
    return plan


def checksum(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def verified_track(folder: Path, expected_link: AppleLink | None = None) -> bool:
    try:
        receipt = json.loads((folder / "track.json").read_text(encoding="utf-8"))
        if receipt["id"] != folder.name.partition("-")[2]:
            return False
        if "source" in receipt:
            source = receipt["source"]
            if not isinstance(source, str):
                return False
            link = AppleLink.parse(source)
            if link.kind != "song" or link.identifier != receipt["id"]:
                return False
            if expected_link is not None and link != expected_link:
                return False
        with (folder / "audio.flac").open("rb") as audio:
            if audio.read(4) != b"fLaC":
                return False
            audio.seek(0)
            if hashlib.file_digest(audio, "sha256").hexdigest() != receipt["sha256"]:
                return False
        lyric_hash = receipt.get("lyrics_sha256")
        return lyric_hash is None or (
            isinstance(lyric_hash, str)
            and re.fullmatch(r"[a-f0-9]{64}", lyric_hash) is not None
            and checksum(folder / "lyrics.lrc") == lyric_hash
        )
    except (OSError, KeyError, TypeError, ValueError):
        return False


def worker_file(path: str, staging: Path) -> Path:
    source = Path(path).resolve()
    if not source.is_relative_to(staging) or not source.is_file():
        raise EngineError("The Apple Music worker returned an invalid file.")
    return source


async def download_track(worker: AppleWorker, link: AppleLink, folder: Path, staging: Path) -> None:
    async with worker.open(staging, "--url", link.url, "--codec", "flac", "--limit", "1", "--lyrics") as process:
        async for event in events(process):
            if event.get("event") == "stage" and event.get("stage") == "prepare":
                print("Converting ALAC to FLAC and verifying the audio…", flush=True)
            if event.get("event") == "stage" and event.get("stage") == "download":
                print("Downloading audio from Apple Music…", flush=True)
            if event.get("event") != "track":
                continue
            audio = worker_file(event["path"], staging)
            if event.get("id") != link.identifier or event.get("format") != "FLAC":
                raise EngineError("Apple Music returned a different track or audio format.")
            with audio.open("rb") as source:
                if source.read(4) != b"fLaC":
                    raise EngineError("The Apple Music worker did not produce a FLAC file.")
            receipt = {
                field: event.get(field) for field in ("id", "title", "artist", "album", "bit_depth", "sample_rate")
            }
            receipt["sha256"] = checksum(audio)
            receipt["source"] = link.url
            folder.mkdir(exist_ok=True)
            if event.get("lyrics"):
                lyrics = worker_file(event["lyrics"], staging)
                receipt["lyrics_sha256"] = checksum(lyrics)
                lyrics.replace(folder / "lyrics.lrc")
            else:
                (folder / "lyrics.lrc").unlink(missing_ok=True)
            audio.replace(folder / "audio.flac")
            write_json(folder / "track.json", receipt)
            # The worker waits for acknowledgement before deleting its temporary outputs.
            process.stdin.write(b"ok\n")
            with suppress(BrokenPipeError, ConnectionResetError):
                await process.stdin.drain()
            return
    raise EngineError("Apple Music did not return a playable track.")


async def check(worker: AppleWorker) -> None:
    with tempfile.TemporaryDirectory(prefix="samery-check-") as staging:
        async with worker.open(Path(staging).resolve(), "--check") as process:
            async for event in events(process):
                if event.get("event") == "ready":
                    print("Apple Music session accepted.")
                    return
    raise EngineError("Apple Music did not confirm the session.")


async def run(args: argparse.Namespace) -> int:
    if args.command == "check":
        await asyncio.wait_for(check(AppleWorker(args)), timeout=90)
        return 0
    if args.command == "convert":
        from .audio import to_flac

        source = Path(args.source).expanduser().resolve()
        target = Path(args.destination).expanduser()
        destination = target.parent.resolve() / target.name
        if source.suffix.lower() not in {".m4a", ".mp4"} or destination.suffix.lower() != ".flac":
            raise EngineError("Use an ALAC M4A or MP4 source and a .flac destination.")
        if destination.exists() or destination.is_symlink():
            raise EngineError("The FLAC destination already exists. Choose another filename.")
        if not source.is_file():
            raise EngineError("The ALAC source is missing or is not a regular file. Check the input path.")
        if not destination.parent.is_dir():
            raise EngineError("The FLAC output folder does not exist. Choose an existing folder.")
        with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".samery-convert-") as temporary:
            local = Path(temporary) / "source.m4a"
            shutil.copyfile(source, local)
            ffmpeg = getattr(args, "ffmpeg", "ffmpeg")
            ffprobe = getattr(args, "ffprobe", "ffprobe")
            output, quality = to_flac(local, ffmpeg, ffprobe)
            try:
                os.link(output, destination)
            except FileExistsError:
                raise EngineError("The FLAC destination already exists. Choose another filename.") from None
        print(f"Verified FLAC · {quality['bit_depth']}-bit · {quality['sample_rate']} Hz\n{destination}")
        return 0
    link = AppleLink.parse(args.url)
    if args.command == "link":
        print(link.url)
        return 0
    job = Path(args.output).expanduser().resolve() / link.directory
    if args.command == "status":
        if not (job / "manifest.json").exists():
            raise EngineError("Samery has no saved job for this link in that folder.")
        plan = read_plan(job, link)
        total = len(plan["tracks"])
        results = [
            {
                "position": position,
                "id": track["id"],
                "verified": verified_track(
                    job / f"{position:04}-{track['id']}", AppleLink(link.region, "song", track["id"])
                ),
            }
            for position, track in enumerate(plan["tracks"], 1)
        ]
        if getattr(args, "titles", False):
            for row, track in zip(results, plan["tracks"]):
                title = track.get("title")
                row["title"] = title if isinstance(title, str) else ""
        saved = sum(row["verified"] for row in results)
        if getattr(args, "json", False):
            report: dict[str, int | list[dict]] = {"verified": saved, "total": total, "remaining": total - saved}
            if getattr(args, "details", False):
                report["tracks"] = [row for row in results if not row["verified"]] if getattr(args, "remaining_only", False) else results
            print(json.dumps(report))
        else:
            print(f"{saved}/{total} verified · {total - saved} remaining\n{job}")
        return 2 if args.require_complete and saved != total else 0

    errors = 0
    with job_lock(job):
        worker = None
        manifest = job / "manifest.json"
        if not manifest.exists():
            worker = AppleWorker(args)
            with tempfile.TemporaryDirectory(dir=job, prefix=".catalog-") as staging:
                plan = await asyncio.wait_for(get_catalog(worker, link, Path(staging)), timeout=120)
            candidate = {**plan, "source": link.url}
            validate_plan(candidate, link, "Apple Music returned an invalid track list. Run the command again.")
            write_json(manifest, candidate)
        plan = read_plan(job, link)
        tracks = plan["tracks"]
        if unsupported := plan.get("unsupported"):
            print(f"Apple Music skipped {unsupported} unsupported catalog entries.", flush=True)
        for position, track in enumerate(tracks, 1):
            title = track.get("title") or track["id"]
            folder = job / f"{position:04}-{track['id']}"
            song = AppleLink(link.region, "song", track["id"])
            if verified_track(folder, song):
                print(f"[{position}/{len(tracks)}] Already verified · {title}", flush=True)
                continue
            if worker is None:
                worker = AppleWorker(args)
            print(f"[{position}/{len(tracks)}] Resolving on Apple Music · {title}", flush=True)
            try:
                with tempfile.TemporaryDirectory(dir=job, prefix=".track-") as staging:
                    await asyncio.wait_for(download_track(worker, song, folder, Path(staging)), timeout=args.timeout)
            except asyncio.TimeoutError:
                print("Track timed out. Run the same command to retry it.", file=sys.stderr, flush=True)
                errors += 1
            except EngineError as error:
                print(error, file=sys.stderr, flush=True)
                errors += 1
            else:
                print("Saved verified FLAC.", flush=True)
    print(f"{len(tracks) - errors}/{len(tracks)} verified · {errors} remaining\n{job}")
    return int(errors > 0)


def main() -> int:
    parser = argparse.ArgumentParser(prog="samery-flac", description=__doc__)
    parser.add_argument("--version", action="version", version="Samery FLAC 0.3.0")
    parser.add_argument("--cookies", default=os.environ.get("SAMERY_APPLE_COOKIES"), help="Local Netscape cookie file")
    parser.add_argument("--playlist-port", type=int, default=20020, help="Local media service playlist port")
    parser.add_argument("--sample-port", type=int, default=10020, help="Local media service sample port")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("check", help="Check the saved Apple Music session")
    normalizer = commands.add_parser("link", help="Validate and normalize an Apple Music link")
    normalizer.add_argument("url")
    conversion = commands.add_parser("convert", help="Convert and verify a local ALAC file offline")
    conversion.add_argument("source")
    conversion.add_argument("destination")
    conversion.add_argument("--ffmpeg", default="ffmpeg", metavar="PATH", help="FFmpeg executable name or path")
    conversion.add_argument("--ffprobe", default="ffprobe", metavar="PATH", help="FFprobe executable name or path")
    for command in ("download", "status"):
        action = commands.add_parser(command)
        action.add_argument("url", help="Apple Music song, album, or playlist URL")
        action.add_argument("--output", default="~/Music/Samery Engine", help="Local library folder")
        if command == "download":
            action.add_argument("--timeout", type=int, default=600, help="Time limit per track in seconds")
        else:
            action.add_argument("--json", action="store_true", help="Print verified and remaining track counts as JSON")
            action.add_argument(
                "--details", action="store_true",
                help="Include each track's position, ID, and verification state in JSON",
            )
            action.add_argument("--remaining-only", action="store_true", help="List only unverified tracks in detailed JSON")
            action.add_argument("--titles", action="store_true", help="Include saved track titles in detailed JSON")
            action.add_argument("--require-complete", action="store_true", help="Exit 2 if any planned track is unverified")
    args = parser.parse_args()
    if getattr(args, "details", False) and not args.json:
        parser.error("--details requires --json")
    if getattr(args, "remaining_only", False) and not args.details:
        parser.error("--remaining-only requires --details and --json")
    if getattr(args, "titles", False) and not args.details:
        parser.error("--titles requires --details and --json")
    if getattr(args, "timeout", 1) < 1:
        parser.error("--timeout must be positive")
    if not all(1 <= port <= 65535 for port in (args.playlist_port, args.sample_port)):
        parser.error("Service ports must be between 1 and 65535")
    try:
        return asyncio.run(run(args))
    except asyncio.TimeoutError:
        print("Apple Music did not respond before the time limit.", file=sys.stderr)
    except KeyboardInterrupt:
        print("Stopped. Run the same command to continue from the saved tracks.", file=sys.stderr)
        return 130
    except (EngineError, ValueError) as error:
        print(error, file=sys.stderr)
    except (OSError, KeyError, TypeError) as error:
        print(f"Samery could not read or write the job ({type(error).__name__}).", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
