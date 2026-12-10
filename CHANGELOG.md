# Changelog

## 0.3.0 — 2026-12-10

- Published the standalone Samery Apple Music engine as a versioned source release.
- Added release archive installation instructions and linked the live FLAC verification report.

## Repository documentation — 2026-12-10

- Recorded live FLAC delivery for a song, a complete album, and a complete playlist.
- Updated the repository overview and setup links for the Apple Music downloader.

## 0.2.0 — 2026-12-10

- Added the installable `samery-flac` CLI and a standalone Python worker for songs, albums, and playlists.
- Moved the ALAC container processing into Samery. The CLI uses an existing loopback media service and has no GAMDL or AMMuxer runtime dependency.
- Added persistent download manifests, per-track file verification, resume, and offline status checks.
- Added an offline ALAC-to-FLAC command, parser regression tests, and a fresh-install workflow.
