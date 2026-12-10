# Samery FLAC

Samery FLAC saves Apple Music songs, albums, and playlists as verified FLAC. It keeps source resolution, artwork, and available lyrics, and picks up incomplete downloads from the last verified track.

## Install

Use Python 3.12 or newer and install FFmpeg and FFprobe on your `PATH`.

```sh
git clone https://github.com/omidalighadr/samery-flac-showcase.git
cd samery-flac-showcase
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
samery-flac --version
```

## Download and resume

Live downloads require an active Apple Music session and a compatible media service already running on your machine. Follow [the setup guide](docs/SETUP.md) to configure those locally.

```sh
samery-flac check
samery-flac download "$APPLE_MUSIC_LINK" --output ./downloads
samery-flac status "$APPLE_MUSIC_LINK" --output ./downloads
```

Set `APPLE_MUSIC_LINK` to a song, album, or playlist link. An album link with `?i=TRACK_ID` selects one song. Run the same download command after an interruption. Samery checks saved files against their SHA-256 receipts and retries tracks that are missing or damaged.

## Verify a local file offline

```sh
samery-flac convert sample-alac.m4a sample.flac
```

Samery compares decoded audio, bit depth, sample rate, and channel count before saving the FLAC. Live downloads also check audio duration against Apple Music metadata. Processing runs in its own worker, and completed tracks are acknowledged before the worker removes temporary files.

## Source

The Python package in `src/samery_flac/` includes the CLI, catalog client, media-service client, ALAC container processing, and FLAC verification. It requires no GAMDL package, AMMuxer extension, or prebuilt media binary. The local media service and the private Telegram deployment are separate. See [setup](docs/SETUP.md) and [changes](CHANGELOG.md).
