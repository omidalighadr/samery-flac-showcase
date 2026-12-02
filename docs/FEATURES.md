# Samery features

Samery is a Telegram music app and assistant. Its public Mini App brings the
channel's FLAC collection into one player. The bot also offers downloads,
publishing tools, and optional research and productivity workflows.
Availability depends on the feature, account access, and deployment settings.

## Music Mini App

- Browse individual tracks in **Take Music** or browse by album. Search by
  track, album, or artist, and filter by artist, bit depth, and sample rate.
- Stream FLAC from the channel collection with available cover art and audio
  details. Open the original Telegram post to save the published file.
- Play albums in disc and track order and keep the player open while browsing.
  Use **Play next** and **Queue** to add, move, or remove upcoming tracks.
- Save favorite tracks and albums, resume playback, and browse recently added
  releases. Favorites and playback position are saved on the device.
- Follow timed lyrics during playback, tap a line to jump to it, and adjust
  timing per song. Word highlighting uses embedded timing when available and
  estimates timing on tracks that provide only line timestamps.
- Play and share curated playlists from the public collection.
- Follow artists to get opt-in notifications when their music is added.
- Send music suggestions. The owner can reply privately and share a link to
  the post when a suggested track or album is added.
- Listen to the public collection for free. The annual Premium pass uses
  Telegram Stars for access to new download requests.

See the [Mini App listener guide](MINI_APP.md) for the controls and workflows.

## Music downloads and discovery

- Search by title and artist or start from a supported link. Request Apple
  Music tracks, albums, and playlists, or audio from YouTube and SoundCloud.
- Send a playlist screenshot with the `ocr` caption. **Find tracks** extracts
  a track list from the text. **Download all** lets you choose Apple Music or
  YouTube. The bot handles the list in order and reports uncertain matches.
- Identify a song from an audio clip or voice note, look up lyrics, and find
  related tracks or recommendations based on listening preferences.
- Look for an Apple Music match for music identified in a YouTube video and
  review alternate versions when the match is ambiguous.
- Save Apple Music FLAC with available tags, artwork, and lyrics. The download
  workflow includes audio integrity and duration checks where applicable.
- See download progress, cancel queued work, and recover incomplete album
  deliveries using confirmed track receipts. Review uncertain delivery in the
  bot before retrying.
- Revisit recent downloads, search the saved library, manage favorites, and
  package selected audio files into a ZIP archive.

## Video, audio editing, and channel publishing

- Download supported YouTube videos with quality selection and follow progress
  for compatible live captures. Extract audio and trim audio or video clips.
- Work with supported social video links, generate transcripts and summaries,
  translate text, and review video comments.
- Separate supported audio into stems and generate spoken audio from text
  when the relevant tools are configured.
- Publish tracks and albums in order. Create cover cards with track links and
  add verified channel tracks or albums to the Mini App collection.
- Prepare captions, cover artwork, and posts, and review channel statistics
  through the optional publishing tools.

## Images, documents, research, and learning

- Read text from photos, translate the extracted text, and export it as a
  Word document. Scan document photos into PDFs and create QR codes.
- Generate and edit images, restore or colorize photos, and organize saved
  artwork when the image tools are available.
- Draft and edit documents, create PDFs and presentation decks, and prepare
  outlines, scripts, and other writing from the Telegram chat.
- Search for papers, prepare literature and thesis outlines, work with Zotero
  references, and check citations and retraction information.
- Prepare for interviews or thesis defenses, create practice exams, and
  practice English vocabulary and pronunciation.
- Use reminders, feed and channel updates, and optional price alerts.
- Use optional tools for Persian text cleanup, date conversion, occasions,
  invoice creation, client records, and bookkeeping.
- Check service health and use personal Mac controls where enabled.

## Public repository

This repository publishes the [standalone FLAC CLI and offline verification
demo](../README.md#offline-demo). The bot and Mini App are documented here
as parts of the wider Samery project.
