# Samery FLAC setup

Install the package with Python 3.12 or newer. Confirm that `ffmpeg -version` and `ffprobe -version` both work.

## Install from a release

Download a source archive from [GitHub Releases](https://github.com/omidalighadr/samery-flac-showcase/releases), extract it, and open a terminal in the folder containing `pyproject.toml`.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
samery-flac --version
```

The command reports the version in the archive. To install from the latest repository source, see the [README](../README.md#installation).

## Apple Music session and local service

Use a private Netscape-format cookie file for your own Apple Music session with an active subscription. Point the CLI to it with `SAMERY_APPLE_COOKIES` or with `--cookies` before the command. Keep the cookie file outside the repository. The CLI reports a sanitized status and reads the session file locally.

```sh
export SAMERY_APPLE_COOKIES="$HOME/path/to/private-session.txt"
samery-flac check
```

Live ALAC playback uses an existing compatible local service. Samery connects only to loopback, with the playlist port `20020` and the sample port `10020` by default. Pass `--playlist-port` and `--sample-port` before the command if your local service uses different ports. `check` verifies the session. A complete download exercises the media service and verifies the audio.

## Commands

| Command | Behavior |
| --- | --- |
| `check` | Verify your Apple Music session |
| `link URL` | Validate a catalog link and remove tracking parameters |
| `download URL --output ./downloads` | Download and save FLAC tracks in catalog order |
| `status URL --output ./downloads` | Verify the saved track count offline |
| `convert source.m4a output.flac` | Convert and verify a local ALAC file offline |

Each job has a `manifest.json` and one directory per track. Each finished track contains `audio.flac`, `track.json` and, when available, `lyrics.lrc`. A job keeps its original catalog order across retries.

## Check and resume a job

Run `samery-flac status URL --output ./downloads` to count verified and remaining tracks. Use the same link and output directory as the original download. The check runs locally without a session cookie.

After a timeout, rerun `download` with the same link and directory. Samery verifies saved tracks first and asks for a cookie file when it needs to fetch audio. To fetch a refreshed playlist or recover from a damaged `manifest.json`, start a new job in a separate output directory so you can keep the earlier files.

The live worker supports the single-track fragmented ALAC layouts used by this local service. Apple Music playback availability and maximum quality vary by track and storefront. The worker reports an error for an unsupported layout or an incomplete stream.

### Read job status in a script

Run `samery-flac status URL --output ./downloads --json` on `main` to print
`verified`, `total`, and `remaining` as numbers. A saved job with unfinished
tracks still reports successfully by default. Add `--require-complete` to
distinguish a verified job (exit 0) from an incomplete one (exit 2).
A missing or invalid saved job exits with code 1. The JSON report is still
printed for incomplete jobs, so callers can log the remaining count.

```sh
samery-flac status "$APPLE_MUSIC_LINK" --output ./downloads --json --require-complete
```

## Verify from source

```sh
python -m unittest discover -s tests -v
```

The offline tests use generated audio. They cover container parsing, local stream-copy and FLAC integrity without an account. Live verification on macOS exercised the local service and checked a real 24-bit, 48 kHz FLAC.
