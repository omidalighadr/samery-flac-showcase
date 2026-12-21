<p align="center">
  <img src="assets/samery-logo-transparent.png" width="132" height="132" alt="Samery’s red salamander mark">
</p>

<h1 align="center">Samery</h1>

<p align="center"><strong>Apple Music downloads in verified FLAC.</strong></p>

<p align="center">
  <a href="#installation">Install</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#live-verification">Live test results</a> ·
  <a href="#troubleshooting">Troubleshooting</a>
</p>

<p align="center">
  <a href="https://github.com/omidalighadr/samery-flac-showcase/actions/workflows/flac.yml"><img src="https://github.com/omidalighadr/samery-flac-showcase/actions/workflows/flac.yml/badge.svg" alt="FLAC checks"></a>
</p>

Samery is a command-line downloader for Apple Music. Give it a song, album, or playlist link and it saves verified FLAC files at the source bit depth and sample rate. Each collection gets its own folder, with tracks saved in Apple Music order.

## Features

- **Apple Music links.** Download a single song or process a full album or playlist in its original order.
- **Lossless audio.** Samery checks decoded audio samples, channel count, bit depth, and sample rate during conversion. Live downloads also check audio duration against Apple Music metadata.
- **Artwork and lyrics.** Save track details and available artwork in the FLAC. Synchronized lyrics are saved as `lyrics.lrc` when available.
- **Resumable downloads.** Repeat a download command after an interruption. Samery checks the saved files against their SHA-256 receipts and retries tracks that are missing or damaged.
- **Offline tools.** Normalize a link, inspect a saved download, or convert an existing ALAC file without connecting to Apple Music.

## Live verification

On **December 10, 2026**, the Samery engine downloaded fresh Apple Music audio and delivered every file to a private Telegram bot chat. The album and playlist arrived in their original Apple Music order.

| Request | FLACs delivered | Verified quality |
| --- | ---: | --- |
| [**The Beach**](https://music.apple.com/us/song/1487862607) · Alexandre Desplat | 1 of 1 | 24-bit / 48 kHz |
| [**Eden**](https://music.apple.com/us/album/eden-original-motion-picture-soundtrack/1867475132) · Diego Guarnieri | 7 of 7, in album order | 24-bit / 48 kHz |
| [**Untitled Playlist**](https://music.apple.com/us/playlist/untitled-playlist/pl.31bae20bacde4795a483827e31e1138d) · Cg3rd | 2 of 2, in playlist order | 16-bit / 44.1 kHz |

Every delivered file size matched the corresponding FLAC on disk. [Read the verification notes and track order](docs/VERIFICATION.md).

## Requirements

- **Python 3.12 or newer** with virtual environment support.
- **FFmpeg and FFprobe** available on your `PATH`.
- **For live downloads**, an active Apple Music subscription, your own session cookie file in Netscape format, and a compatible local media service with playlist and sample ports. The service runs on the same machine and Samery connects to it over loopback. [See the setup guide](docs/SETUP.md).

## Installation

For a versioned download, get the source archive from [GitHub Releases](https://github.com/omidalighadr/samery-flac-showcase/releases). Extract it, open a terminal in the extracted folder, and start with the virtual environment commands below. To install from the repository instead, use all the commands.

```sh
git clone https://github.com/omidalighadr/samery-flac-showcase.git
cd samery-flac-showcase
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
samery-flac --version
```

Run `. .venv/bin/activate` from the repository folder in each new terminal before using the command.

## First download

Start your local media service and set the path to your own Apple Music cookie file. The path below is a placeholder for a file on your machine. Keep the cookie file outside the repository.

```sh
export SAMERY_APPLE_COOKIES="$HOME/path/to/private-session.txt"
samery-flac check
export APPLE_MUSIC_LINK='https://music.apple.com/us/song/1487862607'
samery-flac download "$APPLE_MUSIC_LINK" --output ./downloads
samery-flac status "$APPLE_MUSIC_LINK" --output ./downloads
```

`check` verifies the Apple Music session. The download also exercises the local service and verifies the audio.

## Usage

| Command | What it does |
| --- | --- |
| `samery-flac check` | Verify the Apple Music session |
| `samery-flac link URL` | Validate a catalog link and strip tracking parameters |
| `samery-flac download URL --output ./downloads` | Download and save FLAC tracks in order |
| `samery-flac status URL --output ./downloads` | Check saved track integrity and progress offline |
| `samery-flac convert source.m4a output.flac` | Convert and verify a local ALAC file offline |

Use the full `https://music.apple.com/` link. An album link with `?i=TRACK_ID` selects one song. Pass the album URL without that parameter to download the whole album. Use the same `--output` folder when you check progress or resume.

```sh
samery-flac download 'https://music.apple.com/us/album/eden-original-motion-picture-soundtrack/1867475132' --output ./downloads
samery-flac download 'https://music.apple.com/us/playlist/untitled-playlist/pl.31bae20bacde4795a483827e31e1138d' --output ./downloads
```

## Configuration

Place global options before the command. Place `--output` and `--timeout` after the command they apply to.

| Setting | Default | Scope |
| --- | --- | --- |
| `--cookies FILE` | `SAMERY_APPLE_COOKIES` | Path to your local Apple Music session file |
| `--playlist-port PORT` | `20020` | Local media service playlist port |
| `--sample-port PORT` | `10020` | Local media service sample port |
| `--output DIR` | `~/Music/Samery Engine` | Output folder for `download` and `status` |
| `--timeout SECONDS` | `600` | Time limit per track for `download` |

```sh
samery-flac --cookies "$HOME/path/to/private-session.txt" check
samery-flac download "$APPLE_MUSIC_LINK" --output ./downloads --timeout 900
```

## Saved files and resuming

Each job folder is named by link type, Apple Music storefront, and catalog ID. Inside it, `manifest.json` records the track list at the start of the job. Each numbered track folder contains `audio.flac`, `track.json` with the title, artist, source, quality, and checksum, and `lyrics.lrc` when synchronized lyrics are available.

```text
downloads/
└── album-us-1867475132/
    ├── manifest.json
    └── 0001-<track-id>/
        ├── audio.flac
        └── track.json
```

Use a different output folder when you want to download the latest version of a playlist that has changed. Samery follows the order of the saved catalog on retries, processes each unique song once, and reports skipped unsupported catalog entries.

### Find the tracks that still need verification

Use the same link and output folder as the original download. The detailed
status report is available offline and lists each track position in order.
Repeated tracks keep their separate positions.

```bash
samery-flac status "$album_url" --output "$library" --json --details --require-complete
```

Set `album_url` and `library` to the original link and output folder. Inspect
the `tracks` array for entries whose `verified` field is `false`. Exit code
`2` signals that at least one track still needs verification.

## FLAC integrity

Run the lossless conversion check on a local ALAC file without connecting to Apple Music.

```sh
samery-flac convert sample-alac.m4a sample.flac
```

Choose a destination filename that is available. The command keeps the source file and creates a separate verified FLAC.

### Check generated audio without an Apple Music session

You can generate a brief ALAC file and verify conversion without using a
catalog track or a session file. Run this in a fresh directory.

```sh
ffmpeg -f lavfi -i 'sine=frequency=440:duration=1' -c:a alac fixture.m4a
samery-flac convert fixture.m4a fixture.flac
```

### List only unfinished tracks

On `main`, add `--remaining-only` to a detailed JSON status report to
list unfinished track positions and IDs. The totals still describe the
whole saved job. Add `--titles` when you also want the saved track names in the report:

```sh
samery-flac status "$album_url" --output "$library" --json --details --remaining-only
```

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| `samery-flac` or `ffmpeg` is unavailable | Activate the virtual environment and check that `ffmpeg` and `ffprobe` are on your `PATH`. |
| Apple Music rejects the session | Check the subscription and refresh the local cookie file for that account. Run `samery-flac check` again. |
| `check` passes, but downloads cannot access the local service | Confirm the service is running on the same machine and that the playlist and sample ports match its configuration. |
| A track times out | Run the same command with the same URL and output folder. Already verified tracks are skipped. Try a higher per-track `--timeout` if the source is slow. |
| Samery reports a missing saved job | Use the same source link and `--output` folder you used for `download`. |
| Samery reports an invalid `manifest.json` | Start a new job in another output folder. The original folder still contains your saved tracks. |
| A particular track has no usable lossless stream | ALAC availability varies by track and storefront. Samery reports the track failure and keeps the FLACs already verified. |

## Verify the source locally

```sh
python -m unittest discover -s tests -v
```

The offline suite uses generated audio to exercise link parsing, ALAC container handling, and FLAC validation. The [live verification report](docs/VERIFICATION.md) records the separate tests with real Apple Music tracks and Telegram delivery.

[Setup and commands](docs/SETUP.md) · [Verification](docs/VERIFICATION.md) · [Changelog](CHANGELOG.md)
