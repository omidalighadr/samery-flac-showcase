# Changelog

## 0.2.0 — 2026-12-10

- Added the installable `samery-flac` CLI and a standalone Python worker for songs, albums, and playlists.
- Moved the ALAC container processing into Samery. The CLI uses an existing loopback media service and has no GAMDL or AMMuxer runtime dependency.
- Added persistent download manifests, per-track file verification, resume, and offline status checks.
- Added an offline ALAC-to-FLAC command, parser regression tests, and a fresh-install workflow.
