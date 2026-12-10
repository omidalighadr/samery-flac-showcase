<p align="center">
  <img src="assets/samery-mark.jpg" width="132" height="132" alt="Samery’s red salamander mark">
</p>

<h1 align="center">Samery</h1>

<p align="center"><strong>Apple Music downloads in verified FLAC.</strong></p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#live-verification">Live test results</a> ·
  <a href="docs/SETUP.md">Setup</a>
</p>

<p align="center">
  <a href="https://github.com/omidalighadr/samery-flac-showcase/actions/workflows/flac.yml"><img src="https://github.com/omidalighadr/samery-flac-showcase/actions/workflows/flac.yml/badge.svg" alt="FLAC checks"></a>
</p>

Samery is a command-line downloader for Apple Music songs, albums, and playlists. Its standalone Python engine preserves the source bit depth and sample rate, saves artwork and available lyrics, and resumes incomplete releases from verified files.

## Live verification

On **December 10, 2026**, the Samery engine downloaded fresh Apple Music audio and delivered every file to a private Telegram bot chat. The album and playlist arrived in their original Apple Music order.

| Request | FLACs delivered | Verified quality |
| --- | ---: | --- |
| [**The Beach**](https://music.apple.com/us/song/1487862607) · Alexandre Desplat | 1 of 1 | 24-bit / 48 kHz |
| [**Eden**](https://music.apple.com/us/album/eden-original-motion-picture-soundtrack/1867475132) · Diego Guarnieri | 7 of 7, in album order | 24-bit / 48 kHz |
| [**Untitled Playlist**](https://music.apple.com/us/playlist/untitled-playlist/pl.31bae20bacde4795a483827e31e1138d) · Cg3rd | 2 of 2, in playlist order | 16-bit / 44.1 kHz |

Every delivered file size matched the corresponding FLAC on disk. [Read the verification notes and track order](docs/VERIFICATION.md).

## Quick start

Install Python 3.12 or newer, plus FFmpeg and FFprobe on your `PATH`. Live downloads use your own Apple Music session and a compatible media service running locally. [Configure your local setup](docs/SETUP.md).

```sh
git clone https://github.com/omidalighadr/samery-flac-showcase.git
cd samery-flac-showcase
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
samery-flac --version
```

```sh
samery-flac check
samery-flac download "$APPLE_MUSIC_LINK" --output ./downloads
samery-flac status "$APPLE_MUSIC_LINK" --output ./downloads
```

Set `APPLE_MUSIC_LINK` to a song, album, or playlist URL. An album link with `?i=TRACK_ID` selects one song. After an interruption, repeat the download command with the same link and output folder. Samery checks saved files against their SHA-256 receipts and retries tracks that are missing or damaged.

## FLAC integrity

Samery compares decoded audio samples, channel count, bit depth, and sample rate before saving each FLAC. Live downloads also check the audio duration against Apple Music metadata. You can run the same lossless conversion check on a local ALAC file without connecting to Apple Music.

```sh
samery-flac convert sample-alac.m4a sample.flac
```

[Setup and commands](docs/SETUP.md) · [Verification](docs/VERIFICATION.md) · [Changelog](CHANGELOG.md)
